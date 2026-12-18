#!/usr/bin/env sh
set -eu
if [ ! -x .venv/bin/python ]; then
  echo "Run ./setup.sh first" >&2
  exit 1
fi
exec .venv/bin/python -m relay
