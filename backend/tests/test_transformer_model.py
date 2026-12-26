"""
Tests against the real all-MiniLM-L6-v2 model.

These download ~90 MB (plus PyTorch) and are skipped when the model cannot be
loaded. CI runs them in a dedicated job with SHORTLIST_REQUIRE_MODEL=1, which
turns a load failure into a test failure instead of a silent skip:

    pip install -r requirements.txt -r requirements-dev.txt
    SHORTLIST_REQUIRE_MODEL=1 pytest -m model
"""

import os
import statistics

import numpy as np
import pytest

from app.config import settings
from app.data.sample_data import EVAL_RELEVANCE, JOB_TEMPLATES, PARAPHRASE_PROBES, SAMPLE_RESUMES
from app.services.documents import extract_document
from app.services.sample_pdf import render_resume_pdf
from app.services.scorer import prepare_resume, score_resume
from app.services.semantic import TransformerEngine
from app.services.skill_extractor import build_job_profile

pytestmark = pytest.mark.model


@pytest.fixture(scope="module")
def engine():
    try:
        return TransformerEngine(settings.embedding_model)
    except Exception as exc:
        if os.getenv("SHORTLIST_REQUIRE_MODEL") == "1":
            pytest.fail(f"Model required but could not be loaded: {exc!r}")
        pytest.skip(f"{settings.embedding_model} unavailable: {type(exc).__name__}")


@pytest.fixture(scope="module")
def prepared():
    out = []
    for r in SAMPLE_RESUMES:
        doc = extract_document(f"{r['id']}.pdf", render_resume_pdf(r))
        out.append(prepare_resume(r["id"], f"{r['id']}.pdf", doc))
    return out


def test_embeddings_are_384d_and_unit_norm(engine):
    emb = engine._encode(["Python developer", "Kubernetes operator"])
    assert emb.shape == (2, 384)
    np.testing.assert_allclose(np.linalg.norm(emb, axis=1), 1.0, atol=1e-4)


def test_long_documents_are_windowed_and_pooled(engine):
    text = " ".join(["Operated Kubernetes clusters and Terraform modules on AWS."] * 80)  # ~640 words
    emb = engine._doc_embedding(text)
    assert emb.shape == (384,)
    assert abs(float(np.linalg.norm(emb)) - 1.0) < 1e-4


def test_paraphrases_beat_unrelated_lines(engine):
    """The capability TF-IDF lacks: matching meaning with no shared words."""
    para, unrel = [], []
    for requirement, paraphrase, unrelated in PARAPHRASE_PROBES:
        sims = engine._encode([requirement]) @ engine._encode([paraphrase, unrelated]).T
        para.append(float(sims[0, 0]))
        unrel.append(float(sims[0, 1]))
    wins = sum(p > u for p, u in zip(para, unrel, strict=True))
    assert wins >= len(PARAPHRASE_PROBES) - 1, list(zip(para, unrel, strict=True))
    assert statistics.mean(para) - statistics.mean(unrel) > 0.1


@pytest.mark.parametrize("template", JOB_TEMPLATES, ids=lambda t: t["id"])
def test_intended_candidate_ranks_first(engine, prepared, template):
    job = build_job_profile(template["description"])
    ctx = engine.build_context(template["description"], job.requirements, [p.doc.text for p in prepared])
    ranked = sorted(prepared, key=lambda p: -score_resume(job, p, engine, ctx).scores.overall)
    target = next(cid for cid, rel in EVAL_RELEVANCE[template["id"]].items() if rel == 2)
    assert ranked[0].id == target


def test_calibration_separates_fits_from_unrelated(engine, prepared):
    """Provisional MiniLM windows must still map fits well above unrelated resumes and not saturate."""
    fit, unrelated = [], []
    for t in JOB_TEMPLATES:
        job = build_job_profile(t["description"])
        ctx = engine.build_context(t["description"], job.requirements, [p.doc.text for p in prepared])
        for p in prepared:
            semantic = score_resume(job, p, engine, ctx).scores.semantic
            rel = EVAL_RELEVANCE[t["id"]].get(p.id, 0)
            (fit if rel == 2 else unrelated if rel == 0 else []).append(semantic)
    assert statistics.mean(fit) - statistics.mean(unrelated) > 25
    assert max(unrelated) < 100 and min(fit) > 0
