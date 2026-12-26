"""Streaming protocol: event ordering, partial failures, fatal paths and cancellation."""

import asyncio
from collections import defaultdict

import pytest

from app.data.sample_data import JOB_TEMPLATES
from app.errors import EngineUnavailableError
from app.observability import metrics
from app.services import screening
from app.services.sample_docx import render_resume_docx
from app.services.screening import UploadedResume, screen_batch
from app.services.semantic import TfidfEngine

JD = JOB_TEMPLATES[0]["description"]


def assert_protocol(events: list[dict], ids: list[str]) -> None:
    """The invariants documented in app/services/screening.py."""
    assert events[0]["event"] == "start" and events[0]["total"] == len(ids)
    assert events[-1]["event"] == "done"
    assert sum(e["event"] in ("start", "done") for e in events) == 2

    per_file: dict[str, list[str]] = defaultdict(list)
    for e in events[1:-1]:
        per_file[e["id"]].append(e.get("stage") or e["event"])
    assert set(per_file) == set(ids)
    for seq in per_file.values():
        assert seq in (
            ["parsing", "parsed", "scoring", "result"],
            ["parsing", "error"],
            ["parsing", "parsed", "scoring", "error"],
        )

    results = sum(e["event"] == "result" for e in events)
    errors = sum(e["event"] == "error" for e in events)
    assert events[-1]["screened"] == results and events[-1]["failed"] == errors
    assert results + errors == len(ids)


def test_mixed_batch_over_http(screen, sample_pdfs):
    files = {
        "maya": sample_pdfs["maya-chen"],
        "priya_docx": render_resume_docx({**_resume("priya-raman")}),
        "scan": b"%PDF-1.4\n%%EOF",
        "fake": b"not a pdf",
        "corrupt_docx": b"PK\x03\x04 junk",
        "lukas": sample_pdfs["lukas-brandt"],
    }
    names = {"priya_docx": "priya.docx", "corrupt_docx": "c.docx"}
    events = screen(JD, files, names)
    assert_protocol(events, list(files))
    codes = {e["id"]: e["code"] for e in events if e["event"] == "error"}
    assert codes == {"scan": "unreadable_pdf", "fake": "invalid_pdf", "corrupt_docx": "invalid_docx"}
    docx_result = next(e for e in events if e["event"] == "result" and e["id"] == "priya_docx")
    assert docx_result["candidate"]["source_format"] == "docx"


def test_all_files_failing_still_ends_with_done(screen):
    events = screen(JD, {"a": b"nope", "b": b""})
    assert events[0]["event"] == "start"
    assert events[-1] == {**events[-1], "event": "done", "screened": 0, "failed": 2}
    assert not any(e["event"] == "result" for e in events)


def test_results_stream_in_upload_order(screen, sample_pdfs):
    order = ["wei-zhang", "maya-chen", "arjun-mehta"]
    events = screen(JD, {k: sample_pdfs[k] for k in order})
    assert [e["id"] for e in events if e["event"] == "result"] == order


# ── pipeline-level paths that HTTP tests can't easily reach ────────────────


def _resume(resume_id: str) -> dict:
    from app.data.sample_data import get_resume

    resume = get_resume(resume_id)
    assert resume is not None
    return resume


def collect(agen, stop_after_results: int | None = None) -> list[dict]:
    async def run():
        events = []
        async for event in agen:
            events.append(event)
            if stop_after_results and sum(e["event"] == "result" for e in events) >= stop_after_results:
                await agen.aclose()
                break
        return events

    return asyncio.run(run())


class FakeManager:
    def __init__(self, engine=None, exc: Exception | None = None):
        self.engine, self.exc = engine, exc

    def get(self, timeout=None):
        if self.exc:
            raise self.exc
        return self.engine


@pytest.fixture
def items(sample_pdfs):
    return [UploadedResume(id=k, file_name=f"{k}.pdf", data=v) for k, v in list(sample_pdfs.items())[:4]]


@pytest.mark.parametrize(
    ("exc", "code"),
    [(TimeoutError(), "engine_loading"), (EngineUnavailableError("model missing"), "engine_unavailable")],
)
def test_engine_problems_end_the_batch_with_a_single_fatal_event(items, exc, code):
    events = collect(screen_batch(JD, items, manager=FakeManager(exc=exc)))
    assert events == [{**events[0], "event": "fatal", "code": code}]


def test_context_failure_is_fatal_after_parsing(items):
    class BrokenEngine(TfidfEngine):
        def build_context(self, *args, **kwargs):
            raise RuntimeError("boom")

    events = collect(screen_batch(JD, items, manager=FakeManager(BrokenEngine())))
    assert events[0]["event"] == "start"
    assert events[-1] == {"event": "fatal", "code": "semantic_failed", "message": events[-1]["message"]}
    assert not any(e["event"] in ("result", "done") for e in events)


def test_one_scoring_failure_does_not_stop_the_batch(items, monkeypatch):
    real = screening.score_resume

    def flaky(job, resume, engine, ctx):
        if resume.id == items[1].id:
            raise ValueError("unexpected")
        return real(job, resume, engine, ctx)

    monkeypatch.setattr(screening, "score_resume", flaky)
    events = collect(screen_batch(JD, items, manager=FakeManager(TfidfEngine())))
    assert_protocol(events, [i.id for i in items])
    assert [e["code"] for e in events if e["event"] == "error"] == ["score_failed"]
    assert metrics.snapshot()["counters"]["files_failed.score_failed"] == 1


def test_client_cancellation_stops_work_and_is_counted(items, monkeypatch):
    scored: list[str] = []
    real = screening.score_resume

    def tracking(job, resume, engine, ctx):
        scored.append(resume.id)
        return real(job, resume, engine, ctx)

    monkeypatch.setattr(screening, "score_resume", tracking)
    events = collect(screen_batch(JD, items, manager=FakeManager(TfidfEngine())), stop_after_results=1)
    assert sum(e["event"] == "result" for e in events) == 1
    assert len(scored) == 1, "no further resumes are scored after the client goes away"
    counters = metrics.snapshot()["counters"]
    assert counters["batches_cancelled"] == 1
    assert "batch_ms" not in metrics.snapshot()["timings"]  # cancelled batches aren't timed as finished


def test_metrics_record_stage_timings(items):
    collect(screen_batch(JD, items, manager=FakeManager(TfidfEngine())))
    snap = metrics.snapshot()
    assert snap["counters"]["files_screened"] == len(items)
    assert {"parse_ms", "context_ms", "score_ms", "batch_ms"} <= set(snap["timings"])
    assert snap["timings"]["parse_ms"]["count"] == len(items)
