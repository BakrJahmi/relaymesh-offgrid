# Threat Model

## Protected

- Intermediate peers cannot decrypt a message without the recipient private key.
- Ciphertext/header tampering and forged senders are rejected by signatures.
- Forged delivery claims are rejected unless signed by the intended recipient.
- Replays and duplicate circulation are contained per node by message UUID uniqueness, hop limits, and expiration.
- Basic malformed, oversized, slow, and high-count transfers are bounded.

## Observable metadata

Relays can see public identities, sender and recipient fingerprints, message ID, creation/expiration time, ciphertext length, hop budget, encounter IP addresses, and timing. Relay is not anonymous and does not resist global traffic analysis.

## Compromised devices

A compromised sender exposes its signing/encryption private keys and local plaintext. A compromised recipient exposes messages encrypted to it, including retained ciphertext. A compromised relay exposes metadata and stored ciphertext but not message bodies. Key theft enables impersonation until contacts out-of-band reject the new/compromised fingerprint; there is no revocation service.

## Out of scope / limitations

Endpoint malware, coercion, malicious operating systems, radio jamming, traffic analysis, Sybil/eclipse attacks, clock manipulation, guaranteed delivery, secure deletion, forward secrecy, and denial of service beyond configured bounds. TCP is not itself encrypted; message bodies remain E2E encrypted but metadata is visible.

## Next improvements

OS keystores, noise-authenticated transport, protocol versions, rotating/prekeys or a ratchet, signed revocation statements, contact safety-number UI, adaptive quotas, proof-of-work/rate limiting, reproducible builds, fuzzing, and independent review.

