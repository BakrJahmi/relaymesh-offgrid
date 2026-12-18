from __future__ import annotations

from pathlib import Path

from .config import Settings
from .crypto import Identity, PublicIdentity
from .models import Acknowledgment, Envelope
from .storage import Store


class RelayNode:
    """One independent Relay device: identity, durable store, and routing policy."""

    def __init__(self, directory: Path, name: str, settings: Settings | None = None):
        self.directory = directory
        self.settings = settings or Settings(data_dir=directory)
        self.identity = Identity.load_or_create(directory / "identity.json", name)
        self.store = Store(directory / "relay.db", self.settings.storage_limit_bytes)
        self.store.add_contact(self.identity.public, verified=True)

    def close(self) -> None:
        self.store.close()

    def add_contact(self, contact: PublicIdentity, verified: bool = False) -> None:
        self.store.add_contact(contact, verified)

    def send(self, recipient: PublicIdentity, text: str, ttl: int | None = None,
             hop_limit: int | None = None) -> Envelope:
        payload = text.encode()
        if not text.strip():
            raise ValueError("message cannot be empty")
        if len(payload) > self.settings.max_message_bytes:
            raise ValueError("message exceeds size limit")
        env = Envelope.create(self.identity, recipient, text, ttl or self.settings.default_ttl,
                              hop_limit or self.settings.default_hops)
        self.store.put_message(env)
        self.store.event("created", f"Encrypted message {env.id[:8]} created")
        return env

    def ingest(self, env: Envelope) -> str:
        env.verify()
        if self.store.has_message(env.id):
            return "duplicate"
        if env.hops >= env.hop_limit and env.recipient_id != self.identity.id:
            return "hop-limit"
        forwarded = Envelope.from_dict(env.to_dict())
        forwarded.hops += 1
        if forwarded.recipient_id == self.identity.id:
            body = forwarded.decrypt(self.identity)
            self.store.put_message(forwarded, "delivered", body["text"])
            ack = Acknowledgment.create(forwarded.id, self.identity)
            self.store.add_ack(ack)
            self.store.event("delivered", f"Message {forwarded.id[:8]} decrypted and delivered")
            return "delivered"
        self.store.put_message(forwarded, "pending")
        self.store.event("carried", f"Encrypted message {forwarded.id[:8]} stored for relay")
        return "stored"

    def ingest_ack(self, ack: Acknowledgment) -> str:
        env = self.store.get_envelope(ack.message_id)
        if not env:
            return "unknown"
        ack.verify(env.recipient_id)
        if not self.store.add_ack(ack):
            return "duplicate"
        self.store.mark_delivered(ack.message_id)
        self.store.event("acknowledged", f"Authenticated delivery receipt for {ack.message_id[:8]}")
        return "accepted"

    def exchange_with(self, peer: RelayNode) -> list[dict]:
        """Perform an encounter using the same validation path as the network transport."""
        events: list[dict] = []
        self.add_contact(peer.identity.public)
        peer.add_contact(self.identity.public)
        for source, target in ((self, peer), (peer, self)):
            for env in source.store.messages():
                result = target.ingest(env)
                if result not in {"duplicate", "hop-limit"}:
                    source.store.update_forwarded(env.id)
                    events.append({"message_id": env.id, "from": source.identity.id,
                                   "to": target.identity.id, "result": result})
            for ack in source.store.acks():
                try:
                    target.ingest_ack(ack)
                except ValueError:
                    source.store.event("security", "Rejected forged delivery acknowledgment")
        self.store.cleanup()
        peer.store.cleanup()
        return events

