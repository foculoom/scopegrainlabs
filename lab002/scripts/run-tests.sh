#!/bin/sh
# Unit tests, then the full benchmark. The argument is a parent directory; each
# run writes a new private lab002-run-* child and never touches other files.
set -eu
umask 077
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
parent=${1:-./lab002-results}
py=${PYTHON:-python3}
command -v "$py" >/dev/null 2>&1 || { printf 'lab002: Python not found: %s (set PYTHON)\n' "$py" >&2; exit 2; }
"$py" -B -m unittest discover -s "$root/tests" -q
exec "$py" -B "$root/lab002.py" run --out-parent "$parent"
