"""Unit tests for the Lab 002 harness. They need no model and no network."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lab002  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import compare_sweep  # noqa: E402


class TokenizerTests(unittest.TestCase):
    def test_snake_case_keeps_whole_identifier_and_parts(self):
        toks = lab002.code_tokens("SGL_MAX_BACKOFF_MS")
        self.assertIn("sgl_max_backoff_ms", toks)
        self.assertIn("backoff", toks)
        self.assertIn("max", toks)

    def test_camel_case_split(self):
        toks = lab002.code_tokens("SingleFlightGroup")
        self.assertEqual(toks, ["singleflightgroup", "single", "flight", "group"])

    def test_stopwords_and_stemming(self):
        self.assertEqual(lab002.code_tokens("how do we handle leases"), ["handle", "leas"])
        self.assertEqual(lab002.stem("claimed"), "claim")

    def test_grep_terms_keep_dotted_and_hyphenated_literals(self):
        self.assertEqual(lab002.grep_terms("where is X-Ledgerline-Signature?"), ["X-Ledgerline-Signature"])
        self.assertEqual(lab002.grep_terms("TokenBucket.consume"), ["TokenBucket.consume"])


class MethodTests(unittest.TestCase):
    docs = [("a.py", "a.py\ndef parse_duration(text): pass"),
            ("b.py", "b.py\nQUOTA = 1\nquota checks"),
            ("c.py", "c.py\nnothing relevant here")]

    def test_grep_smart_case(self):
        with tempfile.TemporaryDirectory() as d:
            g = lab002.ExactGrep(self.docs, d)
            self.assertEqual(g.search("QUOTA")[0][0], "b.py")
            self.assertEqual(len(g.search("QUOTA")), 1)
            self.assertEqual(g.search("absentliteral"), [])

    def test_bm25_ranks_rare_identifier_first(self):
        with tempfile.TemporaryDirectory() as d:
            b = lab002.BM25(self.docs, d)
            self.assertEqual(b.search("parse_duration")[0][0], "a.py")
            self.assertTrue(b.index_bytes > 0)
            self.assertEqual(b.search("zzzz"), [])


class ScoringTests(unittest.TestCase):
    def test_calibration_threshold_separates(self):
        queries = [
            {"query_id": "A", "split": "calibration", "category": "exact_symbol", "expected": ["x"]},
            {"query_id": "B", "split": "calibration", "category": "no_answer", "expected": []},
        ]
        rankings = {"A": [("x", 0.9)], "B": [("y", 0.5)]}
        t, correct, n = lab002.calibrate(queries, rankings)
        self.assertTrue(0.5 < t <= 0.9)
        self.assertEqual((correct, n), (2, 2))

    def test_rank_and_percentile(self):
        q = {"expected": ["b"]}
        self.assertEqual(lab002.rank_of(q, [("a", 1), ("b", 0.5)]), 2)
        self.assertEqual(lab002.rank_of(q, [("a", 1)]), 0)
        self.assertEqual(lab002.percentile([1, 2, 3, 4], 50), 2)
        self.assertEqual(lab002.percentile(list(range(1, 101)), 95), 95)


class GroundTruthTests(unittest.TestCase):
    def test_shipped_ground_truth_is_valid(self):
        checks = lab002.validate(lab002.load_corpus(), lab002.load_queries())
        self.assertEqual([c for c in checks if not c[2]], [])
        self.assertEqual(len(checks), 86)

    def test_validator_catches_leaked_symbol(self):
        docs = [("a.py", "a.py\nFOO = 1"), ("b.py", "b.py\nuses FOO")]
        q = [{"query_id": "X", "split": "test", "category": "exact_symbol", "expected": ["a.py"],
              "check": "only_in:FOO"}]
        self.assertFalse(lab002.validate(docs, q)[0][2])

    def test_validator_catches_present_absent_term(self):
        docs = [("a.py", "a.py\nredis client")]
        q = [{"query_id": "N", "split": "test", "category": "no_answer", "expected": [],
              "check": "absent:redis"}]
        self.assertFalse(lab002.validate(docs, q)[0][2])


class CrossFileAndSweepTests(unittest.TestCase):
    def test_validator_checks_definition_and_call_sites(self):
        docs = [("a.py", "a.py\ndef run(x):\n    pass"), ("b.py", "b.py\nrun(1)"), ("c.py", "c.py\ndef run(y): pass")]
        q = [{"query_id": "X", "split": "test", "category": "exact_cross_file", "expected": ["a.py"],
              "check": "defined:^def run\\(;mentions:run;min_files:2"}]
        self.assertFalse(lab002.validate(docs, q)[0][2])  # c.py also defines run
        q[0]["check"] = "defined:^def run\\(x;mentions:run;min_files:4"
        self.assertFalse(lab002.validate(docs, q)[0][2])  # only 3 files mention run
        q[0]["check"] = "defined:^def run\\(x;mentions:run;min_files:3"
        self.assertTrue(lab002.validate(docs, q)[0][2])

    def test_sweep_matches_false_positive_budget(self):
        queries = [
            {"query_id": "A", "split": "test", "category": "conceptual_paraphrase", "expected": ["x"]},
            {"query_id": "N1", "split": "test", "category": "no_answer", "expected": []},
            {"query_id": "N2", "split": "test", "category": "no_answer", "expected": []},
        ]
        rk = {"A": [("x", 0.6)], "N1": [("y", 0.7)], "N2": [("y", 0.5)]}
        rows = lab002.sweep(queries, rk)
        self.assertEqual([r[0] for r in rows], [0, 1, 2])
        self.assertEqual((rows[0][1], rows[0][2], rows[0][3][2]), (0, "0.700000", 0))
        self.assertEqual((rows[1][1], rows[1][2], rows[1][3][2]), (1, "0.500000", 1))
        self.assertEqual((rows[2][1], rows[2][2], rows[2][3][2]), (2, "none", 1))


class CompareSweepTests(unittest.TestCase):
    REF = ("# note\n"
           "method\tallowed_false_positives\tactual_false_positives\tcutoff\texact_unique_answered\texact_cross_file_answered\tparaphrase_answered\n"
           "semantic\t9\t9\t0.630121\t16\t9\t5\n"
           "semantic\t18\t18\tnone\t18\t10\t7\n")

    def check(self, cand):
        return compare_sweep.compare(self.REF, cand)

    def test_identical_and_1e6_cutoff_difference_pass(self):
        self.assertTrue(self.check(self.REF)[0])
        ok, _, delta = self.check(self.REF.replace("0.630121", "0.630120"))
        self.assertTrue(ok)
        self.assertAlmostEqual(delta, 1e-6, places=9)

    def test_cutoff_beyond_tolerance_fails(self):
        self.assertFalse(self.check(self.REF.replace("0.630121", "0.630140"))[0])
        self.assertFalse(self.check(self.REF.replace("0.630121", "nan"))[0])
        self.assertFalse(self.check(self.REF.replace("\tnone\t", "\t0.5\t"))[0])

    def test_count_column_difference_fails(self):
        self.assertFalse(self.check(self.REF.replace("\t16\t9\t5", "\t16\t9\t4"))[0])
        self.assertFalse(self.check(self.REF.replace("semantic\t9\t9", "semantic\t9\t8"))[0])

    def test_row_order_header_and_count_fail(self):
        lines = self.REF.splitlines(keepends=True)
        self.assertFalse(self.check("".join(lines[:2] + [lines[3], lines[2]]))[0])
        self.assertFalse(self.check(self.REF.replace("paraphrase_answered", "paraphrase"))[0])
        self.assertFalse(self.check("".join(lines[:3]))[0])
        self.assertFalse(self.check(self.REF.replace("# note", "# other"))[0])

    def test_stdin_mode_splits_on_separator(self):
        import contextlib
        import io
        old = sys.stdin
        try:
            sys.stdin = io.StringIO(self.REF + "\x1e\n" + self.REF.replace("0.630121", "0.630120"))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(compare_sweep.main(["--stdin"]), 0)
            sys.stdin = io.StringIO(self.REF + "\x1e\n" + self.REF.replace("\t16\t9\t5", "\t15\t9\t5"))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(compare_sweep.main(["--stdin"]), 1)
        finally:
            sys.stdin = old


class OutputSafetyTests(unittest.TestCase):
    def test_run_dir_is_new_child_and_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as parent:
            sentinel = os.path.join(parent, "test-results.tsv")
            with open(sentinel, "w") as fh:
                fh.write("keep me")
            first = lab002.new_run_dir(parent)
            second = lab002.new_run_dir(parent)
            self.assertNotEqual(first, second)
            self.assertEqual(os.path.dirname(first), parent)
            with open(sentinel) as fh:
                self.assertEqual(fh.read(), "keep me")
            self.assertEqual(oct(os.stat(first).st_mode & 0o777), "0o700")


if __name__ == "__main__":
    unittest.main()
