#!/usr/bin/env sh
# Rulare: sh start.sh
# Pornește ConstructEd cu o singură comandă: creează .venv, instalează dependențele, rulează serverul.
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q -r requirements.txt
exec .venv/bin/python main.py
