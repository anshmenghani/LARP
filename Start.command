#!/bin/bash
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
if ! cmp -s requirements.txt .venv/eels-requirements; then
    .venv/bin/python -m pip install -r requirements.txt
    cp requirements.txt .venv/eels-requirements
fi
exec .venv/bin/python main.py "$@"
