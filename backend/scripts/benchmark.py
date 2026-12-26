"""
Benchmark the ranking pipeline on the bundled sample set.

    python scripts/benchmark.py                                 # TF-IDF engine
    python scripts/benchmark.py --engine transformer            # all-MiniLM-L6-v2
    python scripts/benchmark.py --engine transformer --suggest-calibration --json out.json

Reports, per engine:
  * ranking quality against hand-written graded labels (top-1, MRR, NDCG@3,
    margin between the intended candidate and the runner-up);
  * an ablation over the semantic weight (keyword-only, semantic-only, hybrid);
  * a paraphrase probe: cosine for requirement/resume pairs with no shared
    words vs. unrelated pairs — the case TF-IDF cannot handle;
  * latency per resume for each pipeline stage (40-resume batch);
  * optionally, calibration windows derived from the raw score distributions.

The sample set is 8 candidates × 4 roles and was written alongside the
calibration constants, so treat the numbers as a regression benchmark and a
sanity check, not as an estimate of real-world accuracy.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
logging.disable(logging.WARNING)

from app.config import settings  # noqa: E402
from app.data.sample_data import EVAL_RELEVANCE, JOB_TEMPLATES, PARAPHRASE_PROBES, SAMPLE_RESUMES  # noqa: E402
from app.services.documents import extract_document  # noqa: E402
from app.services.sample_pdf import render_resume_pdf  # noqa: E402
from app.services.scorer import prepare_resume, score_resume  # noqa: E402
from app.services.semantic import Engine, TfidfEngine, TransformerEngine  # noqa: E402
from app.services.skill_extractor import build_job_profile  # noqa: E402
from app.services.text_processing import init_nlp  # noqa: E402

WEIGHTS = (0.0, 0.4, 0.6, 0.8, 1.0)


def load_engine(name: str) -> Engine:
    if name == "tfidf":
        return TfidfEngine()
    try:
        return TransformerEngine(settings.embedding_model)
    except Exception as exc:  # ImportError, download failure
        sys.exit(f"Could not load {settings.embedding_model}: {type(exc).__name__}: {exc}")


def ndcg_at_k(ranked_ids: list[str], rel: dict[str, int], k: int = 3) -> float:
    dcg = sum((2 ** rel.get(cid, 0) - 1) / math.log2(i + 2) for i, cid in enumerate(ranked_ids[:k]))
    ideal = sorted(rel.values(), reverse=True)[:k]
    idcg = sum((2**r - 1) / math.log2(i + 2) for i, r in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def evaluate(engine: Engine) -> dict:
    pdfs = {r["id"]: render_resume_pdf(r) for r in SAMPLE_RESUMES}  # rendering is not part of the measurement
    prepared = []
    t0 = time.perf_counter()
    for rid, data in pdfs.items():
        prepared.append(prepare_resume(rid, f"{rid}.pdf", extract_document(f"{rid}.pdf", data)))
    parse_ms = (time.perf_counter() - t0) * 1000 / len(prepared)

    roles, raw_pairs, context_ms, score_ms = {}, [], [], []
    for t in JOB_TEMPLATES:
        job = build_job_profile(t["description"])
        t1 = time.perf_counter()
        ctx = engine.build_context(t["description"], job.requirements, [p.doc.text for p in prepared])
        context_ms.append((time.perf_counter() - t1) * 1000)
        rows = []
        for p in prepared:
            t2 = time.perf_counter()
            cand = score_resume(job, p, engine, ctx)
            score_ms.append((time.perf_counter() - t2) * 1000)
            s = cand.scores
            rows.append((p.id, s.semantic, s.keyword))
            raw = engine.score(ctx, p.doc.text, p.sentences)
            raw_pairs.append(
                {
                    "role": t["id"],
                    "candidate": p.id,
                    "relevance": EVAL_RELEVANCE[t["id"]].get(p.id, 0),
                    "doc_raw": raw.doc_similarity,
                    "coverage_raw": raw.coverage,
                }
            )
        roles[t["id"]] = rows

    ablation = {}
    for w in WEIGHTS:
        top1, rr, nd, margins = [], [], [], []
        for role, rows in roles.items():
            rel = EVAL_RELEVANCE[role]
            scored = sorted(((cid, w * sem + (1 - w) * kw) for cid, sem, kw in rows), key=lambda x: -x[1])
            ids = [cid for cid, _ in scored]
            target = next(cid for cid, r in rel.items() if r == 2)
            top1.append(ids[0] == target)
            rr.append(1 / (ids.index(target) + 1))
            nd.append(ndcg_at_k(ids, rel))
            target_score = dict(scored)[target]
            margins.append(target_score - max(s for cid, s in scored if cid != target))
        ablation[w] = {
            "top1": sum(top1) / len(top1),
            "mrr": statistics.mean(rr),
            "ndcg@3": statistics.mean(nd),
            "mean_margin": statistics.mean(margins),
            "min_margin": min(margins),
        }

    # Pairwise AUC on raw document similarity: P(relevant pair scores above an unrelated one)
    pos = [p["doc_raw"] for p in raw_pairs if p["relevance"] > 0]
    neg = [p["doc_raw"] for p in raw_pairs if p["relevance"] == 0]
    auc = sum((a > b) + 0.5 * (a == b) for a in pos for b in neg) / (len(pos) * len(neg))

    return {
        "ablation": ablation,
        "raw_doc_auc": auc,
        "raw_pairs": raw_pairs,
        "latency_ms_per_resume": {
            "parse": parse_ms,
            "context_per_batch_of_8": statistics.mean(context_ms),
            "score": statistics.mean(score_ms),
        },
    }


def paraphrase_probe(engine: Engine) -> dict:
    para, unrel = [], []
    for requirement, paraphrase, unrelated in PARAPHRASE_PROBES:
        ctx = engine.build_context(requirement, [requirement], [paraphrase, unrelated])
        para.append(engine.score(ctx, paraphrase, [paraphrase]).coverage)
        unrel.append(engine.score(ctx, unrelated, [unrelated]).coverage)
    wins = sum(p > u for p, u in zip(para, unrel, strict=True))
    return {"paraphrase_mean": statistics.mean(para), "unrelated_mean": statistics.mean(unrel), "wins": wins}


def batch_latency(engine: Engine, copies: int = 5) -> dict[str, float]:
    """Warm, end-to-end timing for a 40-resume batch (8 samples × 5), excluding HTTP."""
    pdfs = [render_resume_pdf(r) for r in SAMPLE_RESUMES] * copies
    t = JOB_TEMPLATES[0]
    start = time.perf_counter()
    job = build_job_profile(t["description"])
    prepared = [prepare_resume(str(i), f"{i}.pdf", extract_document(f"{i}.pdf", b)) for i, b in enumerate(pdfs)]
    parsed = time.perf_counter()
    ctx = engine.build_context(t["description"], job.requirements, [p.doc.text for p in prepared])
    for p in prepared:
        score_resume(job, p, engine, ctx)
    end = time.perf_counter()
    total = (end - start) * 1000
    return {"total_ms": total, "parse_ms": (parsed - start) * 1000, "per_resume_ms": total / len(pdfs)}


def suggest_calibration(pairs: list[dict]) -> dict:
    """low ≈ 75th percentile of unrelated pairs (noise → 0); high ≈ median of intended fits (→ ~1)."""

    def pct(values: list[float], q: float) -> float:
        ordered = sorted(values)
        return ordered[min(len(ordered) - 1, int(q * len(ordered)))]

    out = {}
    for key in ("doc_raw", "coverage_raw"):
        neg = [p[key] for p in pairs if p["relevance"] == 0]
        pos = [p[key] for p in pairs if p["relevance"] == 2]
        out[key] = {"suggested_low": round(pct(neg, 0.75), 3), "suggested_high": round(statistics.median(pos), 3)}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", choices=("tfidf", "transformer"), default="tfidf")
    parser.add_argument("--suggest-calibration", action="store_true")
    parser.add_argument("--json", type=Path, help="Write the full results as JSON")
    args = parser.parse_args()

    init_nlp()
    engine = load_engine(args.engine)
    result = evaluate(engine)
    result["paraphrase"] = paraphrase_probe(engine)
    batch_latency(engine, copies=1)  # warm caches before timing
    result["batch_40"] = batch_latency(engine)
    result["engine"] = engine.name
    cal = engine.calibration
    result["current_calibration"] = {"doc": [cal.doc_low, cal.doc_high], "coverage": [cal.sent_low, cal.sent_high]}

    print(f"## Engine: {engine.name}\n")
    print("| Semantic weight | Top-1 | MRR | NDCG@3 | Mean margin | Min margin |")
    print("|---|---|---|---|---|---|")
    for w, m in result["ablation"].items():
        label = {0.0: "0.0 (keyword only)", 1.0: "1.0 (semantic only)"}.get(w, f"{w:.1f}")
        if w == settings.semantic_weight:
            label += " ← default"
        print(
            f"| {label} | {m['top1']:.0%} | {m['mrr']:.2f} | {m['ndcg@3']:.3f} "
            f"| {m['mean_margin']:.1f} | {m['min_margin']:.1f} |"
        )
    p = result["paraphrase"]
    print(f"\nRaw document-similarity AUC (relevant vs unrelated pairs): {result['raw_doc_auc']:.3f}")
    print(
        f"Paraphrase probe: paraphrase {p['paraphrase_mean']:.3f} vs unrelated {p['unrelated_mean']:.3f} "
        f"(paraphrase scored higher in {p['wins']}/{len(PARAPHRASE_PROBES)} pairs)"
    )
    lat, batch = result["latency_ms_per_resume"], result["batch_40"]
    print(
        f"Latency (cold, first pass): parse {lat['parse']:.1f} ms/resume, score {lat['score']:.1f} ms/resume, "
        f"context {lat['context_per_batch_of_8']:.1f} ms/batch"
    )
    print(
        f"40-resume batch (warm): {batch['total_ms']:.0f} ms total, {batch['per_resume_ms']:.1f} ms/resume, "
        f"parsing {batch['parse_ms'] / batch['total_ms']:.0%} of the time"
    )
    if args.suggest_calibration:
        result["suggested_calibration"] = suggest_calibration(result["raw_pairs"])
        print("\nCalibration (current → suggested from this sample set):")
        for key, cur in (
            ("doc_raw", result["current_calibration"]["doc"]),
            ("coverage_raw", result["current_calibration"]["coverage"]),
        ):
            sug = result["suggested_calibration"][key]
            print(
                f"  {key:<13} [{cur[0]:.2f}, {cur[1]:.2f}] → [{sug['suggested_low']:.2f}, {sug['suggested_high']:.2f}]"
            )
        print("  (8 candidates × 4 roles: use these as a starting point, then validate on held-out resumes.)")
    if args.json:
        args.json.write_text(json.dumps(result, indent=1, default=str))
        print(f"\nWrote {args.json}")


if __name__ == "__main__":
    main()
