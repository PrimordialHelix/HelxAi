#!/usr/bin/env sh
set -eu

cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then
    PYTHON=.venv/bin/python
elif [ -x venv/bin/python ]; then
    PYTHON=venv/bin/python
elif command -v python3 >/dev/null 2>&1; then
    PYTHON=python3
elif command -v python >/dev/null 2>&1; then
    PYTHON=python
else
    echo "Python 3.10 or newer is required." >&2
    exit 1
fi

if ! "$PYTHON" -c "import flask, requests, dotenv" >/dev/null 2>&1; then
    echo "Installing runtime dependencies..."
    "$PYTHON" -m pip install -r requirements.txt
fi

"$PYTHON" main.py 8080
