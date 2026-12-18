from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

from .crypto import PublicIdentity
from .models import Acknowledgment, Envelope

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS contacts (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, identity_json TEXT NOT NULL, verified INTEGER NOT NULL DEFAULT 0,
  last_seen REAL
);
CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY, envelope_json TEXT NOT NULL, sender_id TEXT NOT NULL, recipient_id TEXT NOT NULL,
  created_at REAL NOT NULL, expires_at REAL NOT NULL, hops INTEGER NOT NULL, status TEXT NOT NULL,
  plaintext TEXT, received_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS acknowledgments (
  message_id TEXT PRIMARY KEY, ack_json TEXT NOT NULL, delivered_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_expiry ON messages(expires_at);
"""


class Store:
    def __init__(self, path: Path, limit_bytes: int = 52_428_800):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.limit_bytes = limit_bytes
        self._lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    def add_contact(self, identity: PublicIdentity, verified: bool = False) -> None:
        with self._lock, self.db:
            self.db.execute(
                "INSERT INTO contacts VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "name=excluded.name,identity_json=excluded.identity_json,last_seen=excluded.last_seen",
                (identity.id, identity.name, json.dumps(identity.as_dict()), int(verified), time.time()),
            )

    def contacts(self) -> list[dict]:
        return [dict(row) | {"identity": json.loads(row["identity_json"])}
                for row in self.db.execute("SELECT * FROM contacts ORDER BY name")]

    def has_message(self, message_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM messages WHERE id=?", (message_id,)).fetchone() is not None

    def put_message(self, env: Envelope, status: str = "pending", plaintext: str | None = None) -> bool:
        if self.has_message(env.id):
            return False
        encoded = json.dumps(env.to_dict(), separators=(",", ":"))
        if self.path.exists() and self.path.stat().st_size + len(encoded) > self.limit_bytes:
            raise ValueError("storage limit exceeded")
        with self._lock, self.db:
            self.db.execute(
                "INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?,?)",
                (env.id, encoded, PublicIdentity.from_dict(env.sender).id, env.recipient_id,
                 env.created_at, env.expires_at, env.hops, status, plaintext, time.time()),
            )
        return True

    def update_forwarded(self, message_id: str) -> None:
        with self.db:
            self.db.execute("UPDATE messages SET status='forwarded' WHERE id=? AND status='pending'", (message_id,))

    def mark_delivered(self, message_id: str, plaintext: str | None = None) -> None:
        with self.db:
            self.db.execute("UPDATE messages SET status='delivered',plaintext=COALESCE(?,plaintext) WHERE id=?",
                            (plaintext, message_id))

    def messages(self, include_expired: bool = False) -> list[Envelope]:
        sql = "SELECT envelope_json FROM messages"
        args: tuple = ()
        if not include_expired:
            sql += " WHERE expires_at>?"
            args = (time.time(),)
        return [Envelope.from_dict(json.loads(row[0])) for row in self.db.execute(sql, args)]

    def message_rows(self) -> list[dict]:
        return [dict(row) for row in self.db.execute(
            "SELECT id,sender_id,recipient_id,created_at,expires_at,hops,status,plaintext FROM messages ORDER BY created_at")]

    def add_ack(self, ack: Acknowledgment) -> bool:
        with self._lock, self.db:
            cursor = self.db.execute("INSERT OR IGNORE INTO acknowledgments VALUES(?,?,?)",
                                     (ack.message_id, json.dumps(ack.to_dict()), ack.delivered_at))
            return cursor.rowcount > 0

    def acks(self) -> list[Acknowledgment]:
        return [Acknowledgment(**json.loads(row[0])) for row in self.db.execute(
            "SELECT ack_json FROM acknowledgments")]

    def get_envelope(self, message_id: str) -> Envelope | None:
        row = self.db.execute("SELECT envelope_json FROM messages WHERE id=?", (message_id,)).fetchone()
        return Envelope.from_dict(json.loads(row[0])) if row else None

    def cleanup(self, now: float | None = None) -> int:
        now = now or time.time()
        with self.db:
            cur = self.db.execute("UPDATE messages SET status='expired' WHERE expires_at<=? AND status!='delivered'", (now,))
            return cur.rowcount

    def event(self, kind: str, detail: str) -> None:
        with self.db:
            self.db.execute("INSERT INTO events(created_at,kind,detail) VALUES(?,?,?)", (time.time(), kind, detail[:500]))

    def events(self, limit: int = 100) -> list[dict]:
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))]

    def stats(self) -> dict[str, int | float]:
        counts = {row[0]: row[1] for row in self.db.execute("SELECT status,count(*) FROM messages GROUP BY status")}
        total = sum(counts.values())
        delivered = counts.get("delivered", 0)
        return {"messages": total, "delivered": delivered,
                "in_transit": counts.get("pending", 0) + counts.get("forwarded", 0),
                "success_rate": round(100 * delivered / total, 1) if total else 0.0}

