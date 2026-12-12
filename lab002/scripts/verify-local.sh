#!/bin/sh
# Native gate without Docker: run the benchmark in a throwaway parent directory
# and compare the deterministic tables with the checked-in reference.
# Usage: scripts/verify-local.sh [NEW_DIR_TO_KEEP_RESULTS]
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
ref=${LAB002_REFERENCE_DIR:-$root/results/native-amd64}
keep=${1:-}
if [ -n "$keep" ] && [ -e "$keep" ]; then
  printf '%s\n' "Choose a new directory; already exists: $keep" >&2
  exit 2
fi
parent=$(mktemp -d)
trap 'rm -rf "$parent"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
py=${PYTHON:-python3}
status=0
"$root/scripts/run-tests.sh" "$parent" || status=$?
run=$(find "$parent" -mindepth 1 -maxdepth 1 -name 'lab002-run-*' | head -n 1)
if [ -z "$run" ] || [ ! -f "$run/test-results.tsv" ]; then
  printf '%s\n' 'FAIL: no test-results.tsv produced' >&2
  exit 1
fi
# test-results.tsv must match byte for byte. threshold-sweep.tsv must match
# exactly except the cutoff column, which allows abs difference <= 1e-5
# (see scripts/compare_sweep.py).
if ! cmp "$ref/test-results.tsv" "$run/test-results.tsv"; then
  diff "$ref/test-results.tsv" "$run/test-results.tsv" | head -n 20 >&2 || :
  printf '%s\n' 'FAIL: test-results.tsv differs from the reference' >&2
  exit 1
fi
if ! "$py" -B "$root/scripts/compare_sweep.py" "$ref/threshold-sweep.tsv" "$run/threshold-sweep.tsv"; then
  printf '%s\n' 'FAIL: threshold-sweep.tsv differs from the reference' >&2
  exit 1
fi
[ "$status" -eq 0 ] || { printf 'FAIL: benchmark exited %s\n' "$status" >&2; exit 1; }
if [ -n "$keep" ]; then
  mkdir "$keep"
  cp -R "$run"/. "$keep/"
  printf 'Results kept in %s\n' "$keep"
else
  printf '%s\n' 'The results directory printed above was temporary and has been removed; pass a new directory to keep it.'
fi
printf 'PASS: test-results.tsv identical, threshold-sweep.tsv within tolerance, against %s\n' "$ref"
