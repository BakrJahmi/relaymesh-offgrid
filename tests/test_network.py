import asyncio

import pytest

from relay.network import TCPTransport
from relay.router import RelayNode


@pytest.mark.asyncio
async def test_tcp_direct_delivery_and_reconnection(tmp_path):
    alice = RelayNode(tmp_path / "a", "Alice")
    bob = RelayNode(tmp_path / "b", "Bob")
    alice.send(bob.identity.public, "over real TCP")
    server = TCPTransport(bob)
    port = await server.start("127.0.0.1")
    client = TCPTransport(alice)
    await client.connect("127.0.0.1", port)
    await client.connect("127.0.0.1", port)
    assert bob.store.message_rows()[0]["plaintext"] == "over real TCP"
    await server.stop()


@pytest.mark.asyncio
async def test_malformed_packet_does_not_crash_server(tmp_path):
    node = RelayNode(tmp_path / "node", "Node")
    server = TCPTransport(node, max_packet_bytes=1024)
    port = await server.start("127.0.0.1")
    _reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(b"not-json\n")
    await writer.drain()
    writer.close()
    await writer.wait_closed()
    await asyncio.sleep(0.05)
    assert any(event["kind"] == "security" for event in node.store.events())
    await server.stop()

