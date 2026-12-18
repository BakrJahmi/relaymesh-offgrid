# Learning Guide

## The idea in plain language

Normal chat assumes sender and recipient can reach a server. Relay treats a phone like a postal carrier: it can accept a locked parcel, keep it after disconnecting, and pass it along later. Only the address owner has the key. “Delay tolerant” means temporary lack of a route is normal, not an error.

Start reading at `models.py` (the parcel), then `crypto.py` (locks and signatures), `storage.py` (durable bag), `router.py` (forwarding rules), `network.py` (TCP truck), `simulator.py` (encounter lab), and `api.py` (dashboard control plane).

## Important design choices

- Encryption and signatures solve different problems: encryption hides content; a signature proves which key authored the immutable envelope.
- A sealed box avoids sharing a password, but does not create forward-secret sessions.
- SQLite uniqueness makes duplicate acceptance atomic even after restart.
- The hop counter is routing metadata, so relays must change it; immutable security fields remain signed.
- The UI does not deliver messages. This prevents a demo from diverging from the product engine.

## Interview questions

**Why DTN instead of retrying TCP?** TCP assumes a contemporaneous end-to-end path. DTN persists bundles at intermediate custody points across disconnected encounters.

**Can a relay forge a message?** It can drop or replay ciphertext, but cannot modify signed fields or author a message as an existing fingerprint without that signing key.

**Why can a relay modify hop count?** Every custodian must increment it. The receiver applies bounds; protecting it from malicious decrements would require a more complex signed hop chain.

**How is exactly-once delivery approached?** UUID uniqueness gives exactly-once insertion per recipient database. End-to-end systems cannot promise global exactly-once execution under all failure models, so Relay claims duplicate suppression, not a universal guarantee.

**What happens on crash?** WAL-backed SQLite commits messages atomically; identities and queues reload from the same per-node directory.

**What would you improve first for production?** OS key custody, authenticated transport, explicit migrations/version negotiation, stronger DoS controls, fuzzing, and an external security audit.

**How would BLE fit?** Implement a transport that discovers peers, fragments/reassembles bounded sync packets, and feeds validated envelopes to `RelayNode`; routing and crypto remain unchanged.

