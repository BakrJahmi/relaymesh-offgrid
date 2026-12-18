# Security

Relay delegates cryptography to PyNaCl/libsodium. It does not implement primitives. Ed25519 provides signatures; Curve25519 sealed boxes provide anonymous-sender authenticated public-key encryption to a recipient. Because sealed boxes are not a session ratchet, Relay does not claim forward secrecy.

Controls include canonical signed fields, identity/fingerprint binding, authenticated recipient receipts, UUID replay keys, strict envelope fields, packet/message/transfer limits, SQLite uniqueness, TTL and hop limits, bounded disk use, timeouts, and refusal to log plaintext or private keys. Private identity files are mode `0600` on Unix. Windows DPAPI/macOS Keychain/Linux Secret Service integration is not yet implemented.

Report vulnerabilities privately to the repository owner. Do not include real private keys or sensitive message content. This alpha has not had an independent audit and must not be used for life-safety or high-risk production communications.

