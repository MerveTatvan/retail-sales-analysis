#!/usr/bin/env bash
# Dashboard'u açar (tarayıcıda http://localhost:8501).
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
streamlit run app/streamlit_app.py
