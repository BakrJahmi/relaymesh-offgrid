# Architecture

Relay follows ports-and-adapters boundaries. `RelayNode` is the application service; it depends on cryptographic models and `Store`, not on TCP or FastAPI. `TCPTransport` converts newline-framed network packets into verified envelopes. `NetworkSimulator` creates real nodes and invokes the identical encounter method. `api.py` exposes simulator state and never participates in peer delivery.

| Layer | Responsibility | Extension point |
|---|---|---|
| `crypto.py` | identities, sealed boxes, signatures, fingerprints, QR export | OS-backed key provider |
| `models.py` | canonical signed envelope and receipt formats | versioned protocol codecs |
| `storage.py` | SQLite/WAL contacts, encrypted queues, events, receipts | repository interface |
| `router.py` | acceptance policy and store-carry-forward exchange | smarter routing strategy |
| `network.py` | bounded asyncio TCP synchronization | BLE/Wi-Fi Direct transports |
| `simulator.py` | proximity/movement and encounter orchestration | mobility models |
| `api.py` | localhost REST/WebSocket control plane | native clients |

Each node directory contains `identity.json` and `relay.db`. WAL transactions give atomic acceptance and restart recovery. A future migration registry should replace the idempotent initial schema before post-alpha schema changes.

Android/Kotlin, BLE, Wi-Fi Direct, group messaging, files, gateways, and battery-aware routing can reuse the wire model and routing contracts. Group messaging requires a purpose-built group key protocol; it should not reuse one-recipient sealed boxes naively.

