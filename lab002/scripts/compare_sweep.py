#!/usr/bin/env python3
"""Compare a threshold-sweep.tsv with the reference.

Comment lines, the header, row count, row order and every column except
cutoff must match exactly. cutoff must be "none" in both files or two finite
floats with abs(a - b) <= 1e-5. The tolerance exists because ONNX Runtime
under emulated linux/amd64 rounded two semantic cutoffs differently in the
sixth decimal (for example 0.630121 against 0.630120); the discrete counts
and test-results.tsv stayed exact and are still compared byte for byte.

Usage: compare_sweep.py REFERENCE CANDIDATE
       compare_sweep.py --stdin   (reference, a line holding only \x1e, candidate)
Exit status 0 on a match, 1 on a mismatch, 2 on bad usage.
"""
import math
import sys

TOLERANCE = 1e-5
CUTOFF_COLUMN = "cutoff"
SEPARATOR = "\x1e"


def compare(ref_text, cand_text, tolerance=TOLERANCE):
    """Return (ok, message, max_cutoff_delta)."""
    ref = ref_text.splitlines()
    cand = cand_text.splitlines()
    ref_comments = [l for l in ref if l.startswith("#")]
    cand_comments = [l for l in cand if l.startswith("#")]
    if ref_comments != cand_comments:
        return False, "comment lines differ", 0.0
    ref_rows = [l.split("\t") for l in ref if not l.startswith("#")]
    cand_rows = [l.split("\t") for l in cand if not l.startswith("#")]
    if not ref_rows or ref_rows[0] != (cand_rows[0] if cand_rows else None):
        return False, "header differs", 0.0
    header = ref_rows[0]
    if CUTOFF_COLUMN not in header:
        return False, "reference has no cutoff column", 0.0
    cut = header.index(CUTOFF_COLUMN)
    if len(ref_rows) != len(cand_rows):
        return False, "row count differs: %d against %d" % (len(ref_rows) - 1, len(cand_rows) - 1), 0.0
    max_delta = 0.0
    for n, (a, b) in enumerate(zip(ref_rows[1:], cand_rows[1:]), start=1):
        if len(a) != len(header) or len(b) != len(header):
            return False, "row %d: wrong column count" % n, max_delta
        for i, (x, y) in enumerate(zip(a, b)):
            if i == cut:
                if x == "none" or y == "none":
                    if x != y:
                        return False, "row %d: cutoff %s against %s" % (n, x, y), max_delta
                    continue
                try:
                    fx, fy = float(x), float(y)
                except ValueError:
                    return False, "row %d: cutoff is not a number" % n, max_delta
                if not (math.isfinite(fx) and math.isfinite(fy)):
                    return False, "row %d: cutoff is not finite" % n, max_delta
                delta = abs(fx - fy)
                max_delta = max(max_delta, delta)
                if delta > tolerance:
                    return False, "row %d: cutoff %s against %s exceeds %g" % (n, x, y, tolerance), max_delta
            elif x != y:
                return False, "row %d: column %s differs: %s against %s" % (n, header[i], x, y), max_delta
    return True, "%d rows match" % (len(ref_rows) - 1), max_delta


def main(argv):
    if argv == ["--stdin"]:
        data = sys.stdin.read()
        marker = "\n" + SEPARATOR + "\n"
        if marker not in data:
            print("compare_sweep: missing separator on stdin", file=sys.stderr)
            return 2
        ref_text, cand_text = data.split(marker, 1)
    elif len(argv) == 2:
        with open(argv[0], encoding="utf-8") as fh:
            ref_text = fh.read()
        with open(argv[1], encoding="utf-8") as fh:
            cand_text = fh.read()
    else:
        print(__doc__, file=sys.stderr)
        return 2
    ok, message, delta = compare(ref_text, cand_text)
    print("threshold-sweep.tsv: %s; max cutoff delta %.1e (tolerance %.0e)%s" % (
        message, delta, TOLERANCE, "" if ok else " FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
