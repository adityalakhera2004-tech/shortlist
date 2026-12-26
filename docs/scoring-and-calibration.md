# Scoring and calibration

How a resume becomes a number, why each constant has the value it has, and how
to re-derive the constants instead of trusting them.

## The pipeline in one formula

```
overall  = w · semantic + (1 − w) · keyword              w = SEMANTIC_WEIGHT (default 0.6)

keyword  = 0.75 · weighted_skill_coverage + 0.25 · keyphrase_overlap
semantic = 0.5 · cal_doc(doc_cosine) + 0.5 · cal_cov(mean_best_sentence_cosine)
```

The API returns `semantic` and `keyword` separately. The browser recomputes
`overall` locally, so moving the weighting slider re-ranks instantly with no
request.

## Keyword layer

| Element | Value | Why |
|---|---|---|
| Required skill weight | 1.0 | Lines under *Requirements*, *What you'll do* and similar headings |
| Preferred skill weight | 0.5 | *Nice to have*, *(preferred)*, *is a plus*, `Nice to have: X` inline |
| Soft-skill multiplier | × 0.6 | "Communication" is easy to claim and hard to verify from a resume |
| Implied skills | 35 single-hop rules | PostgreSQL ⇒ SQL, Next.js ⇒ React. Single-hop on purpose: Helm ⇒ Kubernetes, but that inferred Kubernetes does not then imply Docker, so evidence never gets more than one step away from the text |
| Skills vs key phrases | 75 / 25 | Skills are the primary signal; key phrases ("churn prediction") catch domain specifics outside the taxonomy |

Matching is regex-based over 130 skills and 361 aliases with explicit
boundaries (`Java` ≠ `JavaScript`, `C++` and `C#` both work). Names that are
also English words (Go, R, Express, Node) use case-sensitive patterns with
negative look-aheads ("Go" in *"Wrote services in Go"* but not *"go to the
office"*). Known limits of context-free matching are listed in the README.

## Semantic layer

Both engines compute

```
raw = 0.5 · cos(JD, resume) + 0.5 · mean over JD requirements of max over resume sentences of cos(req, sentence)
```

The second term (**requirement coverage**) is what makes scores explainable.
The resume sentence that wins the `max` for each requirement is exactly what the
UI shows as evidence. It also stops a long resume that shares vocabulary with
the JD from outscoring a shorter one that addresses every requirement.

**MiniLM** reads at most 256 word-pieces, so documents are split into 120-word
windows with stride 90 (30-word overlap, so no sentence is cut without
appearing whole in a neighbouring window). The window embeddings are
mean-pooled and re-normalised.

**TF-IDF** fits its vocabulary on the JD, every resume in the batch and a small
background corpus, so terms that appear in every resume are down-weighted. A
consequence: TF-IDF semantic scores depend slightly on batch composition
(adding a resume changes IDF). Maya Chen scores 69.5 overall in the standard
8-resume batch, 69.4 when another candidate's PDF is swapped for a DOCX, and
69.8 when screened alone. Her keyword score (78.1) is identical in all three.
Embedding scores do not have this property, because each document is embedded
independently.

## Calibration

Raw cosine values are not comparable across engines:

| Pair type | TF-IDF raw cosine | MiniLM raw cosine (typical, published ranges) |
|---|---|---|
| Unrelated resume vs JD | ~0.01–0.06 | ~0.05–0.20 |
| Strong fit | ~0.22–0.35 | ~0.60+ |

Showing raw values would make 0.3 mean "excellent" in one mode and "unrelated"
in the other. Each engine therefore maps raw values through a `Calibration`:

```
calibrated = clip((raw − low) / (high − low), 0, 1) ^ γ
```

* **low** sits at about the score of an unrelated resume, so noise maps to 0
  instead of a misleading 10–20%.
* **high** sits at about the score of a strong fit, so clear matches saturate
  near 1 instead of capping at an arbitrary 35%.
* **γ < 1** (TF-IDF only, γ = 0.6) lifts the middle of the range. TF-IDF
  cosines are sparse and bunched near zero, and a linear map compresses
  partial matches into the bottom quarter of the scale. Embeddings are already
  spread out, so MiniLM uses γ = 1.

| Engine | Document window | Coverage window | Evidence-bar window | γ | Status |
|---|---|---|---|---|---|
| TF-IDF | 0.05 – 0.38 | 0.05 – 0.34 | 0.05 – 0.45 | 0.6 | Hand-tuned on the sample set |
| all-MiniLM-L6-v2 | 0.20 – 0.72 | 0.25 – 0.75 | 0.25 – 0.75 | 1.0 | **Provisional**: from typical MiniLM ranges, not fitted to labelled data |

### How honest are these numbers?

The TF-IDF windows were tuned by eye on the same 8 sample resumes that the
benchmark reports on. That is circular, and the benchmark says so. Treat the
windows as reasonable defaults, not fitted parameters.

To make calibration reproducible rather than magic, `scripts/benchmark.py
--suggest-calibration` derives windows from the raw score distributions:
`low` is the 75th percentile of unrelated pairs and `high` is the median of
intended fits. On the sample set it suggests tighter TF-IDF windows than the
current ones:

```
doc_raw       [0.05, 0.38] → [0.04, 0.27]
coverage_raw  [0.05, 0.34] → [0.03, 0.20]
```

They were **not** adopted. With 8 candidates, a 75th percentile rests on about
6 points, and refitting to the evaluation set would only make the circularity
worse. The right next step is a held-out set of real, labelled resume/JD pairs:
fit windows on one half, report on the other.

For MiniLM, CI runs the same script on every push to `main` (job *MiniLM model
tests + benchmark*) and publishes suggested windows as an artifact. The test
`test_calibration_separates_fits_from_unrelated` checks that the provisional
windows still separate fits from unrelated resumes by more than 25 points
without saturating.

## Weighting: why 60 / 40?

The benchmark's ablation over the semantic weight (TF-IDF engine):

| w | Top-1 | NDCG@3 | Mean margin |
|---|---|---|---|
| 0.0 (keyword only) | 100% | 1.000 | 44.9 |
| 0.6 (default) | 100% | 1.000 | 49.0 |
| 1.0 (semantic only) | 100% | 0.961 | 51.7 |

The sample set is too easy to justify 60/40 empirically: keyword-only already
ranks every intended candidate first. The default is a design choice, not a
measured optimum. The semantic term is what can rescue a candidate who
describes the right work in different words, and the keyword term keeps
rankings anchored to named, checkable skills. Pure semantic scoring slightly
hurts the ordering of runner-ups (NDCG@3 drops to 0.961). That is why the
weight is user-adjustable in the UI rather than hard-coded.
