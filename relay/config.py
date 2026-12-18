from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class Settings:
    data_dir: Path = Path(os.getenv("RELAY_DATA_DIR", "data"))
    api_host: str = os.getenv("RELAY_API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("RELAY_API_PORT", "8765"))
    default_ttl: int = 86_400
    default_hops: int = 8
    max_message_bytes: int = int(os.getenv("RELAY_MAX_MESSAGE_BYTES", "65536"))
    storage_limit_bytes: int = int(os.getenv("RELAY_STORAGE_LIMIT_BYTES", "52428800"))
    max_packet_bytes: int = 1_048_576
    max_messages_per_sync: int = 500

