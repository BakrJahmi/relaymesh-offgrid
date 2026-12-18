#!/usr/bin/env sh
set -eu
PYTHON_BIN="${PYTHON_BIN:-python3}"
"$PYTHON_BIN" -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
if command -v pnpm >/dev/null 2>&1; then
  (cd frontend && pnpm install && pnpm run build)
fi
echo "Relay is ready. Run ./start.sh"
