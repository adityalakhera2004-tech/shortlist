"""
Semantic alignment between a job description and a resume.

Two interchangeable engines behind one interface:

* TransformerEngine — sentence-transformers (all-MiniLM-L6-v2 by default).
  MiniLM reads at most 256 word-pieces, so long documents are embedded as
  overlapping 120-word windows (stride 90) and mean-pooled.
* TfidfEngine — scikit-learn TF-IDF (unigrams + bigrams over lemmatised,
  stopword-free text) with cosine similarity. IDF is fitted on the JD, every
  resume in the batch and a small bundled background corpus, so terms common
  to *all* resumes are down-weighted. No model download; fully deterministic.

Both compute:

    raw = 0.5 · document cosine + 0.5 · requirement coverage

where coverage is the mean, over the JD's requirement sentences, of the
best-matching resume sentence. Coverage rewards a resume that addresses each
requirement rather than one that only shares overall vocabulary.

Raw cosines live on very different scales per engine, so each engine maps raw
values to 0..1 through its own `Calibration`. See docs/scoring-and-calibration.md
for how the windows were chosen and how to re-derive them
(`python scripts/benchmark.py --suggest-calibration`).
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import numpy as np

from app.config import settings
from app.errors import EngineUnavailableError
from app.services.text_processing import clean_for_vectorizer, content_tokens

log = logging.getLogger(__name__)

EngineStatus = Literal["loading", "ready", "fallback", "error"]


@dataclass
class SentenceMatch:
    requirement: str
    resume_line: str
    similarity: float  # raw cosine
    strength: float  # 0..1, calibrated for display
    shared_terms: list[str]


@dataclass
class SemanticResult:
    raw: float  # blended raw cosine
    doc_similarity: float
    coverage: float
    calibrated: float  # 0..1
    matches: list[SentenceMatch]


@dataclass(frozen=True)
class Calibration:
    """Maps raw cosine similarity to 0..1.

    value ↦ clip((raw − low) / (high − low), 0, 1) ** gamma

    `low` sits at roughly the score an *unrelated* resume gets, so noise maps
    to 0; `high` sits at roughly the score of a strong match, so clear fits
    saturate near 1. `gamma` < 1 lifts the middle of the range, which TF-IDF
    needs because its cosines are sparse and bunched near zero.
    """

    doc_low: float
    doc_high: float
    sent_low: float
    sent_high: float
    evidence_high: float  # upper bound used for per-requirement evidence bars
    gamma: float = 1.0

    def doc(self, raw: float) -> float:
        return calibrate(raw, self.doc_low, self.doc_high, self.gamma)

    def coverage(self, raw: float) -> float:
        return calibrate(raw, self.sent_low, self.sent_high, self.gamma)


def calibrate(value: float, low: float, high: float, gamma: float = 1.0) -> float:
    """Linear map of [low, high] → [0, 1], clipped, then a power curve."""
    t = float(np.clip((value - low) / (high - low), 0.0, 1.0))
    return t**gamma


_calibrate = calibrate  # name used by earlier versions and tests


def _shared_terms(a: str, b: str, limit: int = 6) -> list[str]:
    a_terms = set(content_tokens(a))
    seen: set[str] = set()
    out: list[str] = []
    for tok in content_tokens(b):
        if tok in a_terms and tok not in seen and len(tok) > 2:
            seen.add(tok)
            out.append(tok)
    return out[:limit]


def best_matches(
    sim: np.ndarray, requirements: list[str], sentences: list[str], low: float, high: float, gamma: float = 1.0
) -> tuple[float, list[SentenceMatch]]:
    """For each requirement (row of `sim`), pick the most similar resume sentence (column)."""
    if sim.size == 0:
        return 0.0, []
    best_idx = sim.argmax(axis=1)
    best_val = sim.max(axis=1)
    matches = [
        SentenceMatch(
            requirement=req,
            resume_line=sentences[best_idx[i]],
            similarity=round(float(best_val[i]), 4),
            strength=round(calibrate(float(best_val[i]), low, high, gamma), 3),
            shared_terms=_shared_terms(req, sentences[best_idx[i]]),
        )
        for i, req in enumerate(requirements)
    ]
    return float(best_val.mean()), matches


def _combine(doc_sim: float, coverage: float, matches: list[SentenceMatch], cal: Calibration) -> SemanticResult:
    raw = 0.5 * doc_sim + 0.5 * coverage
    calibrated = 0.5 * cal.doc(doc_sim) + 0.5 * cal.coverage(coverage)
    return SemanticResult(raw, doc_sim, coverage, calibrated, matches)


class Engine(Protocol):
    name: str
    calibration: Calibration

    def build_context(self, jd_text: str, requirements: list[str], corpus: list[str]) -> Any: ...

    def score(self, ctx: Any, resume_text: str, resume_sentences: list[str]) -> SemanticResult: ...


# ── TF-IDF engine ────────────────────────────────────────────────────────────


@dataclass
class TfidfContext:
    vectorizer: Any
    jd_vec: Any
    req_vecs: Any | None
    requirements: list[str]


class TfidfEngine:
    name = "TF-IDF cosine"
    # Unrelated resume/JD pairs score ~0.01-0.06 raw and strong fits ~0.22-0.35,
    # so the windows below map noise to 0 and strong fits close to 1.
    calibration = Calibration(doc_low=0.05, doc_high=0.38, sent_low=0.05, sent_high=0.34, evidence_high=0.45, gamma=0.6)

    def build_context(self, jd_text: str, requirements: list[str], corpus: list[str]) -> TfidfContext:
        from sklearn.feature_extraction.text import TfidfVectorizer

        from app.data.sample_data import background_corpus

        docs = [clean_for_vectorizer(jd_text)] + [clean_for_vectorizer(t) for t in corpus]
        background = [clean_for_vectorizer(t) for t in background_corpus()]
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            min_df=1,
            token_pattern=r"(?u)[^\s]+",
            lowercase=False,
        )
        vectorizer.fit(docs + background)
        req_vecs = vectorizer.transform([clean_for_vectorizer(r) for r in requirements]) if requirements else None
        return TfidfContext(vectorizer, vectorizer.transform([docs[0]]), req_vecs, requirements)

    def score(self, ctx: TfidfContext, resume_text: str, resume_sentences: list[str]) -> SemanticResult:
        from sklearn.metrics.pairwise import cosine_similarity

        cal = self.calibration
        resume_vec = ctx.vectorizer.transform([clean_for_vectorizer(resume_text)])
        doc_sim = float(cosine_similarity(ctx.jd_vec, resume_vec)[0, 0])

        coverage, matches = 0.0, list[SentenceMatch]()
        if ctx.req_vecs is not None and resume_sentences:
            sent_vecs = ctx.vectorizer.transform([clean_for_vectorizer(s) for s in resume_sentences])
            sim = cosine_similarity(ctx.req_vecs, sent_vecs)
            coverage, matches = best_matches(
                sim, ctx.requirements, resume_sentences, cal.sent_low, cal.evidence_high, cal.gamma
            )
        return _combine(doc_sim, coverage, matches, cal)


# ── Sentence-transformer engine ─────────────────────────────────────────────


def sliding_windows(words: list[str], window: int, stride: int) -> list[str]:
    """Overlapping word windows that together cover every word exactly or more than once."""
    if not words:
        return []
    if len(words) <= window:
        return [" ".join(words)]
    starts = range(0, max(len(words) - window, 0) + stride, stride)
    return [" ".join(words[i : i + window]) for i in starts]


@dataclass
class TransformerContext:
    jd_emb: np.ndarray
    req_emb: np.ndarray
    requirements: list[str]


class TransformerEngine:
    # Provisional windows taken from MiniLM's typical cosine ranges (unrelated
    # text ~0.05-0.20, same domain ~0.35-0.50, strong paraphrase 0.6+). They have
    # NOT been fitted to labelled resume data; re-derive them with
    # `scripts/benchmark.py --engine transformer --suggest-calibration`.
    calibration = Calibration(doc_low=0.20, doc_high=0.72, sent_low=0.25, sent_high=0.75, evidence_high=0.75)
    WINDOW, STRIDE = 120, 90
    DIM = 384

    def __init__(self, model_name: str, model: Any | None = None):
        self.model_name = model_name
        self.name = model_name.split("/")[-1]
        if model is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(model_name, device="cpu")
        self.model = model
        self._lock = threading.Lock()
        self._encode(["warm up"])

    def _encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.DIM), dtype=np.float32)
        with self._lock:  # one encode at a time: torch already parallelises a batch across cores
            return np.asarray(
                self.model.encode(
                    texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
                )
            )

    def _doc_embedding(self, text: str) -> np.ndarray:
        emb = self._encode(sliding_windows(text.split(), self.WINDOW, self.STRIDE))
        if emb.shape[0] == 0:
            return np.zeros(self.DIM, dtype=np.float32)
        mean = emb.mean(axis=0)
        return mean / (np.linalg.norm(mean) + 1e-9)

    def build_context(self, jd_text: str, requirements: list[str], corpus: list[str]) -> TransformerContext:
        return TransformerContext(self._doc_embedding(jd_text), self._encode(requirements), requirements)

    def score(self, ctx: TransformerContext, resume_text: str, resume_sentences: list[str]) -> SemanticResult:
        cal = self.calibration
        doc_sim = float(np.dot(ctx.jd_emb, self._doc_embedding(resume_text)))
        coverage, matches = 0.0, list[SentenceMatch]()
        if ctx.requirements and resume_sentences:
            sim = ctx.req_emb @ self._encode(resume_sentences).T
            coverage, matches = best_matches(
                sim, ctx.requirements, resume_sentences, cal.sent_low, cal.evidence_high, cal.gamma
            )
        return _combine(doc_sim, coverage, matches, cal)


# ── Engine manager (lazy, thread-safe, with fallback) ───────────────────────


class EngineManager:
    """Loads the configured engine once, in the background.

    SEMANTIC_BACKEND=auto falls back to TF-IDF (status "fallback") when the
    transformer can't load; =transformer reports status "error" instead, so a
    deployment that asked for embeddings never silently serves keyword-overlap
    scores.
    """

    def __init__(self, backend: str | None = None, model_name: str | None = None):
        self._backend = backend
        self._model_name = model_name
        self._engine: Engine | None = None
        self._status: EngineStatus = "loading"
        self._detail: str | None = None
        self._ready = threading.Event()
        self._lock = threading.Lock()
        self._started = False

    @property
    def status(self) -> EngineStatus:
        return self._status

    @property
    def detail(self) -> str | None:
        return self._detail

    @property
    def name(self) -> str:
        if self._engine:
            return self._engine.name
        return "unavailable" if self._status == "error" else "loading"

    def _load(self) -> None:
        backend = (self._backend or settings.semantic_backend).lower()
        backend = {"minilm": "transformer"}.get(backend, backend)
        model_name = self._model_name or settings.embedding_model
        if backend not in ("auto", "transformer", "tfidf"):
            log.warning("Unknown SEMANTIC_BACKEND=%r, using auto", backend)
            backend = "auto"
        if backend == "tfidf":
            self._engine, self._status = TfidfEngine(), "ready"
            self._detail = "TF-IDF cosine similarity (SEMANTIC_BACKEND=tfidf)"
            return
        try:
            self._engine = TransformerEngine(model_name)
            self._status, self._detail = "ready", f"Sentence embeddings from {model_name}"
            log.info("Semantic engine ready: %s", model_name)
            return
        except ImportError:
            reason = "sentence-transformers is not installed"
        except Exception as exc:  # model download failure, corrupt cache, OOM...
            reason = f"could not load {model_name} ({type(exc).__name__})"
            log.exception("Failed to load sentence-transformer model")
        if backend == "transformer":
            self._status, self._detail = "error", f"{reason}; SEMANTIC_BACKEND=transformer does not fall back."
            log.error(self._detail)
            return
        self._engine, self._status = TfidfEngine(), "fallback"
        self._detail = f"{reason}; using TF-IDF cosine similarity instead."
        log.warning(self._detail)

    def _load_guarded(self) -> None:
        try:
            self._load()
        except Exception as exc:
            log.exception("Semantic engine failed to initialise")
            self._engine, self._status = TfidfEngine(), "fallback"
            self._detail = f"Engine initialisation failed ({exc}); using TF-IDF."
        finally:
            self._ready.set()

    def warm_up_in_background(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
        threading.Thread(target=self._load_guarded, name="engine-loader", daemon=True).start()

    def get(self, timeout: float | None = None) -> Engine:
        """Block until the engine is ready. Raises TimeoutError or EngineUnavailableError."""
        self.warm_up_in_background()
        if not self._ready.wait(settings.engine_wait_seconds if timeout is None else timeout):
            raise TimeoutError("Semantic model is still loading")
        if self._engine is None:
            raise EngineUnavailableError(self._detail or "Semantic engine unavailable")
        return self._engine


_manager = EngineManager()


def get_engine_manager() -> EngineManager:
    return _manager
