import time

import pytest

from relay.crypto import Identity
from relay.models import Acknowledgment, Envelope


def test_identity_fingerprint_is_stable_and_unique(tmp_path):
    alice = Identity.load_or_create(tmp_path / "alice.json", "Alice")
    same = Identity.load_or_create(tmp_path / "alice.json", "Ignored")
    bob = Identity("Bob")
    assert alice.id == same.id
    assert alice.id != bob.id
    assert len(alice.id.split("-")) == 8


def test_encryption_signature_and_wrong_key_rejection():
    alice, bob, mallory = Identity("Alice"), Identity("Bob"), Identity("Mallory")
    envelope = Envelope.create(alice, bob.public, "classified", 60, 4)
    assert envelope.decrypt(bob)["text"] == "classified"
    with pytest.raises(ValueError):
        envelope.decrypt(mallory)
    envelope.ciphertext = envelope.ciphertext[:-2] + "aa"
    with pytest.raises(ValueError, match="signature"):
        envelope.verify()


def test_forged_sender_and_ack_are_rejected():
    alice, bob, mallory = Identity("Alice"), Identity("Bob"), Identity("Mallory")
    envelope = Envelope.create(alice, bob.public, "authentic", 60, 4)
    envelope.sender = mallory.public.as_dict()
    with pytest.raises(ValueError):
        envelope.verify()
    ack = Acknowledgment.create(envelope.id, mallory)
    with pytest.raises(ValueError, match="wrong recipient"):
        ack.verify(bob.id)


def test_expired_and_malformed_messages_rejected():
    alice, bob = Identity("Alice"), Identity("Bob")
    expired = Envelope.create(alice, bob.public, "late", 1, 4, now=time.time() - 10)
    with pytest.raises(ValueError, match="expired"):
        expired.verify()
    with pytest.raises(ValueError, match="malformed"):
        Envelope.from_dict({"id": "x"})

