#!/bin/bash
# Spellbook toolbox launcher (macOS / Linux): double-click it (macOS) or run ./Spellbook.command
# First run: creates a local Python environment (.venv) and installs the dependencies (~2-5 min).
# Next runs: opens the toolbox in your browser in a few seconds. Close this window to stop it.
cd "$(dirname "$0")" || exit 1
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/ and double-click again."
  read -r -p "Press Enter to close." _; exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "First run: installing the Spellbook toolbox (a few minutes, only once)..."
  "$PY" -m venv .venv && .venv/bin/python -m pip install --upgrade pip -q \
    && .venv/bin/python -m pip install -r app/requirements.txt -q || {
      echo "Installation failed (see above)."; rm -rf .venv; read -r -p "Press Enter to close." _; exit 1; }
fi
echo "Starting the Spellbook toolbox... (close this window to stop it)"
exec .venv/bin/python -m streamlit run app/spellbook_app.py --browser.gatherUsageStats false
