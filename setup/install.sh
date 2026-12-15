#!/usr/bin/env sh
set -eu
if [ ! -f workflow.py ]; then echo 'Run from extracted repository root' >&2; exit 2; fi
if [ -z "${PYTHON:-}" ]; then
    for candidate in python3.12 python3.11 python3.10; do
        if command -v "$candidate" >/dev/null 2>&1; then PYTHON=$candidate; break; fi
    done
fi
: "${PYTHON:?Install Python 3.12, 3.11, or 3.10, or set PYTHON to a compatible executable}"
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r setup/requirements-presidio.txt
.venv/bin/python -m spacy download en_core_web_lg
.venv/bin/python setup/check_environment.py
printf 'Run: .venv/bin/python workflow.py --stage ALL
'
