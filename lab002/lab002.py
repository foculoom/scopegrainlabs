#!/usr/bin/env python3
"""Lab 002: keyword versus semantic retrieval on one synthetic code corpus.

Usage:
  python3 lab002.py run --out-parent DIR     full benchmark; writes a new unique child of DIR
  python3 lab002.py method NAME --out FILE   internal: one method in its own process

Everything runs offline. The semantic method needs the pinned ONNX model in
LAB002_MODEL_DIR (default /opt/lab002/model), checked against model-sha256.txt.
"""
import argparse
import hashlib
import json
import math
import os
import platform
import re
import resource
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
CORPUS_DIR = os.path.join(ROOT, "corpus", "ledgerline")
QUERIES_TSV = os.path.join(ROOT, "queries.tsv")
MODEL_SHA_FILE = os.path.join(ROOT, "model-sha256.txt")
VERSIONS_ENV = os.path.join(ROOT, "versions.env")
LAB_VERSION = "0.2.0"
METHODS = ["exact_grep", "bm25", "semantic", "hybrid_rrf"]
CATEGORIES = ["exact_unique", "exact_cross_file", "conceptual_paraphrase", "no_answer"]
ANSWERABLE = CATEGORIES[:3]
TOP_K = 10
RRF_K = 60
RRF_DEPTH = 50
LATENCY_REPEATS = 5
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
BM25_K1 = 1.2
BM25_B = 0.75

STOPWORDS = frozenset("""
a an and are as at be been but by can do does did for from had has have how i if in into is it its
of on or our so than that the their them then there these they this those to us was we were what
when where which who whom why will with without would you your yet
""".split())


# ---------------------------------------------------------------- corpus and queries

def load_corpus():
    docs = []
    for dirpath, dirnames, filenames in os.walk(CORPUS_DIR):
        dirnames.sort()
        for name in sorted(filenames):
            if name.endswith(".py"):
                path = os.path.join(dirpath, name)
                doc_id = os.path.relpath(path, CORPUS_DIR).replace(os.sep, "/")
                with open(path, encoding="utf-8") as fh:
                    docs.append((doc_id, doc_id + "\n" + fh.read()))
    docs.sort()
    return docs


def load_queries():
    with open(QUERIES_TSV, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    header = lines[0].split("\t")
    rows = []
    for line in lines[1:]:
        values = line.split("\t")
        if len(values) != len(header):
            raise SystemExit("queries.tsv: wrong column count in: " + line[:40])
        row = dict(zip(header, values))
        row["expected"] = [d for d in row["expected_doc_ids"].split("|") if d]
        rows.append(row)
    return rows


def validate(docs, queries):
    """Integrity checks on the ground truth. Returns a list of (name, observed, ok)."""
    ids = {d for d, _ in docs}
    texts = dict(docs)
    checks = []
    seen = set()
    for q in queries:
        qid = q["query_id"]
        ok = qid not in seen and q["category"] in CATEGORIES and q["split"] in ("calibration", "test")
        seen.add(qid)
        if q["category"] == "no_answer":
            ok = ok and not q["expected"]
        else:
            ok = ok and len(q["expected"]) >= 1 and all(e in ids for e in q["expected"])
        check = q["check"]
        if check.startswith("only_in:"):
            literal = check[len("only_in:"):]
            holders = sorted(d for d, t in docs if literal in t.split("\n", 1)[1])
            ok = ok and holders == sorted(q["expected"])
        elif check.startswith("defined:"):
            parts = dict(item.split(":", 1) for item in check.split(";"))
            definers = sorted(d for d, t in docs if re.search(parts["defined"], t.split("\n", 1)[1], re.M))
            word = re.compile(r"\b" + re.escape(parts["mentions"]) + r"\b")
            mentions = sum(1 for _, t in docs if word.search(t.split("\n", 1)[1]))
            ok = ok and definers == sorted(q["expected"]) and mentions >= int(parts["min_files"])
        elif check.startswith("absent:"):
            for pattern in check[len("absent:"):].split("|"):
                rx = re.compile(pattern, re.IGNORECASE)
                if any(rx.search(t) for t in texts.values()):
                    ok = False
        elif check != "none":
            ok = False
        checks.append(("ground_truth_" + qid, "ok" if ok else "violated", ok))
    return checks


# ---------------------------------------------------------------- tokenization

_IDENT = re.compile(r"[A-Za-z0-9_]+")
_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")


def stem(word):
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    if len(word) > 4 and word.endswith("es"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def code_tokens(text):
    """Code aware tokens: the whole identifier plus its snake_case and camelCase parts."""
    out = []
    for match in _IDENT.finditer(text):
        ident = match.group(0)
        parts = []
        for chunk in ident.split("_"):
            parts.extend(_CAMEL.findall(chunk))
        lowered = ident.lower()
        if len(parts) > 1 and lowered not in STOPWORDS:
            out.append(lowered)
        for part in parts:
            p = part.lower()
            if len(p) >= 2 and p not in STOPWORDS:
                out.append(stem(p))
    return out


_GREP_TERM = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*[A-Za-z0-9_]|[A-Za-z0-9_]")


def grep_terms(query):
    terms = []
    for t in _GREP_TERM.findall(query):
        if len(t) >= 2 and t.lower() not in STOPWORDS and t not in terms:
            terms.append(t)
    return terms


# ---------------------------------------------------------------- methods

class ExactGrep:
    """ripgrep style literal search with smart case: a lowercase term matches any case."""

    def __init__(self, docs, workdir):
        self.docs = docs
        self.lower = [(d, t.lower()) for d, t in docs]
        self.index_bytes = 0

    def search(self, query):
        terms = grep_terms(query)
        if not terms:
            return []
        hits = []
        for (doc_id, text), (_, low) in zip(self.docs, self.lower):
            matched, count = 0, 0
            for term in terms:
                n = low.count(term) if term == term.lower() else text.count(term)
                if n:
                    matched += 1
                    count += n
            if matched:
                hits.append((doc_id, round(matched / len(terms), 6), count))
        hits.sort(key=lambda h: (-h[1], -h[2], h[0]))
        return [(d, s) for d, s, _ in hits[:TOP_K]]


class BM25:
    def __init__(self, docs, workdir):
        self.doc_ids = [d for d, _ in docs]
        self.tfs = []
        df = {}
        for _, text in docs:
            tf = {}
            for tok in code_tokens(text):
                tf[tok] = tf.get(tok, 0) + 1
            self.tfs.append(tf)
            for tok in tf:
                df[tok] = df.get(tok, 0) + 1
        self.lengths = [sum(tf.values()) for tf in self.tfs]
        self.avgdl = sum(self.lengths) / len(self.lengths)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        path = os.path.join(workdir, "bm25-index.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"doc_ids": self.doc_ids, "tfs": self.tfs, "idf": self.idf}, fh, sort_keys=True)
        self.index_bytes = os.path.getsize(path)

    def search(self, query, depth=TOP_K):
        qtoks = code_tokens(query)
        scored = []
        for doc_id, tf, dl in zip(self.doc_ids, self.tfs, self.lengths):
            s = 0.0
            for tok in qtoks:
                f = tf.get(tok)
                if f:
                    s += self.idf[tok] * f * (BM25_K1 + 1) / (f + BM25_K1 * (1 - BM25_B + BM25_B * dl / self.avgdl))
            if s > 0:
                scored.append((doc_id, round(s, 6)))
        scored.sort(key=lambda h: (-h[1], h[0]))
        return scored[:depth]


def read_versions():
    out = {}
    with open(VERSIONS_ENV, encoding="utf-8") as fh:
        for line in fh:
            if "=" in line and not line.startswith("#"):
                key, value = line.strip().split("=", 1)
                out[key] = value
    return out


def preflight():
    """Fail with a plain message, not a traceback, when prerequisites are missing."""
    missing = []
    import importlib.util
    for mod in ("numpy", "onnxruntime", "tokenizers"):
        # find_spec only: importing here would inflate the parent RSS that each
        # method process starts from.
        if importlib.util.find_spec(mod) is None:
            missing.append("Python package " + mod)
    for name in ("model.onnx", "tokenizer.json"):
        if not os.path.isfile(os.path.join(model_dir(), name)):
            missing.append(os.path.join(model_dir(), name))
    if missing:
        raise SystemExit("lab002: missing prerequisites (install requirements.txt and run "
                         "scripts/fetch_model.py, or set LAB002_MODEL_DIR): " + ", ".join(missing))


def model_dir():
    return os.environ.get("LAB002_MODEL_DIR", "/opt/lab002/model")


def verify_model_files():
    """Check every pinned model file against model-sha256.txt before use."""
    expected = {}
    with open(MODEL_SHA_FILE, encoding="utf-8") as fh:
        for line in fh:
            if line.strip() and not line.startswith("#"):
                digest, name = line.split()
                expected[name] = digest
    sizes = {}
    for name, digest in expected.items():
        path = os.path.join(model_dir(), name)
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
        if h.hexdigest() != digest:
            raise SystemExit("model file checksum mismatch: " + name)
        sizes[name] = os.path.getsize(path)
    return expected, sizes


class Semantic:
    """BAAI/bge-small-en-v1.5 through ONNX Runtime on CPU, CLS pooling, cosine similarity."""

    def __init__(self, docs, workdir):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.np = np
        t0 = time.perf_counter_ns()
        _, sizes = verify_model_files()
        self.model_bytes = sum(sizes.values())
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        self.session = ort.InferenceSession(os.path.join(model_dir(), "model.onnx"), opts,
                                            providers=["CPUExecutionProvider"])
        self.tok = Tokenizer.from_file(os.path.join(model_dir(), "tokenizer.json"))
        self.tok.enable_truncation(512)
        self.setup_ms = (time.perf_counter_ns() - t0) / 1e6
        self.doc_ids = [d for d, _ in docs]
        self.truncated = 0
        vecs = [self.embed(text, count_truncation=True) for _, text in docs]
        self.matrix = np.stack(vecs)
        path = os.path.join(workdir, "embeddings.npy")
        np.save(path, self.matrix)
        self.index_bytes = os.path.getsize(path)

    def embed(self, text, count_truncation=False):
        np = self.np
        enc = self.tok.encode(text)
        if count_truncation and enc.overflowing:
            self.truncated += 1
        feeds = {
            "input_ids": np.array([enc.ids], dtype=np.int64),
            "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([enc.type_ids], dtype=np.int64),
        }
        cls = self.session.run(["last_hidden_state"], feeds)[0][0, 0, :]
        return (cls / np.linalg.norm(cls)).astype(np.float32)

    def search(self, query, depth=TOP_K):
        q = self.embed(BGE_QUERY_PREFIX + query)
        sims = self.matrix @ q
        scored = [(d, round(float(s), 6)) for d, s in zip(self.doc_ids, sims)]
        scored.sort(key=lambda h: (-h[1], h[0]))
        return scored[:depth]


class HybridRRF:
    """Reciprocal rank fusion of BM25 and semantic rankings (k=60, depth 50)."""

    def __init__(self, docs, workdir):
        self.bm25 = BM25(docs, workdir)
        self.sem = Semantic(docs, workdir)
        self.index_bytes = self.bm25.index_bytes + self.sem.index_bytes
        self.model_bytes = self.sem.model_bytes
        self.truncated = self.sem.truncated
        self.setup_ms = self.sem.setup_ms

    def search(self, query):
        fused = {}
        for ranking in (self.bm25.search(query, RRF_DEPTH), self.sem.search(query, RRF_DEPTH)):
            for rank, (doc_id, _) in enumerate(ranking, start=1):
                fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (RRF_K + rank)
        scored = [(d, round(s, 6)) for d, s in fused.items()]
        scored.sort(key=lambda h: (-h[1], h[0]))
        return scored[:TOP_K]


CLASSES = {"exact_grep": ExactGrep, "bm25": BM25, "semantic": Semantic, "hybrid_rrf": HybridRRF}


def peak_rss_kib():
    """VmHWM of this process. Unlike ru_maxrss it is not inherited from the parent across exec."""
    try:
        with open("/proc/self/status", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1])
    except OSError:
        pass
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def run_method(name, out_path):
    """Build one index and run every query, in a fresh process so peak RSS is per method."""
    docs = load_corpus()
    queries = load_queries()
    with tempfile.TemporaryDirectory(prefix="lab002-index-") as workdir:
        t0 = time.perf_counter_ns()
        engine = CLASSES[name](docs, workdir)
        build_ms = (time.perf_counter_ns() - t0) / 1e6
        rankings = {}
        for q in queries:
            rankings[q["query_id"]] = engine.search(q["query"])
        samples = []
        for _ in range(LATENCY_REPEATS):
            for q in queries:
                t = time.perf_counter_ns()
                again = engine.search(q["query"])
                samples.append((time.perf_counter_ns() - t) / 1e6)
                if again != rankings[q["query_id"]]:
                    raise SystemExit(name + ": nondeterministic ranking for " + q["query_id"])
        result = {
            "method": name,
            "build_ms": build_ms,
            "setup_ms": getattr(engine, "setup_ms", 0.0),
            "latency_ms": samples,
            "rankings": rankings,
            "index_bytes": engine.index_bytes,
            "model_bytes": getattr(engine, "model_bytes", 0),
            "truncated_docs": getattr(engine, "truncated", 0),
            "peak_rss_kib": peak_rss_kib(),
        }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh)


# ---------------------------------------------------------------- scoring

def top1_score(ranking):
    return ranking[0][1] if ranking else 0.0


def is_correct_top1(q, ranking):
    return bool(ranking) and ranking[0][0] in q["expected"]


def calibrate(queries, rankings):
    """Pick the abstention threshold that maximizes accuracy on the calibration split.

    An answerable query counts as correct when its top hit is right and clears the
    threshold; a no-answer query counts as correct when its top score is below it.
    Ties go to the lowest threshold, which favors answering.
    """
    cal = [q for q in queries if q["split"] == "calibration"]
    scores = sorted({top1_score(rankings[q["query_id"]]) for q in cal})
    candidates = [scores[0] - 1e-6]
    candidates += [(a + b) / 2 for a, b in zip(scores, scores[1:])]
    candidates += [scores[-1] + 1e-6]
    best = None
    for t in candidates:
        correct = 0
        for q in cal:
            r = rankings[q["query_id"]]
            s = top1_score(r)
            if q["category"] == "no_answer":
                correct += s < t or not r
            else:
                correct += is_correct_top1(q, r) and s >= t
        if best is None or correct > best[1]:
            best = (t, correct)
    return best[0], best[1], len(cal)


def rank_of(q, ranking, k=5):
    for i, (doc_id, _) in enumerate(ranking[:k], start=1):
        if doc_id in q["expected"]:
            return i
    return 0


def fmt(x):
    return "%.4f" % x


def percentile(values, p):
    ordered = sorted(values)
    idx = max(0, math.ceil(p / 100.0 * len(ordered)) - 1)
    return ordered[idx]


# ---------------------------------------------------------------- full run

def package_versions():
    out = {}
    for mod in ("numpy", "onnxruntime", "tokenizers"):
        try:
            out[mod] = __import__(mod).__version__
        except Exception as exc:  # recorded, not fatal, for the keyword only methods
            out[mod] = "unavailable (" + type(exc).__name__ + ")"
    return out


def cpu_model():
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as fh:
            for line in fh:
                if line.lower().startswith(("model name", "hardware", "cpu model")):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def new_run_dir(out_parent):
    """A supplied directory is only a parent: each run gets a new private child."""
    os.makedirs(out_parent, exist_ok=True)
    return tempfile.mkdtemp(prefix="lab002-run-", dir=out_parent)


def token_overlap(q, texts):
    """Distinct query tokens (BM25 tokenizer) that also occur in an expected file."""
    qt = set(code_tokens(q["query"]))
    best = 0
    for doc_id in q["expected"]:
        best = max(best, len(qt & set(code_tokens(texts[doc_id]))))
    return best


def sweep(queries, rk):
    """Post hoc operating points on the test split: for each allowed number of
    no-answer false positives, the lowest cut-off that stays within it, and how
    many answerable queries still get a correct top hit above it.
    A query is answered when its top score is strictly greater than the cut-off."""
    test = [q for q in queries if q["split"] == "test"]
    noans = [top1_score(rk[q["query_id"]]) for q in test if q["category"] == "no_answer" and rk[q["query_id"]]]
    n_no = sum(1 for q in test if q["category"] == "no_answer")
    candidates = [None] + sorted(set(noans))
    rows = []
    for budget in range(0, n_no + 1):
        for t in candidates:
            fp = sum(1 for s in noans if t is None or s > t)
            if fp <= budget:
                break
        counts = []
        for cat in ANSWERABLE:
            counts.append(sum(1 for q in test if q["category"] == cat and is_correct_top1(q, rk[q["query_id"]])
                              and (t is None or top1_score(rk[q["query_id"]]) > t)))
        rows.append((budget, fp, "none" if t is None else "%.6f" % t, counts))
    return rows


def run_all(out_parent, label):
    preflight()
    out = new_run_dir(out_parent)
    docs = load_corpus()
    texts = dict(docs)
    queries = load_queries()
    checks = validate(docs, queries)
    method_results = {}
    with tempfile.TemporaryDirectory(prefix="lab002-work-") as work:
        for name in METHODS:
            path = os.path.join(work, name + ".json")
            proc = subprocess.run([sys.executable, os.path.abspath(__file__), "method", name, "--out", path],
                                  timeout=900)
            if proc.returncode != 0:
                raise SystemExit("method failed: " + name)
            with open(path, encoding="utf-8") as fh:
                method_results[name] = json.load(fh)

    test = [q for q in queries if q["split"] == "test"]
    overlaps = {q["query_id"]: token_overlap(q, texts) for q in queries if q["category"] != "no_answer"}
    rows = []
    per_query = []
    score_rows = []
    timing_rows = []
    sweep_rows = []
    summary = {}
    for name in METHODS:
        res = method_results[name]
        rk = res["rankings"]
        threshold, cal_correct, cal_n = calibrate(queries, rk)
        summary[name] = {"sweep": {}}
        for split in ("calibration", "test"):
            for cat in CATEGORIES:
                qs = [q for q in queries if q["split"] == split and q["category"] == cat]
                n = len(qs)
                if not n:
                    continue
                tops = [top1_score(rk[q["query_id"]]) for q in qs]
                if cat == "no_answer":
                    returned = sum(1 for q in qs if rk[q["query_id"]])
                    fp = sum(1 for q in qs if rk[q["query_id"]] and top1_score(rk[q["query_id"]]) >= threshold)
                    metrics = [("n", str(n)), ("returned_any", str(returned)),
                               ("fpr_unthresholded", fmt(returned / n)),
                               ("false_positives_at_threshold", str(fp)), ("fpr_at_threshold", fmt(fp / n))]
                    stats = {"n": n, "fpr_unthresholded": returned / n, "fpr": fp / n, "fp": fp}
                else:
                    ranks = [rank_of(q, rk[q["query_id"]]) for q in qs]
                    r1 = sum(1 for r in ranks if r == 1) / n
                    r3 = sum(1 for r in ranks if 1 <= r <= 3) / n
                    r5 = sum(1 for r in ranks if 1 <= r <= 5) / n
                    mrr = sum(1.0 / r for r in ranks if r) / n
                    answered = sum(1 for q in qs if is_correct_top1(q, rk[q["query_id"]])
                                   and top1_score(rk[q["query_id"]]) >= threshold)
                    metrics = [("n", str(n)), ("recall_at_1", fmt(r1)), ("recall_at_3", fmt(r3)),
                               ("recall_at_5", fmt(r5)), ("mrr_at_5", fmt(mrr)),
                               ("correct_top1_at_threshold", str(answered))]
                    stats = {"n": n, "r1": r1, "r3": r3, "r5": r5, "mrr": mrr, "answered": answered}
                if split == "test":
                    summary[name][cat] = stats
                    score_rows.append((name, cat, fmt(statistics.mean(tops)), fmt(max(tops)), fmt(min(tops))))
                for metric, value in metrics:
                    rows.append((name, split, cat, metric, value))
        rows.append((name, "calibration", "all", "calibration_correct", "%d/%d" % (cal_correct, cal_n)))
        score_rows.append((name, "threshold", "%.6f" % threshold, "-", "-"))
        summary[name]["threshold"] = threshold
        for budget, fp, t, counts in sweep(queries, rk):
            sweep_rows.append((name, str(budget), str(fp), t) + tuple(str(x) for x in counts))
            summary[name]["sweep"][budget] = counts
        for q in queries:
            r = rk[q["query_id"]]
            rank = rank_of(q, r)
            abstained = (not r) or top1_score(r) < threshold
            per_query.append((name, q["query_id"], q["split"], q["category"],
                              "|".join(d for d, _ in r[:5]) or "-", "%.6f" % top1_score(r),
                              str(int(1 <= rank <= 1)), str(int(1 <= rank <= 3)), str(int(1 <= rank <= 5)),
                              fmt(1.0 / rank if rank else 0.0), str(int(abstained)),
                              str(overlaps.get(q["query_id"], "-"))))
        lat = res["latency_ms"]
        setup = res.get("setup_ms", 0.0)
        timing_rows.append((name, "%.2f" % setup, "%.2f" % (res["build_ms"] - setup), "%.2f" % res["build_ms"],
                            "%.3f" % percentile(lat, 50), "%.3f" % percentile(lat, 95),
                            "%.1f" % (res["peak_rss_kib"] / 1024.0), "%.3f" % (res["index_bytes"] / 1e6),
                            "%.3f" % (res["model_bytes"] / 1e6), str(len(lat))))

    para = [q for q in test if q["category"] == "conceptual_paraphrase"]
    rows.append(("-", "test", "conceptual_paraphrase", "queries_sharing_no_token_with_target",
                 str(sum(1 for q in para if overlaps[q["query_id"]] == 0))))
    rows.append(("-", "test", "conceptual_paraphrase", "mean_shared_tokens_with_target",
                 fmt(statistics.mean(overlaps[q["query_id"]] for q in para))))

    # Claims the write-up makes, rechecked on every run. They were written after
    # looking at results on the reference host, so they are regression guards for
    # the write-up, not pre-registered hypotheses.
    s = summary
    eu, ec, pa, na = CATEGORIES
    sw = lambda m, b, cat: s[m]["sweep"][b][ANSWERABLE.index(cat)]
    claims = [
        ("claim_exact_unique_r1_equal_all_methods", len({s[m][eu]["r1"] for m in METHODS}) == 1),
        ("claim_semantic_beats_bm25_and_grep_cross_file_r1",
         s["semantic"][ec]["r1"] > max(s["bm25"][ec]["r1"], s["exact_grep"][ec]["r1"])),
        ("claim_bm25_cross_file_r5_complete_and_above_semantic",
         s["bm25"][ec]["r5"] == 1.0 and s["bm25"][ec]["r5"] > s["semantic"][ec]["r5"]),
        ("claim_semantic_beats_bm25_and_grep_paraphrase_r1",
         s["semantic"][pa]["r1"] > max(s["bm25"][pa]["r1"], s["exact_grep"][pa]["r1"])),
        ("claim_hybrid_paraphrase_r1_at_least_semantic", s["hybrid_rrf"][pa]["r1"] >= s["semantic"][pa]["r1"]),
        ("claim_semantic_and_hybrid_always_return_on_no_answer",
         s["semantic"][na]["fpr_unthresholded"] == 1.0 and s["hybrid_rrf"][na]["fpr_unthresholded"] == 1.0),
        ("claim_grep_threshold_abstains_but_answers_no_paraphrase",
         s["exact_grep"][na]["fp"] == 0 and s["exact_grep"][pa]["answered"] == 0),
        ("claim_at_4_false_positives_semantic_answers_most_cross_file_and_paraphrase",
         all(sw("semantic", 4, cat) > sw(m, 4, cat) for m in METHODS if m != "semantic" for cat in (ec, pa))),
        ("claim_at_4_false_positives_semantic_answers_fewest_exact_unique",
         all(sw("semantic", 4, eu) < sw(m, 4, eu) for m in METHODS if m != "semantic")),
    ]
    assertions = list(checks)
    assertions.append(("corpus_documents", str(len(docs)), len(docs) == 56))
    assertions.append(("test_queries_per_bucket",
                       "/".join(str(sum(1 for q in test if q["category"] == c)) for c in CATEGORIES),
                       all(sum(1 for q in test if q["category"] == c) == 18 for c in CATEGORIES)))
    assertions.append(("semantic_truncated_docs", str(method_results["semantic"]["truncated_docs"]),
                       method_results["semantic"]["truncated_docs"] == 0))
    for cname, ok in claims:
        assertions.append((cname, "true" if ok else "false", ok))

    def write(name, header, body):
        with open(os.path.join(out, name), "w", encoding="utf-8") as fh:
            fh.write(header)
            for row in body:
                fh.write("\t".join(row) + "\n")

    write("test-results.tsv", "kind\tmethod\tsplit\tcategory\tname\tvalue\tresult\n",
          [("metric",) + r + ("RECORDED",) for r in rows] +
          [("assert", "-", "-", "-", a, o, "PASS" if ok else "FAIL") for a, o, ok in assertions])
    write("threshold-sweep.tsv",
          "# Post hoc: cut-offs chosen on the test no-answer scores themselves, to compare methods at equal false positives.\n"
          "# Answered = correct top hit with a top score strictly above the cut-off. 18 queries per bucket.\n"
          "method\tallowed_false_positives\tactual_false_positives\tcutoff\texact_unique_answered\texact_cross_file_answered\tparaphrase_answered\n",
          sweep_rows)
    write("per-query.tsv", "method\tquery_id\tsplit\tcategory\ttop5_doc_ids\ttop1_score\thit_at_1\thit_at_3\thit_at_5\t"
          "reciprocal_rank_at_5\tabstained\tshared_tokens_with_target\n", per_query)
    write("scores.tsv", "# Test split top-1 scores. Float values may differ in the last digits across CPUs.\n"
          "# hybrid_rrf scores are reciprocal rank fusion sums: rank agreement, not confidence.\n"
          "method\tcategory_or_threshold\tmean_or_value\tmax\tmin\n", score_rows)
    write("timings.tsv", "# Machine dependent. Wall clock on this host, single thread ONNX Runtime; RSS includes the Python interpreter.\n"
          "# setup_ms: model file sha256 check, tokenizer and ONNX session load. index_ms: tokenizing or embedding the corpus.\n"
          "method\tsetup_ms\tindex_ms\ttotal_build_ms\tquery_p50_ms\tquery_p95_ms\tpeak_rss_mb\tindex_disk_mb\tmodel_disk_mb\tlatency_samples\n",
          timing_rows)
    shas = {}
    try:
        shas, _ = verify_model_files()
    except (OSError, SystemExit) as exc:
        shas = {"error": str(exc)}
    file_bytes = sum(len(t.split("\n", 1)[1].encode()) for _, t in docs)
    indexed_bytes = sum(len(t.encode()) for _, t in docs)
    versions = read_versions()
    with open(os.path.join(out, "environment.txt"), "w", encoding="utf-8") as fh:
        fh.write("lab_version=%s\nruntime_label=%s\n" % (LAB_VERSION, label))
        fh.write("os=%s\narchitecture=%s\ncpu=%s\ncpu_count=%s\n" % (platform.platform(), platform.machine(), cpu_model(), os.cpu_count()))
        fh.write("python=%s\n" % platform.python_version())
        for mod, ver in package_versions().items():
            fh.write("%s=%s\n" % (mod, ver))
        fh.write("model=%s revision=%s\n" % (versions["MODEL_REPO"], versions["MODEL_REVISION"]))
        for name, digest in sorted(shas.items()):
            fh.write("model_sha256 %s  %s\n" % (digest, name))
        fh.write("corpus_documents=%d corpus_file_bytes=%d indexed_bytes_with_path_line=%d\n" % (len(docs), file_bytes, indexed_bytes))
        fh.write("queries=%d (calibration %d, test %d)\n" % (len(queries), len(queries) - len(test), len(test)))
        fh.write("onnxruntime_threads=1 latency_repeats=%d top_k=%d rrf_k=%d\n" % (LATENCY_REPEATS, TOP_K, RRF_K))
    failed = [a for a, _, ok in assertions if not ok]
    for name in METHODS:
        print("%-10s R@1 unique %s  cross_file %s  paraphrase %s  no_answer FPR %s (unthresholded %s)" % (
            name, fmt(s[name][eu]["r1"]), fmt(s[name][ec]["r1"]), fmt(s[name][pa]["r1"]),
            fmt(s[name][na]["fpr"]), fmt(s[name][na]["fpr_unthresholded"])))
    print("assertions: %d passed, %d failed" % (len(assertions) - len(failed), len(failed)))
    for a in failed:
        print("FAIL " + a)
    print("results: " + out)
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out-parent", required=True)
    r.add_argument("--label", default=os.environ.get("LAB002_RUNTIME_LABEL", "native"))
    m = sub.add_parser("method")
    m.add_argument("name", choices=METHODS)
    m.add_argument("--out", required=True)
    args = parser.parse_args()
    if args.cmd == "run":
        sys.exit(run_all(args.out_parent, args.label))
    run_method(args.name, args.out)


if __name__ == "__main__":
    main()
