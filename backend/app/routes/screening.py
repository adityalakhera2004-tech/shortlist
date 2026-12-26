import json
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from app.config import settings
from app.errors import AppError
from app.observability import batch_limiter, metrics
from app.services.screening import UploadedResume, screen_batch

router = APIRouter(tags=["screening"])


def _validate_jd(job_description: str) -> str:
    text = (job_description or "").strip()
    if not text:
        raise AppError("empty_job_description", "Add a job description before screening resumes.", 422)
    if len(text) < settings.min_jd_chars:
        raise AppError(
            "job_description_too_short",
            f"The job description is {len(text)} characters; "
            f"add at least {settings.min_jd_chars} so skills can be detected.",
            422,
        )
    if len(text) > settings.max_jd_chars:
        raise AppError(
            "job_description_too_long",
            f"The job description is {len(text):,} characters; the limit is {settings.max_jd_chars:,}.",
            422,
        )
    return text


def _parse_ids(raw: str | None, count: int) -> list[str]:
    if not raw:
        return [uuid.uuid4().hex[:12] for _ in range(count)]
    try:
        ids = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AppError("invalid_ids", "client_ids must be a JSON array of strings.", 422) from exc
    if not isinstance(ids, list) or len(ids) != count or not all(isinstance(i, str) and i for i in ids):
        raise AppError("invalid_ids", "client_ids must list one non-empty string per uploaded file.", 422)
    if len(set(ids)) != len(ids):
        raise AppError("invalid_ids", "client_ids must be unique.", 422)
    return ids


@router.post("/screen")
async def screen_resumes(
    job_description: str = Form(...),
    files: list[UploadFile] = File(...),
    client_ids: str | None = Form(None),
) -> StreamingResponse:
    """Screen a batch of PDF/DOCX resumes against a job description.

    Streams newline-delimited JSON progress events (application/x-ndjson) so the
    UI can show per-file status as each resume is parsed and scored. See
    app/services/screening.py for the event schema and ordering guarantees.
    """
    jd = _validate_jd(job_description)
    if not files:
        raise AppError("no_files", "Upload at least one resume.", 422)
    if len(files) > settings.max_files:
        raise AppError("too_many_files", f"Upload at most {settings.max_files} resumes per batch.", 422)
    ids = _parse_ids(client_ids, len(files))

    lease = batch_limiter.try_acquire(settings.max_concurrent_batches)
    if lease is None:
        metrics.incr("batches_rejected_busy")
        raise AppError(
            "server_busy",
            "The server is already screening other batches. Try again in a few seconds.",
            429,
            headers={"Retry-After": "5"},
        )

    try:
        # Read everything now: UploadFile handles are closed once this function returns.
        # Reading max+1 bytes is enough to detect oversized files without holding more.
        items = []
        for cid, upload in zip(ids, files, strict=True):
            data = await upload.read(settings.max_file_bytes + 1)
            items.append(UploadedResume(id=cid, file_name=upload.filename or "resume", data=data))
            await upload.close()
    except BaseException:
        lease.release()
        raise

    async def body() -> AsyncIterator[str]:
        try:
            async for event in screen_batch(jd, items):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        finally:
            lease.release()

    return StreamingResponse(
        body(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        # Also released here: if the client disconnects before the first byte, the
        # body generator never starts and its `finally` never runs. Release is idempotent.
        background=BackgroundTask(lease.release),
    )
