"""
Request IDs, structured logging, in-process metrics and an upload-size guard.

Everything here is deliberately dependency-free. `RequestContextMiddleware` is a
pure ASGI middleware rather than Starlette's BaseHTTPMiddleware because the
latter buffers streaming responses and does not propagate context variables
into the response body iterator; the screening endpoint relies on both.
"""

from __future__ import annotations

import json
import logging
import re
import statistics
import threading
import time
import uuid
from collections import Counter, deque
from contextvars import ContextVar
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.errors import AppError

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._\-]{1,64}$")

access_log = logging.getLogger("app.access")


# ── Logging ──────────────────────────────────────────────────────────────────


class _ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Structured fields go in `extra={"fields": {...}}`."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + f".{int(record.msecs):03d}Z",
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        payload.update(getattr(record, "fields", {}) or {})
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    """Human-readable `key=value` lines for local development."""

    def format(self, record: logging.LogRecord) -> str:
        base = (
            f"{self.formatTime(record, '%H:%M:%S')} {record.levelname:<7} "
            f"[{getattr(record, 'request_id', '-')}] {record.name}: {record.getMessage()}"
        )
        fields = getattr(record, "fields", None)
        if fields:
            base += " " + " ".join(f"{k}={v}" for k, v in fields.items())
        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)
        return base


def configure_logging(fmt: str = "text", level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter() if fmt == "json" else TextFormatter())
    handler.addFilter(_ContextFilter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    # Uvicorn's own access log duplicates ours (which carries the request ID).
    logging.getLogger("uvicorn.access").disabled = True
    for noisy in ("pdfminer", "pypdf", "httpx", "sentence_transformers.SentenceTransformer", "docx"):
        logging.getLogger(noisy).setLevel(logging.ERROR)


def log_fields(**fields: Any) -> dict[str, Any]:
    """Shorthand: log.info("msg", extra=log_fields(a=1))."""
    return {"fields": fields}


# ── Metrics ──────────────────────────────────────────────────────────────────


class Metrics:
    """Thread-safe counters plus recent-latency summaries (last N samples).

    Good enough for a single-process service and a `/api/metrics` debug view;
    a multi-replica deployment would export these to Prometheus instead.
    """

    def __init__(self, window: int = 1000):
        self._lock = threading.Lock()
        self._counters: Counter[str] = Counter()
        self._timings: dict[str, deque[float]] = {}
        self._window = window
        self.started_at = time.time()

    def incr(self, name: str, value: int = 1) -> None:
        with self._lock:
            self._counters[name] += value

    def observe(self, name: str, ms: float) -> None:
        with self._lock:
            self._timings.setdefault(name, deque(maxlen=self._window)).append(ms)

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._timings.clear()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            counters = dict(sorted(self._counters.items()))
            timings = {}
            for name, values in sorted(self._timings.items()):
                ordered = sorted(values)
                timings[name] = {
                    "count": len(ordered),
                    "p50_ms": round(statistics.median(ordered), 2),
                    "p95_ms": round(ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))], 2),
                    "max_ms": round(ordered[-1], 2),
                }
        return {"uptime_s": round(time.time() - self.started_at, 1), "counters": counters, "timings": timings}


metrics = Metrics()


class _Timer:
    def __init__(self, name: str):
        self.name = name

    def __enter__(self) -> _Timer:
        self.start = time.perf_counter()
        return self

    def __exit__(self, *exc: object) -> None:
        self.ms = (time.perf_counter() - self.start) * 1000
        metrics.observe(self.name, self.ms)


def timed(name: str) -> _Timer:
    return _Timer(name)


# ── Concurrency guard ───────────────────────────────────────────────────────


class BatchLimiter:
    """Non-blocking cap on concurrent screening batches.

    Screening is CPU-bound; queueing extra batches behind a thread pool only
    makes every client slower, so excess requests are rejected with 429 and
    retried by the client instead.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.active = 0

    def try_acquire(self, limit: int) -> BatchLease | None:
        with self._lock:
            if self.active >= limit:
                return None
            self.active += 1
            return BatchLease(self)

    def _release(self) -> None:
        with self._lock:
            self.active = max(0, self.active - 1)


class BatchLease:
    """Releasable exactly once, so it can be released from several code paths."""

    def __init__(self, limiter: BatchLimiter):
        self._limiter = limiter
        self._released = False

    def release(self) -> None:
        if not self._released:
            self._released = True
            self._limiter._release()


batch_limiter = BatchLimiter()


# ── ASGI middleware ─────────────────────────────────────────────────────────


class RequestTooLargeError(AppError):
    """Raised from inside the ASGI receive channel once the body exceeds the limit.

    It is an AppError so FastAPI's exception handlers turn it into a JSON 413
    wherever it surfaces (usually during multipart parsing); the middleware
    also catches it directly as a fallback for apps without those handlers.
    """

    def __init__(self, limit_bytes: int):
        super().__init__(
            "request_too_large",
            f"The upload is larger than {limit_bytes / 1024 / 1024:g} MB in total. Send fewer files per batch.",
            413,
        )


class RequestContextMiddleware:
    """Assigns a request ID, enforces a request-body limit and logs timing.

    * Honours a well-formed incoming `X-Request-ID`, otherwise generates one,
      and echoes it on the response.
    * Rejects bodies over `max_body_bytes` with 413: up front when
      Content-Length is declared, and while streaming when it is not.
    * Logs one access line when the response finishes, with time-to-first-byte
      and total duration (they differ a lot for the streamed /api/screen).
    """

    def __init__(self, app: ASGIApp, max_body_bytes: int | None = None):
        self.app = app
        self._max_body_bytes = max_body_bytes  # None → read settings per request

    @property
    def max_body_bytes(self) -> int:
        if self._max_body_bytes is not None:
            return self._max_body_bytes
        from app.config import settings

        return settings.max_request_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        incoming = headers.get("x-request-id", "")
        rid = incoming if _REQUEST_ID_RE.match(incoming) else uuid.uuid4().hex[:16]
        token = request_id_var.set(rid)
        start = time.perf_counter()
        state: dict[str, Any] = {"status": 0, "ttfb": None, "started": False, "too_large": False}
        limit = self.max_body_bytes

        async def send_wrapper(message: Message, *, ours: bool = False) -> None:
            # Once the body limit has been crossed, whatever the app sends (FastAPI turns
            # any exception during multipart parsing into a generic 400) is replaced by a 413.
            if state["too_large"] and not ours:
                if message["type"] == "http.response.start" and not state["started"]:
                    await self._reject_too_large(lambda m: send_wrapper(m, ours=True), limit)
                return
            if message["type"] == "http.response.start":
                state["status"] = message["status"]
                state["started"] = True
                state["ttfb"] = (time.perf_counter() - start) * 1000
                message.setdefault("headers", [])
                message["headers"] = [*message["headers"], (b"x-request-id", rid.encode())]
            await send(message)

        try:
            declared = headers.get("content-length")
            if declared and declared.isdigit() and int(declared) > limit:
                await self._reject_too_large(lambda m: send_wrapper(m, ours=True), limit)
                return

            received = 0

            async def receive_wrapper() -> Message:
                nonlocal received
                message = await receive()
                if message["type"] == "http.request":
                    received += len(message.get("body", b""))
                    if received > limit:
                        state["too_large"] = True
                        raise RequestTooLargeError(limit)
                return message

            try:
                await self.app(scope, receive_wrapper, send_wrapper)
            except RequestTooLargeError:
                if not state["started"]:
                    await self._reject_too_large(lambda m: send_wrapper(m, ours=True), limit)
        finally:
            total = (time.perf_counter() - start) * 1000
            path = scope.get("path", "")
            if path.startswith("/api/") and path != "/api/health":
                metrics.incr(f"http_responses_{state['status'] // 100}xx")
                access_log.info(
                    "%s %s -> %s",
                    scope.get("method"),
                    path,
                    state["status"],
                    extra=log_fields(
                        ttfb_ms=round(state["ttfb"] or total, 1),
                        duration_ms=round(total, 1),
                    ),
                )
            request_id_var.reset(token)

    async def _reject_too_large(self, send: Any, limit: int) -> None:
        body = json.dumps({"error": RequestTooLargeError(limit).to_dict()}).encode()
        metrics.incr("requests_rejected_too_large")
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
            }
        )
        await send({"type": "http.response.body", "body": body})
