"""Unit tests for the semantic layer that need no model download."""

import itertools

import numpy as np
import pytest

from app.errors import EngineUnavailableError
from app.services import semantic
from app.services.semantic import (
    Calibration,
    EngineManager,
    TfidfEngine,
    TransformerEngine,
    best_matches,
    calibrate,
    sliding_windows,
)


class KeywordVectorModel:
    """Deterministic stand-in with sentence-transformers' encode() contract.

    Each text maps to a normalised bag of hashed words, so cosine similarity
    reflects word overlap. That is enough to test windowing, pooling,
    normalisation and the scoring plumbing; semantic quality is covered by
    the real-model tests in test_transformer_model.py.
    """

    def __init__(self):
        self.calls: list[list[str]] = []

    def encode(self, texts, **kwargs):
        assert kwargs["normalize_embeddings"] is True
        self.calls.append(list(texts))
        out = np.zeros((len(texts), 384), dtype=np.float32)
        for i, text in enumerate(texts):
            for word in text.lower().split():
                out[i, sum(map(ord, word)) % 384] += 1.0
            out[i] /= np.linalg.norm(out[i]) or 1.0
        return out


# ── calibration ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("value", "expected"),
    [(-1.0, 0.0), (0.05, 0.0), (0.38, 1.0), (5.0, 1.0), (0.215, 0.5)],
)
def test_calibrate_is_clipped_linear_without_gamma(value, expected):
    assert calibrate(value, 0.05, 0.38) == pytest.approx(expected)


def test_gamma_below_one_lifts_the_middle_and_keeps_endpoints():
    assert calibrate(0.215, 0.05, 0.38, gamma=0.6) > calibrate(0.215, 0.05, 0.38, gamma=1.0)
    assert calibrate(0.05, 0.05, 0.38, gamma=0.6) == 0.0
    assert calibrate(0.38, 0.05, 0.38, gamma=0.6) == 1.0


def test_calibrate_is_monotonic():
    xs = np.linspace(-0.2, 1.0, 200)
    ys = [calibrate(float(x), 0.2, 0.72, gamma=0.6) for x in xs]
    assert all(b >= a for a, b in itertools.pairwise(ys))


def test_engine_calibrations_are_well_formed():
    for cal in (TfidfEngine.calibration, TransformerEngine.calibration):
        assert isinstance(cal, Calibration)
        assert 0 <= cal.doc_low < cal.doc_high <= 1
        assert 0 <= cal.sent_low < cal.sent_high <= cal.evidence_high <= 1
        assert 0 < cal.gamma <= 1


# ── windowing and pooling ───────────────────────────────────────────────────


@pytest.mark.parametrize("n_words", [0, 1, 120, 121, 209, 210, 211, 600])
def test_sliding_windows_cover_every_word(n_words):
    words = [f"w{i}" for i in range(n_words)]
    windows = sliding_windows(words, window=120, stride=90)
    covered = {w for win in windows for w in win.split()}
    assert covered == set(words)
    assert all(len(win.split()) <= 120 for win in windows)
    if n_words > 120:
        assert len(windows) == -(-(n_words - 120) // 90) + 1  # ceil((n-120)/90) + 1


def test_doc_embedding_mean_pools_windows_and_renormalises():
    model = KeywordVectorModel()
    engine = TransformerEngine("fake/minilm", model=model)
    emb = engine._doc_embedding(" ".join(f"word{i}" for i in range(300)))
    assert len(model.calls[-1]) == 3  # 300 words → 3 windows, encoded in one batch
    assert np.linalg.norm(emb) == pytest.approx(1.0, abs=1e-5)
    assert np.all(engine._doc_embedding("") == 0)


def test_transformer_scoring_prefers_overlapping_resume():
    engine = TransformerEngine("fake/minilm", model=KeywordVectorModel())
    reqs = ["Operate Kubernetes clusters on AWS", "Write Terraform modules"]
    ctx = engine.build_context(" ".join(reqs), reqs, [])
    good = engine.score(
        ctx,
        "Operate Kubernetes clusters on AWS. Write Terraform modules.",
        ["Operate Kubernetes clusters on AWS", "Write Terraform modules"],
    )
    bad = engine.score(ctx, "Designed onboarding flows in Figma.", ["Designed onboarding flows in Figma"])
    assert good.raw > bad.raw and good.calibrated > bad.calibrated
    assert [m.resume_line for m in good.matches] == reqs
    assert 0 <= bad.calibrated <= good.calibrated <= 1


def test_best_matches_picks_argmax_per_requirement():
    sim = np.array([[0.1, 0.9, 0.2], [0.7, 0.1, 0.3]])
    coverage, matches = best_matches(sim, ["r1", "r2"], ["s1", "s2", "s3"], low=0.0, high=1.0)
    assert [m.resume_line for m in matches] == ["s2", "s1"]
    assert coverage == pytest.approx(0.8)
    assert best_matches(np.zeros((0, 0)), [], [], 0, 1) == (0.0, [])


# ── engine manager ──────────────────────────────────────────────────────────


def _broken_transformer(*args, **kwargs):
    raise ImportError("No module named 'sentence_transformers'")


def test_auto_mode_falls_back_to_tfidf(monkeypatch):
    monkeypatch.setattr(semantic, "TransformerEngine", _broken_transformer)
    manager = EngineManager(backend="auto")
    engine = manager.get(timeout=10)
    assert isinstance(engine, TfidfEngine)
    assert manager.status == "fallback" and "not installed" in (manager.detail or "")


@pytest.mark.parametrize("backend", ["transformer", "minilm"])
def test_strict_transformer_mode_reports_error_instead_of_falling_back(monkeypatch, backend):
    monkeypatch.setattr(semantic, "TransformerEngine", _broken_transformer)
    manager = EngineManager(backend=backend)
    with pytest.raises(EngineUnavailableError):
        manager.get(timeout=10)
    assert manager.status == "error" and manager.name == "unavailable"


def test_tfidf_mode_never_touches_the_transformer(monkeypatch):
    monkeypatch.setattr(semantic, "TransformerEngine", _broken_transformer)
    manager = EngineManager(backend="tfidf")
    assert isinstance(manager.get(timeout=10), TfidfEngine)
    assert manager.status == "ready"


def test_tfidf_cannot_match_paraphrases_without_shared_words():
    """Documents the known limitation that motivates the transformer engine."""
    engine = TfidfEngine()
    req = "Experience running container orchestration platforms in production."
    line = "Operated Kubernetes clusters serving 300 microservices."
    ctx = engine.build_context(req, [req], [line])
    assert engine.score(ctx, line, [line]).coverage == pytest.approx(0.0, abs=0.02)
