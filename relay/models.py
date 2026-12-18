from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass
from typing import Any

from .crypto import Identity, PublicIdentity, canonical, verify


@dataclass(slots=True)
class Envelope:
    id: str
    sender: dict[str, str]
    recipient_id: str
    created_at: float
    expires_at: float
    hop_limit: int
    hops: int
    ciphertext: str
    signature: str

    @property
    def signed_fields(self) -> dict[str, Any]:
        return {"id": self.id, "sender": self.sender, "recipient_id": self.recipient_id,
                "created_at": self.created_at, "expires_at": self.expires_at,
                "hop_limit": self.hop_limit, "ciphertext": self.ciphertext}

    def verify(self, now: float | None = None) -> None:
        sender = PublicIdentity.from_dict(self.sender)
        verify(sender.signing_key, canonical(self.signed_fields), self.signature)
        if self.hop_limit < 1 or self.hops < 0 or self.hops > self.hop_limit:
            raise ValueError("invalid hop count")
        if self.expires_at <= (now or time.time()):
            raise ValueError("message expired")
        uuid.UUID(self.id)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Envelope:
        required = {"id", "sender", "recipient_id", "created_at", "expires_at",
                    "hop_limit", "hops", "ciphertext", "signature"}
        if set(data) != required:
            raise ValueError("malformed envelope")
        return cls(**data)

    @classmethod
    def create(cls, sender: Identity, recipient: PublicIdentity, text: str,
               ttl: int, hop_limit: int, now: float | None = None) -> Envelope:
        created = now or time.time()
        body = json.dumps({"text": text, "sent_at": created}, separators=(",", ":")).encode()
        env = cls(str(uuid.uuid4()), sender.public.as_dict(), recipient.id, created,
                  created + ttl, hop_limit, 0, Identity.encrypt(recipient, body), "")
        env.signature = sender.sign(canonical(env.signed_fields))
        return env

    def decrypt(self, identity: Identity) -> dict[str, Any]:
        self.verify()
        if identity.id != self.recipient_id:
            raise ValueError("identity is not the recipient")
        return json.loads(identity.decrypt(self.ciphertext))


@dataclass(slots=True)
class Acknowledgment:
    message_id: str
    recipient: dict[str, str]
    delivered_at: float
    signature: str

    @property
    def signed_fields(self) -> dict[str, Any]:
        return {"message_id": self.message_id, "recipient": self.recipient,
                "delivered_at": self.delivered_at}

    def verify(self, expected_recipient_id: str) -> None:
        recipient = PublicIdentity.from_dict(self.recipient)
        if recipient.id != expected_recipient_id:
            raise ValueError("acknowledgment from wrong recipient")
        verify(recipient.signing_key, canonical(self.signed_fields), self.signature)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def create(cls, message_id: str, recipient: Identity) -> Acknowledgment:
        ack = cls(message_id, recipient.public.as_dict(), time.time(), "")
        ack.signature = recipient.sign(canonical(ack.signed_fields))
        return ack
