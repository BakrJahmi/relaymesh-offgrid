# Relay Protocol 0.1

TCP packets are UTF-8 JSON followed by `\n`, limited to 1 MiB. A synchronization packet contains `type=sync`, the sender's public identity, up to 500 envelopes, and up to 500 acknowledgments. Connections are short-lived and symmetric: initiator sends a bundle; responder validates it and returns its bundle.

An envelope signs canonical JSON containing `id`, full sender public identity, `recipient_id`, timestamps, hop limit, and ciphertext. `hops` is mutable routing metadata and is deliberately outside the sender signature. The ciphertext is a libsodium sealed box containing JSON `{text,sent_at}`. The sender ID is derived from both public keys, preventing a substituted key from retaining the same fingerprint.

Receipts sign `message_id`, recipient public identity, and delivery time. A node accepts a receipt only if the signing identity matches the envelope's intended recipient.

Acceptance order: strict field set → fingerprint consistency → signature → UUID → expiry → hop policy → duplicate check → durable insert. Recipients decrypt only after validation. Relays increment hops and store ciphertext. Unknown receipts do not consume storage.

Protocol 0.1 has no negotiation or downgrade mechanism. Internet-facing deployment is unsupported; add encrypted transport authentication and protocol version negotiation before exposing peers beyond trusted local networks.

