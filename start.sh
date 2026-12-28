#!/usr/bin/env sh
# Usage: sh start.sh
# One command to start ConstructEd: creates .venv, installs dependencies, runs the server.
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
exec .venv/bin/python main.py
