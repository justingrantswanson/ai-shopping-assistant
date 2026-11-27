#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
  bash scripts/bootstrap.sh
fi
exec .venv/bin/python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
