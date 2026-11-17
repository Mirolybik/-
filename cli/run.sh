#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PYTHON=python3
if [ -d .venv ]; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
    PYTHON=python
fi

exec "$PYTHON" main.py
