import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

# Force the deterministic engine so the default suite never downloads a model.
# Real-model tests (tests/test_transformer_model.py) build their own engine.
os.environ.setdefault("SEMANTIC_BACKEND", "tfidf")
os.environ.setdefault("LOG_LEVEL", "WARNING")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.data.sample_data import SAMPLE_RESUMES
from app.main import app
from app.observability import batch_limiter, metrics
from app.services.sample_pdf import render_resume_pdf


@contextmanager
def override_settings(**changes):
    """Temporarily change fields on the frozen, module-global Settings object."""
    old = {k: getattr(settings, k) for k in changes}
    try:
        for k, v in changes.items():
            object.__setattr__(settings, k, v)
        yield settings
    finally:
        for k, v in old.items():
            object.__setattr__(settings, k, v)


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _clean_state():
    metrics.reset()
    batch_limiter.active = 0
    yield


@pytest.fixture(scope="session")
def sample_pdfs():
    return {r["id"]: render_resume_pdf(r) for r in SAMPLE_RESUMES}


def parse_ndjson(text: str) -> list[dict]:
    return [json.loads(line) for line in text.splitlines() if line.strip()]


@pytest.fixture
def screen(client):
    """POST /api/screen with {id: bytes} files and return the parsed event list."""

    def _screen(jd: str, files: dict[str, bytes], names: dict[str, str] | None = None) -> list[dict]:
        names = names or {}
        upload = [("files", (names.get(k, f"{k}.pdf"), v, "application/octet-stream")) for k, v in files.items()]
        r = client.post(
            "/api/screen", data={"job_description": jd, "client_ids": json.dumps(list(files))}, files=upload
        )
        assert r.status_code == 200, r.text
        return parse_ndjson(r.text)

    return _screen
