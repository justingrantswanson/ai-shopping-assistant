#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m ipykernel install --user --name knowledge-navigator --display-name "Knowledge Navigator"
echo "Ready. Start the app with: bash scripts/start.sh"
