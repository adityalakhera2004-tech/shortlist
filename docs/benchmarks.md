# Benchmarks: TF-IDF vs. sentence embeddings

```bash
cd backend
python scripts/benchmark.py                                      # TF-IDF
python scripts/benchmark.py --engine transformer --suggest-calibration
```

## What is measured

| Metric | Meaning |
|---|---|
| Top-1 | Share of the 4 roles whose intended candidate ranks first |
| MRR | Mean reciprocal rank of the intended candidate |
| NDCG@3 | Ordering of the top 3 against graded labels (2 = intended fit, 1 = adjacent, 0 = unrelated) |
| Margin | Overall score of the intended candidate minus the runner-up |
| Raw AUC | P(a relevant pair's raw document cosine > an unrelated pair's) |
| Paraphrase probe | Cosine for 6 requirement/resume-line pairs with **no shared content words**, vs. an unrelated line |
| Latency | Cold first-pass parse/score per resume; warm end-to-end 40-resume batch with the share spent parsing (in-process, no HTTP) |

Labels and probes live in `backend/app/data/sample_data.py` (`EVAL_RELEVANCE`,
`PARAPHRASE_PROBES`).

**Caveat:** 8 fictional candidates × 4 roles, written alongside the scoring
code. This is a regression benchmark and a sanity check. It is not evidence
of real-world accuracy.

## Results

### TF-IDF (measured)

2-vCPU Intel Xeon @ 2.1 GHz, CPU only. Ranking results are identical on
Python 3.10, 3.12 and 3.13 (pinned by `tests/test_golden.py`); latency is not.

| Semantic weight | Top-1 | MRR | NDCG@3 | Mean margin | Min margin |
|---|---|---|---|---|---|
| 0.0 (keyword only) | 100% | 1.00 | 1.000 | 44.9 | 36.0 |
| 0.4 | 100% | 1.00 | 1.000 | 47.6 | 37.6 |
| **0.6 (default)** | **100%** | **1.00** | **1.000** | **49.0** | **38.4** |
| 0.8 | 100% | 1.00 | 0.970 | 50.3 | 39.2 |
| 1.0 (semantic only) | 100% | 1.00 | 0.961 | 51.7 | 37.9 |

* Raw document-similarity AUC: **0.976**
* Paraphrase probe: paraphrase **0.010** vs. unrelated **0.000**; the
  paraphrase scored higher in only **1 of 6** pairs
* Latency for a warm 40-resume batch, same machine, same pinned packages:

  | Interpreter | Batch | Per resume | Share spent extracting text |
  |---|---|---|---|
  | Python 3.13 (system build) | 1.4–1.6 s | 36–41 ms | 92–93% |
  | Python 3.12 (standalone build) | 2.1–2.2 s | 52–55 ms | 95% |
  | Python 3.10 (standalone build) | 2.7–2.9 s | 67–73 ms | 95% |

  Scoring is ≈2.5 ms/resume and the batch context ≈7 ms on every interpreter;
  the spread is all in pdfminer's pure-Python layout analysis.

### all-MiniLM-L6-v2 (run in CI)

The model could not be downloaded in the environment where this document was
written, so no MiniLM numbers are reported here rather than guessed ones. The
*MiniLM model tests + benchmark* CI job runs the identical script on every push
to `main`. It writes the table to the job summary and uploads
`benchmark-minilm.json`. Paste that table here once it has run.

What the real-model tests assert (they fail CI if violated):

* Paraphrases beat unrelated lines in at least 5 of 6 probe pairs, by a mean
  margin > 0.1 cosine.
* The intended candidate ranks first for all 4 roles.
* Provisional calibration separates intended fits from unrelated resumes by
  more than 25 points without saturating.

## Reading the results

**Where TF-IDF fails.** The paraphrase probe is the clearest result.
*"Experience running container orchestration platforms"* and *"Operated
Kubernetes clusters"* share no tokens, so their TF-IDF cosine is exactly 0.
That is the false-rejection pattern of keyword-based ATS filters, and the
reason a sentence-embedding engine exists. The unit test
`test_tfidf_cannot_match_paraphrases_without_shared_words` pins this
limitation.

**Why TF-IDF still ranks well here.** The sample resumes name their tools
explicitly, so vocabulary overlap is a strong signal. Real resumes paraphrase
far more than these do; expect the gap between engines to be larger on real
data than this benchmark can show.

**Where the time goes.** PDF extraction (pdfplumber layout analysis) takes
over 90% of batch time, more than 10× the cost of scoring. Speeding up large batches means parallelising
extraction across processes, not optimising the scorer. See the README's
trade-offs section.

**Expected MiniLM cost.** Each resume needs roughly 2–4 window embeddings plus
one embedding per sentence (~30–40). That is a few hundred milliseconds per
resume on a laptop CPU, plus a one-off model load of a few seconds. The
`batch_40` figures from CI replace this estimate.
