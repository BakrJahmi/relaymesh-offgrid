from fastapi.testclient import TestClient

from relay.api import create_app


def test_api_and_city_demo(tmp_path):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        state = client.get("/api/state").json()
        assert len(state["devices"]) == 3
        result = client.post("/api/demo")
        assert result.status_code == 200
        state = result.json()["state"]
        dario = next(d for d in app.state.simulator.devices.values() if d.node.identity.name == "Dario")
        rows = dario.node.store.message_rows()
        assert rows[0]["status"] == "delivered"
        assert rows[0]["plaintext"].startswith("Meet at")
        assert any(e["kind"] == "demo" for e in state["events"])


def test_api_validation(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        assert client.post("/api/messages", json={"source_id": "x", "recipient_id": "y", "text": "z"}).status_code == 404
        assert client.post("/api/devices", json={"name": ""}).status_code == 422

