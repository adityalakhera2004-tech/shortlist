"""
Batch screening pipeline with progress events.

Pass 1 (per file):  validate → extract text → parse structure/skills
Pass 2 (batch):     build the semantic context once (JD embeddings, or the
                    batch-fitted TF-IDF vocabulary)
Pass 3 (per file):  keyword + semantic scoring → Candidate

Events (serialised as NDJSON by the route):
  {"event": "start", "total": n, "engine": "...", "job": {...}}
  {"event": "stage", "id": "...", "stage": "parsing" | "parsed" | "scoring", ...}
  {"event": "error", "id": "...", "code": "...", "message": "..."}
  {"event": "result", "id": "...", "candidate": {...}}
  {"event": "fatal", "code": "...", "message": "..."}          (batch cannot continue)
  {"event": "done", "screened": k, "failed": m, "elapsed_ms": t}

Ordering guarantees (tested in tests/test_streaming.py):
  * `start` (or `fatal`) is the first event; `done` or `fatal` is the last.
  * Each file gets exactly one terminal event, `result` or `error`, unless a
    `fatal` event ends the batch; screened + failed == total in `done`.
  * Per file: parsing → (parsed → scoring → result) | error.

CPU-bound work runs in Starlette's thread pool so the event loop stays free
for health checks and live skill extraction. If the client disconnects,
Starlette cancels this generator at its next await; no further files are
started and the batch is logged and counted as cancelled.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

from starlette.concurrency import run_in_threadpool

from app.errors import AppError, DocumentError, EngineUnavailableError
from app.observability import log_fields, metrics, timed
from app.schemas import JobProfile
from app.services.documents import extract_document
from app.services.scorer import PreparedResume, prepare_resume, score_resume
from app.services.semantic import EngineManager, get_engine_manager
from app.services.skill_extractor import build_job_profile

log = logging.getLogger(__name__)


@dataclass
class UploadedResume:
    id: str
    file_name: str
    data: bytes


def _parse_one(item: UploadedResume) -> PreparedResume:
    with timed("parse_ms"):
        doc = extract_document(item.file_name, item.data)
        return prepare_resume(item.id, item.file_name, doc)


def _error_event(file_id: str, code: str, message: str) -> dict:
    metrics.incr(f"files_failed.{code}")
    return {"event": "error", "id": file_id, "code": code, "message": message}


async def screen_batch(
    job_description: str, items: list[UploadedResume], manager: EngineManager | None = None
) -> AsyncIterator[dict]:
    started = time.perf_counter()
    manager = manager or get_engine_manager()
    screened = failed = 0
    finished = False
    metrics.incr("batches_started")
    log.info("batch started", extra=log_fields(files=len(items), bytes=sum(len(i.data) for i in items)))

    try:
        job: JobProfile = await run_in_threadpool(build_job_profile, job_description)
        try:
            engine = await run_in_threadpool(manager.get)
        except TimeoutError:
            finished = True
            yield {
                "event": "fatal",
                "code": "engine_loading",
                "message": "The semantic model is still loading. Try again in a moment.",
            }
            return
        except EngineUnavailableError as exc:
            finished = True
            yield {"event": "fatal", "code": "engine_unavailable", "message": str(exc)}
            return

        yield {"event": "start", "total": len(items), "engine": engine.name, "job": job.model_dump()}

        # Pass 1: parse every file independently; one bad file never stops the batch.
        prepared: list[PreparedResume] = []
        for item in items:
            yield {"event": "stage", "id": item.id, "stage": "parsing"}
            try:
                resume = await run_in_threadpool(_parse_one, item)
            except DocumentError as exc:
                failed += 1
                log.info("file rejected", extra=log_fields(file_id=item.id, code=exc.code))
                yield _error_event(item.id, exc.code, exc.message)
                continue
            except Exception:
                failed += 1
                log.exception("unexpected failure parsing file", extra=log_fields(file_id=item.id))
                yield _error_event(
                    item.id, "parse_failed", "Something went wrong while reading this file. Try re-exporting it."
                )
                continue
            prepared.append(resume)
            yield {
                "event": "stage",
                "id": item.id,
                "stage": "parsed",
                "pages": resume.doc.page_count,
                "words": resume.doc.word_count,
            }

        if not prepared:
            finished = True
            yield {"event": "done", "screened": 0, "failed": failed, "elapsed_ms": _ms(started)}
            return

        # Pass 2: one semantic context for the whole batch.
        try:
            with timed("context_ms"):
                ctx = await run_in_threadpool(
                    engine.build_context, job_description, job.requirements, [r.doc.text for r in prepared]
                )
        except Exception:
            finished = True
            log.exception("failed to build semantic context")
            metrics.incr("batches_fatal")
            yield {"event": "fatal", "code": "semantic_failed", "message": "Semantic scoring failed for this batch."}
            return

        # Pass 3: score each parsed resume and stream it as soon as it is ready.
        for resume in prepared:
            yield {"event": "stage", "id": resume.id, "stage": "scoring"}
            try:
                with timed("score_ms"):
                    candidate = await run_in_threadpool(score_resume, job, resume, engine, ctx)
            except AppError as exc:
                failed += 1
                yield _error_event(resume.id, exc.code, exc.message)
                continue
            except Exception:
                failed += 1
                log.exception("unexpected failure scoring file", extra=log_fields(file_id=resume.id))
                yield _error_event(
                    resume.id, "score_failed", "Scoring failed for this resume. Check the server log for details."
                )
                continue
            screened += 1
            metrics.incr("files_screened")
            yield {"event": "result", "id": resume.id, "candidate": candidate.model_dump()}

        finished = True
        yield {"event": "done", "screened": screened, "failed": failed, "elapsed_ms": _ms(started)}
    except (asyncio.CancelledError, GeneratorExit):
        metrics.incr("batches_cancelled")
        log.info(
            "batch cancelled by client", extra=log_fields(screened=screened, failed=failed, elapsed_ms=_ms(started))
        )
        raise
    finally:
        if finished:
            elapsed = _ms(started)
            metrics.observe("batch_ms", elapsed)
            log.info(
                "batch finished",
                extra=log_fields(files=len(items), screened=screened, failed=failed, elapsed_ms=elapsed),
            )


def _ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
