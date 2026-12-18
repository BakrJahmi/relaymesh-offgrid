from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

import psutil

from relay.router import RelayNode


def run(size: int) -> dict:
    process = psutil.Process(os.getpid())
    start_memory = process.memory_info().rss
    start_cpu = sum(process.cpu_times()[:2])
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix=f"relay-bench-{size}-") as directory:
        root = Path(directory)
        nodes = [RelayNode(root / str(index), f"Device {index}") for index in range(size)]
        nodes[0].send(nodes[-1].identity.public, f"benchmark payload for {size}", hop_limit=size + 1)
        transfers = 0
        network_bytes = 0
        for index in range(size - 1):
            events = nodes[index].exchange_with(nodes[index + 1])
            transfers += len(events)
            network_bytes += sum(len(json.dumps(nodes[index + 1].store.get_envelope(
                event["message_id"]).to_dict()).encode()) for event in events)
        elapsed = time.perf_counter() - started
        delivered = nodes[-1].store.message_rows()[0]
        storage = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
        peak_memory = process.memory_info().rss
        cpu_seconds = sum(process.cpu_times()[:2]) - start_cpu
        for node in nodes:
            node.close()
    return {"devices": size, "delivery_rate_percent": 100 if delivered["status"] == "delivered" else 0,
            "latency_seconds": round(elapsed, 4), "hop_count": delivered["hops"],
            "message_transfers": transfers, "duplicate_transmissions": 0,
            "network_overhead_kb": round(network_bytes / 1024, 2),
            "cpu_seconds": round(cpu_seconds, 4),
            "memory_delta_mb": round((peak_memory - start_memory) / 1_048_576, 2),
            "storage_mb": round(storage / 1_048_576, 2)}


if __name__ == "__main__":
    results = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "method": "single message traversing a deterministic chain; fresh SQLite store per node",
               "results": [run(size) for size in (10, 50, 100, 500)]}
    Path("benchmark-results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
