from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import Settings
from .simulator import NetworkSimulator


class DeviceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    x: float | None = None
    y: float | None = None


class Move(BaseModel):
    x: float
    y: float


class MessageCreate(BaseModel):
    source_id: str
    recipient_id: str
    text: str = Field(min_length=1, max_length=65536)


def create_app(data_dir: Path | None = None) -> FastAPI:
    settings = Settings(data_dir=data_dir or Path("data"))
    app = FastAPI(title="Relay", version="0.1.0", docs_url="/api/docs")
    sim = NetworkSimulator(settings.data_dir / "simulator")
    clients: set[WebSocket] = set()

    async def broadcast(event: dict) -> None:
        dead = []
        for ws in clients:
            try:
                await ws.send_json({"event": event, "state": sim.state()})
            except (RuntimeError, WebSocketDisconnect):
                dead.append(ws)
        clients.difference_update(dead)

    def listener(event: dict) -> None:
        try:
            asyncio.get_running_loop().create_task(broadcast(event))
        except RuntimeError:
            pass

    sim.add_listener(listener)
    app.state.simulator = sim

    @app.on_event("startup")
    async def startup() -> None:
        if not sim.devices:
            sim.add_device("Alice", 150, 180)
            sim.add_device("Bridge", 450, 300)
            sim.add_device("Dario", 790, 420)

        async def loop() -> None:
            while True:
                sim.tick()
                await asyncio.sleep(max(0.1, 0.8 / sim.speed))
        app.state.tick_task = asyncio.create_task(loop())

    @app.on_event("shutdown")
    async def shutdown() -> None:
        app.state.tick_task.cancel()
        for device in sim.devices.values():
            device.node.close()

    @app.get("/api/state")
    def state() -> dict:
        return sim.state()

    @app.post("/api/devices", status_code=201)
    def add_device(body: DeviceCreate) -> dict:
        return sim.add_device(body.name, body.x, body.y).view()

    @app.delete("/api/devices/{device_id}", status_code=204)
    def remove_device(device_id: str) -> None:
        if device_id not in sim.devices:
            raise HTTPException(404, "device not found")
        sim.remove_device(device_id)

    @app.patch("/api/devices/{device_id}")
    def move_device(device_id: str, body: Move) -> dict:
        if device_id not in sim.devices:
            raise HTTPException(404, "device not found")
        sim.move(device_id, body.x, body.y)
        sim.tick()
        return sim.devices[device_id].view()

    @app.post("/api/messages", status_code=201)
    def send_message(body: MessageCreate) -> dict:
        try:
            return {"message_id": sim.send(body.source_id, body.recipient_id, body.text)}
        except KeyError as exc:
            raise HTTPException(404, "device not found") from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.post("/api/tick")
    def tick() -> dict:
        return {"transfers": sim.tick(), "state": sim.state()}

    @app.post("/api/demo")
    async def demo() -> dict:
        return {"message_id": await sim.city_demo(), "state": sim.state()}

    @app.post("/api/reset")
    def reset() -> dict:
        sim.reset()
        return sim.state()

    @app.patch("/api/simulation")
    def update_simulation(paused: bool | None = None, speed: float | None = None,
                          communication_range: float | None = None,
                          random_movement: bool | None = None) -> dict:
        if paused is not None:
            sim.paused = paused
        if speed is not None:
            sim.speed = min(5, max(0.25, speed))
        if communication_range is not None:
            sim.range = min(500, max(50, communication_range))
        if random_movement is not None:
            sim.random_movement = random_movement
        return sim.state()

    @app.websocket("/ws")
    async def websocket(ws: WebSocket) -> None:
        await ws.accept()
        clients.add(ws)
        await ws.send_json({"event": {"kind": "connected"}, "state": sim.state()})
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            clients.discard(ws)

    static = Path(__file__).parent / "static"
    app.mount("/assets", StaticFiles(directory=static / "assets"), name="assets")

    @app.get("/{path:path}")
    def frontend(path: str) -> FileResponse:
        return FileResponse(static / "index.html")

    return app


app = create_app()

