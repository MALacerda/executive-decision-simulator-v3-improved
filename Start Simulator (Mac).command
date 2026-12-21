#!/bin/bash
# Executive Decision Simulator - double-click to start (first time: right-click, Open).
# First start: installs what it needs into a private folder (.venv). After that it works offline.
cd "$(dirname "$0")" || exit 1

PY=""
for candidate in python3.13 python3.12 python3.11 python3; do
  if command -v "$candidate" >/dev/null 2>&1 && \
     "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PY="$candidate"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.11 or newer is needed. Install it from https://www.python.org/downloads/"
  echo "then double-click this file again."
  read -r -p "Press Enter to close."; exit 1
fi

# READY is a copy of requirements.txt, written only after a complete install: an interrupted setup, or an
# update that changes a version, is installed instead of started half-finished.
READY=".venv/setup-complete.txt"
START_OLD=""
if ! cmp -s requirements.txt "$READY" && [ -x ".venv/bin/python" ]; then
  echo "Updating. This needs internet once..."
  if .venv/bin/python -m pip install -r requirements.txt; then
    cp requirements.txt "$READY"
  elif .venv/bin/python -c 'import pandas, altair, openpyxl, streamlit.web.cli' >/dev/null 2>&1; then
    START_OLD=1  # no internet: use what is installed, and try the update again next time
    echo "Update not finished: starting the installed version."
  fi
fi

if [ -z "$START_OLD" ] && { ! cmp -s requirements.txt "$READY" || [ ! -x ".venv/bin/python" ]; }; then
  rm -rf .venv
  echo "First start: setting up. This needs internet once and takes about a minute..."
  if ! "$PY" -m venv .venv || ! .venv/bin/python -m pip install --upgrade pip >/dev/null || \
     ! .venv/bin/python -m pip install -r requirements.txt; then
    rm -rf .venv
    echo "Setup did not finish. Check the internet connection, then double-click this file again."
    read -r -p "Press Enter to close."; exit 1
  fi
  cp requirements.txt "$READY"
fi

echo "Starting... your browser will open. Keep this window open while you work; close it to stop."
echo "If no browser opens, go to http://localhost:8501"
exec .venv/bin/python -m streamlit run app.py --server.address localhost --server.headless false
