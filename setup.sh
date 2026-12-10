#!/usr/bin/env sh
set -eu
if [ -n "${PYTHON:-}" ]; then
    "$PYTHON" -m venv .venv
elif command -v python3.11 >/dev/null 2>&1; then
    python3.11 -m venv .venv
elif command -v uv >/dev/null 2>&1; then
    uv python install 3.11
    uv venv --python 3.11 --seed .venv
else
    echo 'Install Python 3.11 or uv first.' >&2
    exit 1
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/download_models.py
echo 'Setup complete. Run: .venv/bin/python main.py'
