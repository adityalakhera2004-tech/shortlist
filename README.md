# Shortlist

**[Live demo](https://shortlist-pe2l.onrender.com)** (free hosting: the first visit after a quiet spell takes about a minute)

**Resume screening that shows its work.** Shortlist ranks a batch of PDF/DOCX
resumes against a job description by combining taxonomy-based skill matching
with sentence-level semantic similarity. Results stream to the browser one
candidate at a time, and every score comes with the resume line that supports
each requirement.

[![CI](https://github.com/adityalakhera2004-tech/shortlist/actions/workflows/ci.yml/badge.svg)](https://github.com/adityalakhera2004-tech/shortlist/actions/workflows/ci.yml)
![Python 3.10–3.12](https://img.shields.io/badge/python-3.10%E2%80%933.12-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

![Ranked candidates dashboard](docs/images/dashboard.png)

| | |
|---|---|
| **Hybrid ranking** | 130-skill taxonomy (361 aliases, 35 implied-skill rules) + `all-MiniLM-L6-v2` embeddings, with a deterministic TF-IDF engine as fallback |
| **Explainable** | Matched/missing/implied skills, a written rationale, and the best resume sentence for every JD requirement |
| **Streaming API** | One multipart upload → NDJSON events; candidates render as they're scored; client disconnects stop the work |
| **Fault-tolerant ingestion** | Every file ends with a score or one of 13 typed error codes (encrypted, scanned, corrupt, zip bomb…); one bad file never stops a batch |
| **Production guards** | Request IDs end to end, JSON logs, per-stage latency metrics, request-size (413) and concurrency (429) limits |
| **Tested** | 133 backend tests (94% coverage) + 8 real-model tests in CI, 33 frontend tests, golden-score regression guard |

## Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser · React 18"]
        UI["JD editor · uploader<br/>ranked list · evidence drawer"]
        RANK["lib/ranking.js<br/>re-weight · filter · sort"]
    end

    subgraph Edge["nginx (Docker)"]
        PROXY["/api reverse proxy<br/>proxy_buffering off"]
    end

    subgraph API["FastAPI · Uvicorn"]
        MW["RequestContextMiddleware<br/>request ID · 413 guard · access log"]
        ROUTE["POST /api/screen<br/>validation · 429 batch limiter"]
        subgraph Pipeline["Screening pipeline (thread pool)"]
            P1["Pass 1 · per file<br/>PDF: pdfplumber → pypdf<br/>DOCX: python-docx<br/>clean · lemmatise · profile"]
            P2["Pass 2 · once per batch<br/>embed JD requirements<br/>or fit TF-IDF vocabulary"]
            P3["Pass 3 · per file<br/>keyword layer + semantic layer<br/>→ calibrated score + evidence"]
        end
        ENG{{"EngineManager<br/>MiniLM ⟷ TF-IDF"}}
        MET[("/api/metrics<br/>counters · p50/p95")]
    end

    UI -- "multipart: JD + files" --> PROXY --> MW --> ROUTE --> P1 --> P2 --> P3
    P2 -.-> ENG
    P3 -.-> ENG
    P3 -- "NDJSON: start · stage · result · error · done" --> UI
    UI --> RANK
    Pipeline -.-> MET
```

The server returns semantic and keyword scores separately, so the browser
re-ranks instantly when the weighting slider moves, with no new request.
Details: [docs/api.md](docs/api.md) ·
[docs/scoring-and-calibration.md](docs/scoring-and-calibration.md).

## Quick start

### Docker (recommended)

```bash
docker compose up --build                          # TF-IDF engine, ~1 min build
SHORTLIST_ENGINE=minilm docker compose up --build  # all-MiniLM-L6-v2 baked into the image
```

Open **http://localhost:8080** for the UI, or http://localhost:8000/api/docs
for the API docs. Images run as non-root, need no network at runtime and log
JSON.

### Local development

Requires Python 3.10–3.12 and Node.js 18+.

```bash
make install     # backend venv (TF-IDF deps + dev tools), NLTK data, npm packages
make api         # terminal 1 → http://localhost:8000
make web         # terminal 2 → http://localhost:5173 (proxies /api to :8000)
```

<details>
<summary>Without make / with the MiniLM engine</summary>

```bash
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-lite.txt -r requirements-dev.txt
python -m nltk.downloader stopwords wordnet omw-1.4
SEMANTIC_BACKEND=tfidf uvicorn app.main:app --reload --port 8000

# MiniLM instead: CPU-only PyTorch first (skips ~2 GB of CUDA wheels), then the full requirements
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
SEMANTIC_BACKEND=auto uvicorn app.main:app --port 8000    # or =transformer to forbid fallback

cd ../frontend && npm ci && npm run dev
```

One-click launchers for demos (install everything on first run):
`scripts/start-demo.bat` (Windows) and `./scripts/start-demo.sh`.
</details>

Sample data lives in [`samples/`](samples): 8 resumes as PDF and DOCX, 4 job
descriptions, and 6 deliberately broken files for exercising error handling.
[docs/demo-guide.md](docs/demo-guide.md) is a scripted walkthrough.

## Public demo (single container)

The root [`Dockerfile`](Dockerfile) builds the UI and lets FastAPI serve it
next to the API (`STATIC_DIR`), with the TF-IDF engine, `MAX_FILES=20`,
`MAX_CONCURRENT_BATCHES=1` and JSON logs. [`render.yaml`](render.yaml) deploys
it to Render's free plan (512 MB RAM, 0.1 CPU). To redeploy, push to `main`.

Peak memory while screening 20 sample files was about 400 MB with TF-IDF. A
model with MiniLM's architecture peaked at about 1 GB, so the free plan runs
TF-IDF only. A free instance sleeps after 15 minutes without traffic and takes
about a minute to wake.

## How scoring works

```
overall  = 0.6 · semantic + 0.4 · keyword                (weight adjustable in the UI)
keyword  = 0.75 · weighted skill coverage + 0.25 · key-phrase overlap
semantic = 0.5 · cal(doc cosine) + 0.5 · cal(mean over JD requirements of best-matching resume sentence)
```

* **Keyword layer.** Required skills weigh 1.0 and nice-to-haves 0.5,
  inferred from JD headings and inline markers (`Nice to have: Rust`, `X is a
  plus`). Soft skills are multiplied by 0.6. Single-hop implications let
  PostgreSQL satisfy SQL, labelled as *implied* in the UI.
* **Semantic layer.** *Requirement coverage* finds the best resume sentence
  for each JD requirement. That sentence is both the score input and the
  evidence shown to the reviewer. MiniLM embeds long documents as overlapping
  120-word windows (stride 90), mean-pooled.
* **Calibration.** The engines' raw cosines live on different scales (TF-IDF
  ≈ 0.01–0.35, MiniLM ≈ 0.05–0.7+), so each maps raw values through
  `clip((raw − low)/(high − low))^γ`. The rationale for every constant, and a
  frank account of how they were chosen, is in
  [docs/scoring-and-calibration.md](docs/scoring-and-calibration.md).

![Requirement-level evidence](docs/images/evidence.png)

## Streaming protocol (summary)

`POST /api/screen` (multipart: `job_description`, `files[]`, optional
`client_ids`) responds with `application/x-ndjson`:

```json
{"event": "start", "total": 2, "engine": "TF-IDF cosine", "job": {...}}
{"event": "stage", "id": "a1", "stage": "parsing"}
{"event": "stage", "id": "a1", "stage": "parsed", "pages": 1, "words": 233}
{"event": "error", "id": "b2", "code": "encrypted_docx", "message": "..."}
{"event": "stage", "id": "a1", "stage": "scoring"}
{"event": "result", "id": "a1", "candidate": {...}}
{"event": "done", "screened": 1, "failed": 1, "elapsed_ms": 412}
```

Guaranteed and tested: `start` comes first and `done` last (or a single
`fatal`). Every file gets exactly one `result` or `error`, so `screened +
failed == total`. Results arrive in upload order. NDJSON over a `fetch`
stream was chosen over SSE because `EventSource` can't send a request body,
and over WebSockets because this is one upload with one response. Full
reference, including all error codes: [docs/api.md](docs/api.md).

## Operational behaviour

| Concern | Behaviour |
|---|---|
| Tracing | `X-Request-ID` honoured or generated, echoed on every response, and stamped on every log line (pure ASGI middleware, so it survives streaming) |
| Logs | `LOG_FORMAT=json` (Docker default) or readable `key=value` text; access log with time-to-first-byte *and* total duration |
| Metrics | `GET /api/metrics`: files screened/failed by code, batches started/cancelled/rejected, p50/p95 for parse, context, score and batch |
| Request size | 413 when Content-Length exceeds `MAX_REQUEST_MB`, and also while streaming a chunked body (FastAPI would otherwise report a generic 400) |
| Per file | 8 MB cap; DOCX archives checked for uncompressed size before parsing (zip-bomb guard); only the first 15 PDF pages are read |
| Concurrency | `MAX_CONCURRENT_BATCHES` (default 2) running batches; extra requests get 429 + `Retry-After` instead of queueing behind a CPU-bound thread pool |
| Cancellation | Client disconnect cancels the pipeline at its next `await`; no new files start |
| Model loading | Background thread at start-up; `/api/health` reports `loading`/`ready`/`fallback`/`error`. `auto` falls back to TF-IDF; `transformer` (alias `minilm`) fails loudly instead |

## Testing

```bash
make test          # backend (pytest + coverage) and frontend (vitest)
make lint          # ruff + eslint
make typecheck     # mypy
make test-model    # real all-MiniLM-L6-v2 tests (needs the full requirements)
make bench         # ranking + latency benchmark (ENGINE=transformer for MiniLM)
```

| Suite | Covers |
|---|---|
| `test_golden.py` | All 96 published TF-IDF scores (8 candidates × 4 roles × 3 components), so refactors can't silently move results |
| `test_documents.py` | Encrypted, owner-password-only, truncated, image-only and junk-prefixed PDFs; page limit; encrypted, legacy, corrupt-XML, zip-bomb and empty DOCX; DOCX ↔ PDF profile parity |
| `test_streaming.py` | Event-ordering invariants, partial failures, fatal paths, client cancellation, metrics |
| `test_api.py` | Validation, request IDs, 413 (declared and chunked), 429 and slot release, JSON log format |
| `test_skills.py` | Aliases, word boundaries, case-sensitive names, plurals, required/preferred inference, implication, keyword maths |
| `test_semantic_unit.py` | Calibration properties, windowing coverage, pooling, engine fallback vs strict mode, TF-IDF's paraphrase blind spot |
| `test_transformer_model.py` | **Real MiniLM**: embedding shape/norm, paraphrase > unrelated, top-1 per role, calibration separation |
| `frontend/src/lib/__tests__` | Ranking/filter/sort rules, re-weighting, tier boundaries, median, CSV escaping, NDJSON chunk/UTF-8 reassembly |

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs lint,
type-check and tests on Python 3.10 and 3.12 with a 90% coverage floor, plus
the frontend lint/test/build. On `main` it also runs the real-model tests and
the TF-IDF vs MiniLM benchmark, then builds both Docker images and
smoke-tests a PDF + DOCX upload through nginx.

## Benchmarks

On the bundled sample set (TF-IDF engine, 2-vCPU Xeon): the intended
candidate ranks first for all 4 roles (NDCG@3 1.0, mean margin 49 points).
A 40-resume batch takes **1.4–2.9 s** depending on the Python build, over
90% of it in PDF text extraction. The
paraphrase probe shows why the embedding engine exists: for requirement/resume
pairs with no shared words, TF-IDF cosine is ≈0. Full tables, the weighting
ablation and caveats are in [docs/benchmarks.md](docs/benchmarks.md).

## Configuration

| Variable | Default | |
|---|---|---|
| `SEMANTIC_BACKEND` | `auto` | `auto` (MiniLM, fall back to TF-IDF) · `transformer`/`minilm` (no fallback) · `tfidf` |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Any sentence-transformers model (recalibrate after changing) |
| `SEMANTIC_WEIGHT` | `0.6` | Default semantic share of the overall score |
| `MAX_FILE_MB` / `MAX_REQUEST_MB` / `MAX_FILES` | `8` / `64` / `40` | Upload limits |
| `MAX_CONCURRENT_BATCHES` | `2` | Batches screened at once; more get 429 |
| `MAX_PAGES` / `MAX_DOCX_UNCOMPRESSED_MB` | `15` / `50` | Parsing limits |
| `ENGINE_WAIT_SECONDS` | `120` | How long a request waits for the model to load |
| `LOG_FORMAT` / `LOG_LEVEL` | `text` / `INFO` | `json` in Docker |
| `NLTK_AUTO_DOWNLOAD` | `1` | `0` in Docker (corpora are baked into the image) |
| `CORS_ORIGINS` | `http://localhost:5173,…` | Only needed when the UI calls the API cross-origin |

## Project structure

```
backend/
  app/
    main.py, config.py, errors.py, observability.py   app wiring, settings, error model, logging/metrics/guards
    routes/          health + metrics, jobs, samples, screening
    services/
      documents.py         format dispatch → pdf_parser.py · docx_parser.py
      text_processing.py   normalisation, tokenising, stopwords, lemmatisation
      skill_extractor.py   taxonomy matching, required/preferred inference, key phrases
      resume_profile.py    contact, sections, roles, years of experience, education
      semantic.py          TF-IDF and MiniLM engines, calibration, EngineManager
      scorer.py            keyword layer, combined score, rationale, evidence
      screening.py         three-pass streaming pipeline
    data/            skill taxonomy, templates, sample candidates, eval labels
  scripts/           benchmark.py, generate_sample_resumes.py
  tests/             pytest suites + golden scores
frontend/
  src/lib/           api.js (NDJSON reader), ranking.js, scoring.js (+ __tests__)
  src/components/    editor, uploader, list, filters, evidence drawer
  nginx.conf, Dockerfile
docs/                api.md, scoring-and-calibration.md, benchmarks.md, demo-guide.md
samples/             resumes (PDF + DOCX), job descriptions, error-test files
docker-compose.yml, Makefile, .github/workflows/ci.yml
```

## Trade-offs and limitations

* **Evaluation is small and circular.** 8 fictional candidates × 4 roles,
  written alongside the TF-IDF calibration. The benchmark is a regression
  check, not evidence of real-world accuracy. The next step is a held-out set
  of real, labelled pairs.
* **MiniLM calibration is provisional.** Its windows come from typical
  MiniLM cosine ranges, not fitted data. CI publishes data-derived suggestions
  on every `main` build.
* **Taxonomy matching is context-free.** "Spark plugs" matches Spark,
  "Rust-belt" matches Rust, and React Native counts as React. Covering a new
  domain means curating new taxonomy entries.
* **TF-IDF scores depend on the batch** (IDF is fitted per batch), by a few
  tenths of a point. Embedding scores don't.
* **No OCR.** Scanned resumes are detected (`no_text`) but not read.
* **Single process by design.** Metrics, the model and the batch limiter are
  per-process. Scaling out means more containers behind a load balancer, with
  metrics exported to Prometheus rather than read from `/api/metrics`.
* **Parsing dominates latency** (35–70 ms/resume to extract vs ~2.5 ms to score). Larger
  batches would gain most from parallelising extraction across processes.
* **Stateless.** Nothing is stored: there is no persistence, auth or audit
  trail. That keeps resumes off disk, but it isn't a multi-user product.
* **A ranking aid, not a decision-maker.** Read the resumes behind the
  scores, especially when the semantic and keyword scores disagree (the
  rationale flags this).

## License

MIT. See [LICENSE](LICENSE).
