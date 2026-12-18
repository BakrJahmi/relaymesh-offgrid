from __future__ import annotations

import asyncio
import json
import logging
from contextlib import suppress
from typing import Any

from .models import Acknowledgment, Envelope
from .router import RelayNode

log = logging.getLogger(__name__)


class TCPTransport:
    """Length-limited newline protocol; routing is deliberately transport independent."""

    def __init__(self, node: RelayNode, max_packet_bytes: int = 1_048_576):
        self.node = node
        self.max_packet_bytes = max_packet_bytes
        self.server: asyncio.Server | None = None

    async def start(self, host: str = "0.0.0.0", port: int = 0) -> int:
        self.server = await asyncio.start_server(self._handle, host, port, limit=self.max_packet_bytes)
        return self.server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        if self.server:
            self.server.close()
            await self.server.wait_closed()

    async def connect(self, host: str, port: int) -> None:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port, limit=self.max_packet_bytes), 5)
        try:
            await self._sync(reader, writer)
        finally:
            writer.close()
            await writer.wait_closed()

    async def _send(self, writer: asyncio.StreamWriter, packet: dict[str, Any]) -> None:
        encoded = json.dumps(packet, separators=(",", ":")).encode() + b"\n"
        if len(encoded) > self.max_packet_bytes:
            raise ValueError("packet too large")
        writer.write(encoded)
        await writer.drain()

    async def _read(self, reader: asyncio.StreamReader) -> dict[str, Any] | None:
        line = await asyncio.wait_for(reader.readline(), 10)
        if not line:
            return None
        if len(line) > self.max_packet_bytes:
            raise ValueError("packet too large")
        value = json.loads(line)
        if not isinstance(value, dict) or "type" not in value:
            raise ValueError("malformed packet")
        return value

    def _bundle(self) -> dict[str, Any]:
        return {"type": "sync", "identity": self.node.identity.public.as_dict(),
                "messages": [m.to_dict() for m in self.node.store.messages()[:500]],
                "acks": [a.to_dict() for a in self.node.store.acks()[:500]]}

    async def _sync(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await self._send(writer, self._bundle())
        packet = await self._read(reader)
        if packet:
            self._ingest_packet(packet)

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            packet = await self._read(reader)
            if packet:
                self._ingest_packet(packet)
                await self._send(writer, self._bundle())
        except (TimeoutError, ValueError, json.JSONDecodeError) as exc:
            self.node.store.event("security", f"Rejected peer packet: {type(exc).__name__}")
        finally:
            writer.close()
            with suppress(Exception):
                await writer.wait_closed()

    def _ingest_packet(self, packet: dict[str, Any]) -> None:
        if packet.get("type") != "sync" or not isinstance(packet.get("messages"), list):
            raise ValueError("unsupported packet")
        messages = packet["messages"]
        acks = packet.get("acks", [])
        if len(messages) > 500 or len(acks) > 500:
            raise ValueError("transfer limit exceeded")
        for data in messages:
            self.node.ingest(Envelope.from_dict(data))
        for data in acks:
            self.node.ingest_ack(Acknowledgment(**data))

