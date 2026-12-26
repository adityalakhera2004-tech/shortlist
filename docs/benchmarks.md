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

### all-MiniLM-L6-v2 (measured in CI)

GitHub Actions `ubuntu-latest`, Python 3.12, CPU only
([run](https://github.com/adityalakhera2004-tech/shortlist/actions/runs/51928604671)).

| Semantic weight | Top-1 | MRR | NDCG@3 | Mean margin | Min margin |
|---|---|---|---|---|---|
| 0.0 (keyword only) | 100% | 1.00 | 1.000 | 44.9 | 36.0 |
| 0.4 | 100% | 1.00 | 0.991 | 37.5 | 30.6 |
| **0.6 (default)** | **100%** | **1.00** | **0.991** | **33.5** | **27.9** |
| 0.8 | 100% | 1.00 | 0.982 | 28.9 | 21.7 |
| 1.0 (semantic only) | 100% | 1.00 | 0.982 | 23.8 | 14.3 |

* Raw document-similarity AUC: **0.957**
* Paraphrase probe: paraphrase **0.346** vs. unrelated **0.106**; the
  paraphrase scored higher in **6 of 6** pairs
* Latency: cold first pass 44.9 ms parse and 156.6 ms score per resume, 110.5 ms
  batch context. A warm 40-resume batch takes 8.3 s (208 ms per resume, 22% of
  it parsing)
* Suggested calibration from this sample set (not adopted): document
  [0.47, 0.79], coverage [0.37, 0.61]

### Side by side (weight 0.6)

| | TF-IDF | MiniLM |
|---|---|---|
| Top-1 | 100% | 100% |
| NDCG@3 | 1.000 | 0.991 |
| Mean margin | 49.0 | 33.5 |
| Raw document AUC | 0.976 | 0.957 |
| Paraphrase pairs ranked correctly | 1 of 6 | 6 of 6 |

On this small, keyword-heavy sample set TF-IDF separates candidates slightly
better. MiniLM's advantage is matching paraphrases.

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

**MiniLM cost.** A warm batch costs about 208 ms per resume on the CI runner,
and parsing drops to 22% of the time, so embedding is the main cost.
