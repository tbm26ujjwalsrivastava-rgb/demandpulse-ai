#!/usr/bin/env bash
# DemandPulse AI — Streamlit launcher
# Run from the project root.

set -e

# Resolve project root (directory containing this script)
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

# Make sure src/ is on PYTHONPATH so the app's `from src.X import Y` works
export PYTHONPATH="$PROJECT_ROOT:$PYTHONPATH"

# Launch the dashboard
streamlit run app/streamlit_app.py
