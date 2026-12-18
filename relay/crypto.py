from __future__ import annotations

import base64
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import qrcode
from nacl.exceptions import BadSignatureError, CryptoError
from nacl.public import PrivateKey, PublicKey, SealedBox
from nacl.signing import SigningKey, VerifyKey


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def fingerprint(sign_public: bytes, box_public: bytes) -> str:
    digest = hashlib.sha256(sign_public + box_public).hexdigest().upper()
    return "-".join(digest[i : i + 4] for i in range(0, 32, 4))


@dataclass(slots=True)
class PublicIdentity:
    name: str
    signing_key: str
    encryption_key: str

    @property
    def id(self) -> str:
        return fingerprint(unb64(self.signing_key), unb64(self.encryption_key))

    def as_dict(self) -> dict[str, str]:
        return {"name": self.name, "signing_key": self.signing_key,
                "encryption_key": self.encryption_key, "id": self.id}

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> PublicIdentity:
        identity = cls(data["name"], data["signing_key"], data["encryption_key"])
        if data.get("id") and data["id"] != identity.id:
            raise ValueError("identity fingerprint mismatch")
        return identity


class Identity:
    def __init__(self, name: str, signing: SigningKey | None = None,
                 encryption: PrivateKey | None = None):
        self.name = name
        self.signing = signing or SigningKey.generate()
        self.encryption = encryption or PrivateKey.generate()

    @property
    def public(self) -> PublicIdentity:
        return PublicIdentity(self.name, b64(bytes(self.signing.verify_key)),
                              b64(bytes(self.encryption.public_key)))

    @property
    def id(self) -> str:
        return self.public.id

    def sign(self, data: bytes) -> str:
        return b64(self.signing.sign(data).signature)

    def decrypt(self, ciphertext: str) -> bytes:
        try:
            return SealedBox(self.encryption).decrypt(unb64(ciphertext))
        except CryptoError as exc:
            raise ValueError("message cannot be decrypted by this identity") from exc

    @staticmethod
    def encrypt(recipient: PublicIdentity, plaintext: bytes) -> str:
        return b64(SealedBox(PublicKey(unb64(recipient.encryption_key))).encrypt(plaintext))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"name": self.name, "signing_private": b64(bytes(self.signing)),
                   "encryption_private": b64(bytes(self.encryption))}
        path.write_text(json.dumps(payload), encoding="utf-8")
        if os.name != "nt":
            path.chmod(0o600)

    def export_contact_qr(self, path: Path) -> None:
        """Export public contact data only; private keys never enter the QR code."""
        qrcode.make(json.dumps(self.public.as_dict(), separators=(",", ":"))).save(path)

    @classmethod
    def load_or_create(cls, path: Path, name: str) -> Identity:
        if not path.exists():
            result = cls(name)
            result.save(path)
            return result
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(data["name"], SigningKey(unb64(data["signing_private"])),
                   PrivateKey(unb64(data["encryption_private"])))


def verify(public_key: str, payload: bytes, signature: str) -> None:
    try:
        VerifyKey(unb64(public_key)).verify(payload, unb64(signature))
    except (BadSignatureError, ValueError) as exc:
        raise ValueError("invalid signature") from exc

