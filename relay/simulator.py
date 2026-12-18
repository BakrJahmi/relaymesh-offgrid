from __future__ import annotations

import asyncio
import math
import random
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .router import RelayNode


@dataclass
class SimDevice:
    node: RelayNode
    x: float
    y: float
    online: bool = True
    vx: float = 0
    vy: float = 0

    def view(self) -> dict:
        return {"id": self.node.identity.id, "name": self.node.identity.name, "x": self.x,
                "y": self.y, "online": self.online, "messages": len(self.node.store.messages()),
                "fingerprint": self.node.identity.id}


class NetworkSimulator:
    def __init__(self, root: Path, communication_range: float = 190):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.devices: dict[str, SimDevice] = {}
        self.range = communication_range
        self.speed = 1.0
        self.paused = False
        self.random_movement = False
        self.events: list[dict] = []
        self._listeners: list[Callable[[dict], None]] = []
        self._connected: set[tuple[str, str]] = set()

    def add_listener(self, listener: Callable[[dict], None]) -> None:
        self._listeners.append(listener)

    def emit(self, kind: str, detail: str, **extra: object) -> None:
        event = {"time": time.time(), "kind": kind, "detail": detail, **extra}
        self.events.append(event)
        self.events = self.events[-300:]
        for listener in self._listeners:
            listener(event)

    def add_device(self, name: str, x: float | None = None, y: float | None = None) -> SimDevice:
        safe = "".join(c for c in name.lower().replace(" ", "-") if c.isalnum() or c == "-")
        node = RelayNode(self.root / f"{safe}-{len(self.devices)}", name)
        device = SimDevice(node, x if x is not None else random.uniform(80, 850),
                           y if y is not None else random.uniform(80, 520))
        self.devices[node.identity.id] = device
        self.emit("device", f"{name} joined the simulation", device_id=node.identity.id)
        return device

    def remove_device(self, device_id: str) -> None:
        device = self.devices.pop(device_id)
        device.node.close()
        self.emit("device", f"{device.node.identity.name} removed")

    def move(self, device_id: str, x: float, y: float) -> None:
        self.devices[device_id].x = min(960, max(20, x))
        self.devices[device_id].y = min(600, max(20, y))

    def send(self, source_id: str, recipient_id: str, text: str) -> str:
        source = self.devices[source_id]
        recipient = self.devices[recipient_id]
        source.node.add_contact(recipient.node.identity.public)
        env = source.node.send(recipient.node.identity.public, text)
        self.emit("message", f"{source.node.identity.name} encrypted a message for {recipient.node.identity.name}",
                  message_id=env.id, source=source_id, target=recipient_id)
        return env.id

    @staticmethod
    def distance(a: SimDevice, b: SimDevice) -> float:
        return math.hypot(a.x - b.x, a.y - b.y)

    def tick(self) -> list[dict]:
        if self.paused:
            return []
        if self.random_movement:
            for d in self.devices.values():
                if not d.online:
                    continue
                d.vx = max(-5, min(5, d.vx + random.uniform(-1, 1)))
                d.vy = max(-5, min(5, d.vy + random.uniform(-1, 1)))
                d.x = max(20, min(960, d.x + d.vx * self.speed))
                d.y = max(20, min(600, d.y + d.vy * self.speed))
        current: set[tuple[str, str]] = set()
        transfers: list[dict] = []
        values = list(self.devices.values())
        for index, first in enumerate(values):
            for second in values[index + 1:]:
                if first.online and second.online and self.distance(first, second) <= self.range:
                    pair = tuple(sorted((first.node.identity.id, second.node.identity.id)))
                    current.add(pair)
                    if pair not in self._connected:
                        self.emit("connection", f"{first.node.identity.name} encountered {second.node.identity.name}")
                    for event in first.node.exchange_with(second.node):
                        transfers.append(event)
                        self.emit("transfer", f"Encrypted bundle {event['message_id'][:8]} transferred",
                                  **event)
        for pair in self._connected - current:
            self.emit("disconnection", "Devices moved out of range", devices=pair)
        self._connected = current
        return transfers

    def state(self) -> dict:
        links = [{"source": a, "target": b} for a, b in self._connected]
        stats = {"messages": 0, "delivered": 0, "in_transit": 0}
        delivered_ids: set[str] = set()
        for d in self.devices.values():
            current = d.node.store.stats()
            stats["messages"] += int(current["messages"])
            stats["in_transit"] += int(current["in_transit"])
            delivered_ids.update(row["id"] for row in d.node.store.message_rows()
                                 if row["status"] == "delivered")
        stats["delivered"] = len(delivered_ids)
        return {"devices": [d.view() for d in self.devices.values()], "links": links,
                "events": self.events[-50:], "range": self.range, "paused": self.paused,
                "speed": self.speed, "stats": stats}

    def reset(self) -> None:
        for device in self.devices.values():
            device.node.close()
        self.devices.clear()
        self.events.clear()
        self._connected.clear()
        if self.root.exists():
            shutil.rmtree(self.root)
        self.root.mkdir(parents=True)

    async def city_demo(self) -> str:
        self.reset()
        alice = self.add_device("Alice", 80, 180)
        courier = self.add_device("Courier", 130, 210)
        bus = self.add_device("Bus", 510, 300)
        dario = self.add_device("Dario", 880, 400)
        message_id = self.send(alice.node.identity.id, dario.node.identity.id,
                               "Meet at the emergency coordination point at 18:00.")
        self.tick()
        await asyncio.sleep(0.7 / self.speed)
        self.move(courier.node.identity.id, 470, 290)
        self.tick()
        await asyncio.sleep(0.7 / self.speed)
        self.move(courier.node.identity.id, 300, 100)
        self.move(bus.node.identity.id, 820, 390)
        self.tick()
        self.emit("demo", "Message Across the City completed", message_id=message_id)
        return message_id

