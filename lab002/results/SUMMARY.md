# Lab 002 results summary

Reference run: native Linux x86_64, Intel Xeon (8 vCPUs), Python 3.12.16,
onnxruntime 1.32.0, tokenizers 0.23.3, numpy 2.5.5, BAAI/bge-small-en-v1.5 at
revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a, no network (`unshare -rn`),
December 12, 2026. Raw data: `native-amd64/`. Docker runs on native
linux/arm64 and emulated linux/amd64 reproduced these tables (see README.md,
"Verification scope").

## Quality, test split (18 queries per bucket)

| Method | Unique R@1 | Cross-file R@1 | Cross-file R@3 | Cross-file R@5 | Cross-file MRR@5 | Paraphrase R@1 | Paraphrase R@3 | Paraphrase R@5 | Paraphrase MRR@5 | No-answer FP at calibrated cut-off | No-answer, returned anything |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| exact_grep | 1.0000 | 0.2778 | 0.3889 | 0.5556 | 0.3602 | 0.1111 | 0.3333 | 0.4444 | 0.2407 | 0/18 | 17/18 |
| bm25 | 1.0000 | 0.2222 | 0.7222 | 1.0000 | 0.5204 | 0.2222 | 0.3889 | 0.6111 | 0.3435 | 4/18 | 16/18 |
| semantic | 1.0000 | 0.5556 | 0.7778 | 0.8889 | 0.6852 | 0.3889 | 0.7222 | 0.8889 | 0.5852 | 3/18 | 18/18 |
| hybrid_rrf | 1.0000 | 0.3333 | 0.8889 | 0.9444 | 0.6157 | 0.4444 | 0.6111 | 0.8333 | 0.5713 | 4/18 | 18/18 |

At the calibrated cut-off (picked on 14 calibration queries, 7 of them near
domain no-answers):

| Method | Cut-off | Calibration correct | Unique answered | Cross-file answered | Paraphrase answered | No-answer false positives |
| --- | --- | --- | --- | --- | --- | --- |
| exact_grep | 0.750000 (share of query words matched) | 10/14 | 18 | 5 | 0 | 0 |
| bm25 | 6.076464 (BM25 score) | 11/14 | 18 | 3 | 2 | 4 |
| semantic | 0.658813 (cosine) | 11/14 | 16 | 8 | 4 | 3 |
| hybrid_rrf | 0.032655 (RRF rank agreement, not confidence) | 10/14 | 18 | 3 | 2 | 4 |

## Matched false positives (post hoc sweep)

Correct top hits left in each bucket when the cut-off allows at most N
no-answer false positives. Cut-offs come from the test no-answer scores, so
this compares methods at equal error, not at a setting you could deploy. Full
table: `native-amd64/threshold-sweep.tsv`.

| Allowed no-answer false positives | exact_grep (unique / cross-file / paraphrase) | bm25 | semantic | hybrid_rrf |
| --- | --- | --- | --- | --- |
| 0 | 18 / 5 / 0 | 16 / 1 / 0 | 15 / 7 / 2 | 0 / 0 / 0 |
| 4 | 18 / 5 / 2 (3 actual) | 18 / 3 / 2 | 16 / 9 / 5 | 18 / 3 / 2 |
| 9 | 18 / 5 / 2 | 18 / 3 / 4 | 16 / 9 / 5 | 18 / 5 / 5 (8 actual) |
| no cut-off | 18 / 5 / 2 (17 actual) | 18 / 4 / 4 (16 actual) | 18 / 10 / 7 (18 actual) | 18 / 6 / 8 (18 actual) |

Score overlap: the highest no-answer score is above most correct answers for
both scoring methods. BM25: no-answer max 13.5655 against a paraphrase max of
9.1426. Semantic: no-answer max 0.6801 (an FX rate question matched to
`billing/currency.py`) against a paraphrase mean of 0.6471 and max of 0.7102.

## Cost on this host (machine dependent)

| Method | Setup ms | Index ms | Query p50 ms | Query p95 ms | Peak RSS MB | Index on disk MB | Model on disk MB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| exact_grep | 0.00 | 0.04 | 0.172 | 0.415 | 17.8 | 0.000 | 0 |
| bm25 | 0.00 | 12.51 | 0.029 | 0.054 | 18.2 | 0.087 | 0 |
| semantic | 520.06 | 7292.08 | 7.629 | 9.712 | 310.8 | 0.086 | 133.805 |
| hybrid_rrf | 441.51 | 7349.13 | 7.763 | 9.871 | 315.5 | 0.173 | 133.805 |

Setup is the model file sha256 check plus tokenizer and ONNX session load.
Index is tokenizing (bm25) or embedding (semantic) the 56 files. Peak RSS
includes the Python interpreter (about 18 MB on its own).

## What the run shows

1. **Unique identifiers: a tie.** All four methods put the right file first
   for all 18. This bucket only shows that nothing is broken.
2. **Definitions among call sites: keyword finds every file, semantic more
   often ranks the definition first.** BM25 had the definition in its top 5 for
   18 of 18 symbols but first for only 4: files that call a function repeat its
   name more often than the file that defines it. Grep found no file at all for
   the four `Class.method` queries, because that literal string never occurs,
   and put callers first for `lock.acquire`. Semantic put the definition first
   for 10 of 18 and in the top 5 for 16. Hybrid sat in between at rank 1 (6 of
   18) and had the best rank 3 (16 of 18).
3. **Paraphrase, with its built-in bias stated.** These questions were written
   to avoid the target file's words; 4 of 18 share no token with it. On them,
   semantic (7 of 18 first, 16 in the top 5) and hybrid (8 first, 15 in the top
   5) beat BM25 (4 and 11) and grep (2 and 8).
4. **No-answer: every method answers absent features, and scores overlap.**
   Without a cut-off, semantic and hybrid always return a file, BM25 does for
   16 of 18 questions and grep for 17. At the calibrated cut-offs, false
   positives were grep 0, semantic 3, BM25 4 and hybrid 4; grep's zero comes
   with zero paraphrase answers. At equal false positives semantic kept more
   cross-file and paraphrase answers than the others (at 4 false positives:
   9 and 5, against at most 5 and 2), and slightly fewer unique exact answers
   (16 against 18). Choosing the cut-off on far out of domain questions, as an
   earlier version of this lab did, makes any method look worse on near domain
   ones.
5. **Cost.** Semantic needs a 134 MB model, about 0.5 s to load it, 7.3 s to
   embed 58 KB of code on one CPU thread, about 311 MB peak RSS against about
   18 MB for the keyword methods, and about 7.6 ms per query against 0.029 ms
   for BM25.

## Practical reading

When you know the exact name and it occurs in one place, any method works and
keyword search is far cheaper. When the name is used in many files, keyword
search finds every use but does not rank the definition first; look for the
definition explicitly or use a semantic or hybrid ranker. When the question
describes behavior in other words, semantic or hybrid ranking finds the file
more often. For any method, a top hit is not evidence that a feature exists:
on this corpus no score cut-off separated absent features from real answers.
These conclusions hold for this corpus; see ../LIMITATIONS.md.
