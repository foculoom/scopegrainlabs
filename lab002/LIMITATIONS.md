# Lab 002 limitations

- **Small synthetic corpus.** 56 short Python files from one invented service.
  Real repositories have thousands of files, generated code, tests and vendored
  dependencies. Results describe clean, distinct files, not a monorepo.
- **The unique exact bucket is easy by construction.** Each symbol occurs in
  one file, so every method found all 18 at rank 1. It is a sanity floor.
- **The cross-file bucket is small and hand built.** 18 symbols with 2 to 6
  call sites each. Keyword ranking here sees a bare name or a qualified name
  only; a developer would often search `def name` or use language tooling
  (go to definition), which this lab does not test.
- **Paraphrase queries were written by the lab author** to avoid the target
  file's identifiers (4 of 18 share no token with it). That favors semantic
  retrieval by design; how often real questions look like this is not measured.
- **One file is one retrieval unit.** No chunking, no symbol extraction, no
  repository graph. Production code search tools usually do all three.
- **One embedding model.** bge-small-en-v1.5 is a general English text model,
  not a code model. Not tested: larger or code tuned models.
- **Cut-offs.** The calibrated cut-off comes from 14 queries, enough to show
  the mechanism, not to tune a production setting. The threshold sweep picks
  cut-offs on the test scores themselves and is a post hoc comparison only.
  No method's scores separate absent features from real answers cleanly.
- **hybrid_rrf scores are rank agreement.** Many queries tie at the maximum
  RRF score (both lists rank the same file first), so a cut-off on it behaves
  in steps; at 0 allowed false positives it answers nothing.
- **Small numbers.** 18 queries per bucket; one query is 0.0556 of a bucket.
  Differences of one or two queries are not meaningful.
- **Claims were written after looking at the results.** The claim assertions
  in test-results.tsv guard the write-up against regressions. They are not
  pre-registered hypotheses.
- **Timing is one host.** Single thread ONNX Runtime on a shared x86_64 cloud
  VM; numbers vary between runs. The grep and BM25 code is simple Python, not
  ripgrep or a search engine.
- **Cross architecture determinism is partly shown.** Native arm64 Docker
  matched the x86_64 reference byte for byte. Emulated amd64 differed by 1e-6
  in two printed cutoffs, so `threshold-sweep.tsv` cutoffs are compared with a
  1e-5 tolerance. Real x86_64 Docker hardware is untested, and a larger float
  difference could still flip a near tie.
- **Docker coverage is partial.** See README.md, "Verification scope".
- **Network isolation on the reference run** used `unshare -rn`, which maps the
  user to root inside a new user namespace. It shows the run needs no network;
  it is not the unprivileged container configuration.
