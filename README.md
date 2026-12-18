# Relay — Decentralized Offline Messaging

> Communication without infrastructure.

Relay is a portfolio-grade delay-tolerant messaging system. Independent devices encrypt messages for their final recipients, persist ciphertext in SQLite, and exchange missing bundles whenever they encounter another device. Relays can carry a message across time and space, but cannot decrypt it.

The repository includes a real TCP transport and a browser-based visual simulator. The simulator is not a mocked animation: every device owns real keys and a separate database, and every animated transfer passes through the same signature verification, duplicate detection, hop-limit, TTL, storage, and decryption code used by TCP peers.

## How it works

```mermaid
sequenceDiagram
    participant A as Alice
    participant B as Bridge B
    participant C as Bridge C
    participant D as Dario
    A->>A: Seal plaintext to D + sign envelope
    A->>B: Signed ciphertext (encounter 1)
    Note over B: Store while disconnected; cannot decrypt
    B->>C: Signed ciphertext (encounter 2)
    Note over C: Store while disconnected; cannot decrypt
    C->>D: Signed ciphertext (encounter 3)
    D->>D: Verify signature + decrypt exactly once
    D-->>C: Recipient-signed acknowledgment
```

```mermaid
flowchart LR
    UI[React + React Flow] <-->|REST + WebSocket| API[Local FastAPI dashboard]
    API --> SIM[Encounter simulator]
    SIM --> R[Routing engine]
    TCP[Async TCP transport] --> R
    R --> C[PyNaCl crypto]
    R --> DB[(Per-device SQLite)]
```

## Verified capabilities

- Ed25519 sender signatures and Curve25519 sealed-box recipient encryption through PyNaCl/libsodium.
- Stable, human-readable fingerprints; public contact bundle and QR export.
- Durable store-carry-forward routing with duplicate suppression, TTL, hop limits, bounded storage, size/transfer limits, and recipient-signed delivery receipts.
- Independent asyncio TCP peers and concurrent server connections. The dashboard is optional and localhost-only by default.
- Interactive device dragging, proximity encounters, live encrypted transfer events, offline state model, pause/speed/range controls, and a one-click multi-hop demonstration.
- 12 automated tests, including actual TCP sockets and the required A→B→restart→C→D persistence scenario.

## Quick start

Requires Python 3.11+ and, only when rebuilding the UI, Node 22+ with pnpm.

```bash
./setup.sh
./start.sh
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). On Windows, run `setup.bat`, then `start.bat`. Docker users can run `docker compose up --build`.

The checked-in `relay/static` bundle means normal startup does not require Node or internet access.

## Demo

Click **Message Across the City**. Alice first meets Courier, Courier later meets Bus, and Bus later meets Dario. Inspect the activity feed and device bundle counts. Dario alone reveals the plaintext; intermediate SQLite rows have a null `plaintext` field.

## Development and tests

```bash
.venv/bin/pytest -q
.venv/bin/ruff check relay tests
cd frontend && pnpm exec tsc -b
python scripts/benchmark.py
```

See [ARCHITECTURE.md](ARCHITECTURE.md), [PROTOCOL.md](PROTOCOL.md), [THREAT_MODEL.md](THREAT_MODEL.md), [SECURITY.md](SECURITY.md), and [LEARNING_GUIDE.md](LEARNING_GUIDE.md).

## Security and limitations

Relay protects message content and sender/receipt integrity against untrusted relays. It does **not** provide anonymity, traffic-analysis resistance, forward secrecy, guaranteed delivery, Sybil resistance, or physical-device compromise protection. TCP discovery is currently manual; the visual range model simulates Bluetooth encounters and is not a physical Bluetooth implementation. Identity files receive owner-only permissions on Unix but OS keystore integration remains roadmap work.

## Technology

Python 3.11+, asyncio, SQLite/WAL, PyNaCl, FastAPI, WebSockets, React, TypeScript, React Flow, Tailwind CSS, pytest, Docker, and GitHub Actions.

## Resume bullets (verified)

- Engineered an end-to-end encrypted delay-tolerant messaging system in Python with signed sealed-box envelopes, durable SQLite queues, replay suppression, TTL/hop controls, and authenticated delivery receipts.
- Built asyncio TCP synchronization plus a React/TypeScript network simulator that exercises the same multi-hop cryptographic and persistence engine through a live FastAPI/WebSocket interface.
- Developed a 12-test security and integration suite proving tamper rejection, unauthorized-decryption failure, malformed-packet resilience, reconnection, crash recovery, and exactly-once A→B→C→D delivery.

