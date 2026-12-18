
import pytest

from relay.config import Settings
from relay.router import RelayNode


def node(tmp_path, name):
    return RelayNode(tmp_path / name, name)


def test_direct_delivery_duplicate_detection_and_ack(tmp_path):
    alice, bob = node(tmp_path, "alice"), node(tmp_path, "bob")
    envelope = alice.send(bob.identity.public, "hello")
    assert bob.ingest(envelope) == "delivered"
    assert bob.ingest(envelope) == "duplicate"
    ack = bob.store.acks()[0]
    assert alice.ingest_ack(ack) == "accepted"
    assert alice.store.message_rows()[0]["status"] == "delivered"
    assert bob.store.message_rows()[0]["plaintext"] == "hello"


def test_hop_limit_and_oversized_message(tmp_path):
    settings = Settings(max_message_bytes=4)
    alice = RelayNode(tmp_path / "a", "A", settings)
    bob, carol = node(tmp_path, "b"), node(tmp_path, "c")
    with pytest.raises(ValueError, match="size"):
        alice.send(bob.identity.public, "12345")
    settings.max_message_bytes = 100
    envelope = alice.send(carol.identity.public, "ok", hop_limit=1)
    assert bob.ingest(envelope) == "stored"
    carried = bob.store.messages()[0]
    assert carried.hops == 1
    dave = node(tmp_path, "d")
    assert dave.ingest(carried) == "hop-limit"


def test_expiration_cleanup(tmp_path):
    alice, bob = node(tmp_path, "a"), node(tmp_path, "b")
    env = alice.send(bob.identity.public, "short")
    assert alice.store.cleanup(env.expires_at + 1) == 1
    assert alice.store.message_rows()[0]["status"] == "expired"


def test_database_restart_recovery_multihop_exactly_once(tmp_path):
    # A -> B, restart B, B -> C, C -> D. B/C never receive plaintext.
    alice, bob, carol, dario = [node(tmp_path, n) for n in ("alice", "bob", "carol", "dario")]
    envelope = alice.send(dario.identity.public, "original offline payload")
    alice.exchange_with(bob)
    assert bob.store.has_message(envelope.id)
    bob.close()
    bob = node(tmp_path, "bob")
    bob.exchange_with(carol)
    carol.exchange_with(dario)
    assert bob.store.message_rows()[0]["plaintext"] is None
    assert carol.store.message_rows()[0]["plaintext"] is None
    delivered = [r for r in dario.store.message_rows() if r["id"] == envelope.id]
    assert len(delivered) == 1
    assert delivered[0]["plaintext"] == "original offline payload"
    assert delivered[0]["hops"] == 3
    carol.exchange_with(dario)
    assert len(dario.store.message_rows()) == 1

