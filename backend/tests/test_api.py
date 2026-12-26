"""HTTP layer: validation, request IDs, size and concurrency guards, metrics, logging."""

import asyncio
import json
import logging

import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from app.data.sample_data import JOB_TEMPLATES
from app.observability import JsonFormatter, RequestContextMiddleware, batch_limiter, log_fields, request_id_var
from tests.conftest import override_settings, parse_ndjson

JD = JOB_TEMPLATES[0]["description"]


def post_screen(client, jd=JD, files=None, **data):
    files = files if files is not None else [("files", ("a.pdf", b"%PDF-1.4", "application/pdf"))]
    return client.post("/api/screen", data={"job_description": jd, **data}, files=files)


# ── validation ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"jd": "   "}, "empty_job_description"),
        ({"jd": "Python developer"}, "job_description_too_short"),
        ({"jd": "x" * 20_001}, "job_description_too_long"),
        ({"client_ids": "not json"}, "invalid_ids"),
        ({"client_ids": '["a", "b"]'}, "invalid_ids"),
        ({"client_ids": '[""]'}, "invalid_ids"),
    ],
)
def test_request_validation(client, kwargs, code):
    r = post_screen(client, **kwargs)
    assert r.status_code == 422 and r.json()["error"]["code"] == code


def test_duplicate_client_ids(client):
    files = [("files", ("a.pdf", b"x", "application/pdf"))] * 2
    r = post_screen(client, files=files, client_ids='["a", "a"]')
    assert r.json()["error"]["code"] == "invalid_ids"


def test_missing_files_field(client):
    r = client.post("/api/screen", data={"job_description": JD})
    assert r.status_code == 422 and r.json()["error"] == {
        "code": "invalid_request",
        "message": "Missing required field: files",
    }


def test_too_many_files(client):
    files = [("files", (f"{i}.pdf", b"x", "application/pdf")) for i in range(3)]
    with override_settings(max_files=2):
        r = post_screen(client, files=files)
    assert r.status_code == 422 and r.json()["error"]["code"] == "too_many_files"


def test_jobs_extract_handles_blank_and_oversized_input(client):
    assert client.post("/api/jobs/extract", json={"text": "  "}).json()["skills"] == []
    assert client.post("/api/jobs/extract", json={"text": "x" * 20_001}).status_code == 422


def test_unknown_sample_is_404(client):
    r = client.get("/api/samples/resumes/nobody.pdf")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_health_reports_engine_and_limits(client):
    body = client.get("/api/health").json()
    assert body["engine_status"] in ("ready", "fallback")
    assert body["limits"]["formats"] == [".pdf", ".docx"]
    assert body["limits"]["max_concurrent_batches"] >= 1


# ── request IDs ─────────────────────────────────────────────────────────────


def test_request_id_is_generated_and_echoed(client):
    rid = client.get("/api/health").headers["x-request-id"]
    assert len(rid) == 16 and rid.isalnum()


def test_valid_incoming_request_id_is_preserved(client):
    assert (
        client.get("/api/health", headers={"X-Request-ID": "trace-123.abc"}).headers["x-request-id"] == "trace-123.abc"
    )


def test_unsafe_incoming_request_id_is_replaced(client):
    rid = client.get("/api/health", headers={"X-Request-ID": "bad id\nwith newline"}).headers["x-request-id"]
    assert rid != "bad id\nwith newline" and len(rid) == 16


def test_errors_carry_request_id_too(client):
    assert "x-request-id" in post_screen(client, jd="").headers


# ── concurrency guard ──────────────────────────────────────────────────────


def test_server_busy_returns_429_and_lease_is_released_afterwards(client, sample_pdfs):
    files = [("files", ("maya.pdf", sample_pdfs["maya-chen"], "application/pdf"))]
    with override_settings(max_concurrent_batches=1):
        held = batch_limiter.try_acquire(1)
        assert held is not None
        r = post_screen(client, files=files)
        assert r.status_code == 429 and r.headers["retry-after"] == "5"
        assert r.json()["error"]["code"] == "server_busy"

        held.release()
        r = post_screen(client, files=files)
        assert r.status_code == 200 and parse_ndjson(r.text)[-1]["event"] == "done"
        assert batch_limiter.active == 0, "the streaming request released its slot"


def test_lease_release_is_idempotent():
    lease = batch_limiter.try_acquire(5)
    assert lease is not None and batch_limiter.active == 1
    lease.release()
    lease.release()
    assert batch_limiter.active == 0


def test_rejected_request_does_not_leak_a_slot(client):
    post_screen(client, jd="")  # fails validation before acquiring
    assert batch_limiter.active == 0


# ── body-size guard (exercised on a minimal ASGI app) ──────────────────────


async def _echo_length(request: Request) -> PlainTextResponse:
    return PlainTextResponse(str(len(await request.body())))


GUARDED = RequestContextMiddleware(Starlette(routes=[Route("/", _echo_length, methods=["POST"])]), max_body_bytes=100)


def call_asgi(app, chunks: list[bytes], headers: list[tuple[bytes, bytes]]) -> tuple[int, bytes]:
    sent: list[dict] = []
    queue = [{"type": "http.request", "body": c, "more_body": i < len(chunks) - 1} for i, c in enumerate(chunks)]

    async def receive():
        return queue.pop(0) if queue else {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "method": "POST", "path": "/", "headers": headers, "query_string": b""}
    asyncio.run(app(scope, receive, send))
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    return status, b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")


def test_declared_oversized_body_is_rejected_up_front():
    status, body = call_asgi(GUARDED, [b"x" * 10], [(b"content-length", b"500")])
    assert status == 413 and json.loads(body)["error"]["code"] == "request_too_large"


async def _raw_reader(scope, receive, send):
    """A bare ASGI app (no Starlette error middleware) that drains the body."""
    while (await receive()).get("more_body"):
        pass
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


def test_chunked_oversized_body_is_rejected_by_the_middleware_itself():
    status, _ = call_asgi(RequestContextMiddleware(_raw_reader, max_body_bytes=100), [b"x" * 60, b"x" * 60], [])
    assert status == 413


def test_chunked_oversized_upload_to_the_real_api_gets_json_413(client):
    def body():  # a generator body is sent chunked, without Content-Length
        yield b'--b\r\nContent-Disposition: form-data; name="job_description"\r\n\r\n'
        for _ in range(20):
            yield b"x" * 1024

    with override_settings(max_request_mb=0.01):  # ~10 KB
        r = client.post("/api/screen", content=body(), headers={"content-type": "multipart/form-data; boundary=b"})
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "request_too_large"
    assert "x-request-id" in r.headers
    assert client.get("/api/metrics").json()["counters"]["requests_rejected_too_large"] == 1


def test_body_within_limit_passes_through():
    assert call_asgi(GUARDED, [b"x" * 40, b"x" * 40], []) == (200, b"80")


# ── metrics and structured logs ────────────────────────────────────────────


def test_metrics_endpoint_counts_files_and_failures(client, screen, sample_pdfs):
    screen(JD, {"maya": sample_pdfs["maya-chen"], "bad": b"nope"})
    body = client.get("/api/metrics").json()
    assert body["counters"]["files_screened"] == 1
    assert body["counters"]["files_failed.invalid_pdf"] == 1
    assert body["timings"]["parse_ms"]["count"] == 2
    assert body["active_batches"] == 0


def test_json_formatter_includes_request_id_and_fields():
    token = request_id_var.set("req-42")
    try:
        record = logging.LogRecord("app", logging.INFO, __file__, 1, "batch finished", None, None)
        record.request_id = request_id_var.get()
        record.fields = log_fields(screened=3)["fields"]
        payload = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert payload["request_id"] == "req-42" and payload["screened"] == 3 and payload["msg"] == "batch finished"
