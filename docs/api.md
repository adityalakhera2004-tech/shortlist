# API reference

Interactive OpenAPI docs: `http://localhost:8000/api/docs`.

Every response carries an `X-Request-ID` header. A well-formed incoming
`X-Request-ID` (1–64 chars of `A–Z a–z 0–9 . _ -`) is kept; otherwise one is
generated. The same ID appears on every log line for that request, so a
user-reported error can be traced to its logs.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Version, active engine, `engine_status` (`loading` · `ready` · `fallback` · `error`), limits |
| `GET` | `/api/metrics` | Process-local counters and p50/p95 stage latencies (last 1,000 samples), active batches |
| `GET` | `/api/jobs/templates` | The four built-in job descriptions |
| `POST` | `/api/jobs/extract` | `{"text": "..."}` → detected skills (required / preferred / soft), key phrases, requirement sentences |
| `GET` | `/api/samples/resumes` | Sample candidates |
| `GET` | `/api/samples/resumes/{id}.pdf` | A sample resume rendered as a real PDF |
| `POST` | `/api/screen` | Screen a batch; streams NDJSON (below) |

## `POST /api/screen`

`multipart/form-data`:

| Field | Required | Notes |
|---|---|---|
| `job_description` | yes | 60–20,000 characters |
| `files` | yes | 1–40 PDF or DOCX files, ≤ 8 MB each, ≤ 64 MB per request |
| `client_ids` | no | JSON array of unique strings, one per file, echoed in events. Generated if omitted |

```bash
curl -N http://localhost:8000/api/screen \
  --form-string "job_description=$(cat samples/job-descriptions/senior-react.txt)" \
  -F files=@samples/resumes/maya_chen_resume.pdf \
  -F files=@samples/resumes/docx/priya_raman_resume.docx
```

### Response: `application/x-ndjson`

One JSON object per line, flushed as each step completes:

```json
{"event": "start", "total": 2, "engine": "TF-IDF cosine", "job": {"skills": [...], "keyphrases": [...]}}
{"event": "stage", "id": "a1", "stage": "parsing"}
{"event": "stage", "id": "a1", "stage": "parsed", "pages": 1, "words": 233}
{"event": "stage", "id": "b2", "stage": "parsing"}
{"event": "error", "id": "b2", "code": "encrypted_docx", "message": "This Word document is password-protected..."}
{"event": "stage", "id": "a1", "stage": "scoring"}
{"event": "result", "id": "a1", "candidate": {"scores": {...}, "matched_skills": [...], "evidence": [...]}}
{"event": "done", "screened": 1, "failed": 1, "elapsed_ms": 412}
```

**Guarantees** (enforced by `tests/test_streaming.py`):

* The first event is `start`, or a single `fatal` if the batch can't begin.
* The last event is `done`, or `fatal` if the batch can't continue.
* Each file gets exactly one terminal event, `result` or `error`, so
  `screened + failed == total`.
* Per file: `parsing → parsed → scoring → result`, or `parsing → error`, or
  `parsing → parsed → scoring → error`.
* Results arrive in upload order. One bad file never stops the batch.

**Why NDJSON, not SSE or WebSockets.** The request is a one-shot multipart
upload, and `EventSource` cannot send a request body. A WebSocket would need a
separate upload channel. NDJSON over the same `fetch` response is one request,
works through ordinary HTTP proxies (nginx needs `proxy_buffering off`, which
the bundled config sets), and is trivial to consume with `curl -N`.

**Cancellation.** If the client disconnects, Starlette cancels the
generator at its next `await`. No further files are parsed or scored, and the
batch is counted in `batches_cancelled`. The file already being processed in
the thread pool runs to completion; its result is discarded.

### HTTP-level errors (before streaming starts)

| Status | `error.code` | When |
|---|---|---|
| 413 | `request_too_large` | Body over `MAX_REQUEST_MB`, whether declared by Content-Length or counted while streaming |
| 422 | `empty_job_description`, `job_description_too_short`, `job_description_too_long` | JD validation |
| 422 | `too_many_files`, `invalid_ids`, `invalid_request` | Batch validation |
| 429 | `server_busy` (+ `Retry-After: 5`) | `MAX_CONCURRENT_BATCHES` already running |

### Per-file error codes (`error` events)

| Code | Meaning |
|---|---|
| `unsupported_type` | Not `.pdf`/`.docx`, or a legacy `.doc` (also when renamed to `.docx`) |
| `empty_file` · `file_too_large` | 0 bytes · over `MAX_FILE_MB` (or a DOCX that unpacks to over `MAX_DOCX_UNCOMPRESSED_MB`) |
| `invalid_pdf` · `invalid_docx` | Right extension, wrong content |
| `encrypted_pdf` · `encrypted_docx` | Password-protected |
| `unreadable_pdf` · `unreadable_docx` | Damaged structure |
| `no_text` | Scanned image / no text layer: needs OCR |
| `too_little_text` | Fewer than 40 words extracted |
| `parse_failed` · `score_failed` | Unexpected failure for this file (logged with the request ID) |

### Batch-level `fatal` codes

| Code | Meaning |
|---|---|
| `engine_loading` | The model is still loading after `ENGINE_WAIT_SECONDS` |
| `engine_unavailable` | `SEMANTIC_BACKEND=transformer`/`minilm` and the model could not be loaded |
| `semantic_failed` | Building the batch's semantic context failed |
