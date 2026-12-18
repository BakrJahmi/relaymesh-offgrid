# Contributing

Use Python 3.11+ and keep routing independent of transports. Add tests for security decisions and avoid logging plaintext, private material, or full ciphertext. Run pytest, ruff, and TypeScript checks before opening a change. Protocol changes require updates to `PROTOCOL.md`, compatibility tests, and an explicit version. Never introduce custom cryptographic primitives.

