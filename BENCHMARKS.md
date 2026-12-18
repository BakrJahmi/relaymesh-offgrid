# Benchmarks

Measured on 2026-12-18 on the current Apple Silicon development machine with Python 3.12. Each run creates fresh identities and SQLite databases, sends one encrypted message through a deterministic chain, and records process/resource deltas. These are reproducible microbenchmarks, not predictions of radio performance.

| Devices | Delivered | Latency | Hops | Transfers | Duplicates | Wire payload | CPU time | Memory delta | Storage |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 100% | 0.0413 s | 9 | 9 | 0 | 5.94 KB | 0.0365 s | 3.36 MB | 1.38 MB |
| 50 | 100% | 0.1774 s | 49 | 49 | 0 | 32.39 KB | 0.1651 s | 8.67 MB | 6.88 MB |
| 100 | 100% | 0.3518 s | 99 | 99 | 0 | 65.73 KB | 0.3073 s | 12.00 MB | 13.76 MB |
| 500 | 100% | 1.6471 s | 499 | 499 | 0 | 331.75 KB | 1.4845 s | 86.80 MB | 68.75 MB |

Run `.venv/bin/python scripts/benchmark.py` to regenerate `benchmark-results.json`. Latency includes identity/key generation and database initialization, making this deliberately conservative for routing throughput. The wire figure counts serialized message envelopes only; TCP framing, sync headers, identities, and acknowledgments add overhead. Radio delay, packet loss, discovery, mobility, and energy usage require physical-device benchmarks.

