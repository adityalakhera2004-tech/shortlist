"""
Combined scoring.

keyword score (0-100)
    = 75% weighted skill coverage + 25% keyphrase overlap
    skill weights: required 1.0, preferred 0.5; soft skills × 0.6 (they're
    claimed more easily than demonstrated)

semantic score (0-100)
    = calibrated engine output (see semantic.py)

overall
    = w · semantic + (1 − w) · keyword,  w = SEMANTIC_WEIGHT (default 0.6)

The UI receives both components so the weighting can be changed interactively
without another round-trip.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.config import settings
from app.data.skills import IMPLIES
from app.schemas import Candidate, Evidence, JobProfile, ScoreBreakdown, Skill, SkillMatch
from app.services.parsed_document import ParsedDocument
from app.services.resume_profile import ResumeProfile, build_profile
from app.services.semantic import Engine, SemanticResult
from app.services.skill_extractor import SkillHit, find_skills, phrase_present
from app.services.text_processing import content_tokens, split_sentences

IMPORTANCE_WEIGHT = {"required": 1.0, "preferred": 0.5}
SOFT_MULTIPLIER = 0.6
SKILL_SHARE, PHRASE_SHARE = 0.75, 0.25


@dataclass
class PreparedResume:
    """Everything computed before the batch-level semantic context is built."""

    id: str
    file_name: str
    doc: ParsedDocument
    profile: ResumeProfile
    sentences: list[str]
    skills: dict[str, SkillHit]
    tokens: list[str]


def prepare_resume(client_id: str, file_name: str, doc: ParsedDocument) -> PreparedResume:
    text = doc.text
    return PreparedResume(
        id=client_id,
        file_name=file_name,
        doc=doc,
        profile=build_profile(text, file_name),
        sentences=split_sentences(text),
        skills=find_skills(text),
        tokens=content_tokens(text),
    )


def _evidence_sentence(text: str, hit: SkillHit) -> str | None:
    if not hit.spans:
        return None
    start, end = hit.spans[0]
    left = max(text.rfind("\n", 0, start), text.rfind(". ", 0, start) + 1, 0)
    right_candidates = [i for i in (text.find("\n", end), text.find(". ", end)) if i != -1]
    right = min(right_candidates) if right_candidates else len(text)
    snippet = re.sub(r"^[•\-\*▪◦●]\s*", "", text[left:right].strip())
    if len(snippet) > 180:
        rel = start - left
        lo = max(0, rel - 80)
        snippet = ("…" if lo else "") + snippet[lo : lo + 170].strip() + "…"
    return snippet or None


def _keyword_layer(job: JobProfile, resume: PreparedResume):
    matched: list[SkillMatch] = []
    missing: list[Skill] = []
    got = total = 0.0
    counts = {"required": [0, 0], "preferred": [0, 0]}
    implied: dict[str, str] = {}
    for tool, broader in IMPLIES.items():
        if tool in resume.skills:
            for name in broader:
                implied.setdefault(name, tool)
    for skill in job.skills:
        weight = IMPORTANCE_WEIGHT[skill.importance] * (SOFT_MULTIPLIER if skill.kind == "soft" else 1.0)
        total += weight
        counts[skill.importance][1] += 1
        hit = resume.skills.get(skill.name)
        if hit:
            got += weight
            counts[skill.importance][0] += 1
            matched.append(
                SkillMatch(
                    **skill.model_dump(exclude={"mentions"}),
                    mentions=hit.count,
                    evidence=_evidence_sentence(resume.doc.text, hit),
                )
            )
        elif skill.name in implied:
            tool = implied[skill.name]
            got += weight
            counts[skill.importance][0] += 1
            matched.append(
                SkillMatch(
                    **skill.model_dump(exclude={"mentions"}),
                    mentions=0,
                    evidence=_evidence_sentence(resume.doc.text, resume.skills[tool]),
                    implied_by=tool,
                )
            )
        else:
            missing.append(skill)

    coverage = got / total if total else None
    phrases_hit = [p for p in job.keyphrases if phrase_present(p, resume.tokens)]
    phrases_missed = [p for p in job.keyphrases if p not in phrases_hit]
    phrase_overlap = len(phrases_hit) / len(job.keyphrases) if job.keyphrases else None

    if coverage is not None and phrase_overlap is not None:
        keyword = SKILL_SHARE * coverage + PHRASE_SHARE * phrase_overlap
    elif coverage is not None:
        keyword = coverage
    elif phrase_overlap is not None:
        keyword = phrase_overlap
    else:
        keyword = 0.0

    job_names = {s.name for s in job.skills}
    extras = sorted(
        (h for h in resume.skills.values() if h.name not in job_names and h.kind == "hard"),
        key=lambda h: -h.count,
    )
    return {
        "matched": matched,
        "missing": missing,
        "coverage": coverage or 0.0,
        "phrase_overlap": phrase_overlap or 0.0,
        "phrases_hit": phrases_hit,
        "phrases_missed": phrases_missed,
        "keyword": keyword,
        "counts": counts,
        "extras": [h.name for h in extras[:12]],
    }


def _rationale(
    kw: dict, sem: SemanticResult, profile: ResumeProfile, semantic_pct: float, keyword_pct: float
) -> list[str]:
    lines = []
    req_m, req_t = kw["counts"]["required"]
    pref_m, pref_t = kw["counts"]["preferred"]
    missing_required = [s.name for s in kw["missing"] if s.importance == "required" and s.kind == "hard"]

    if req_t:
        line = f"Covers {req_m} of {req_t} required skills"
        missing_soft = [s.name for s in kw["missing"] if s.importance == "required" and s.kind == "soft"]
        if missing_required:
            shown = ", ".join(missing_required[:3])
            more = f" and {len(missing_required) - 3} more" if len(missing_required) > 3 else ""
            line += f"; no evidence of {shown}{more}."
        elif missing_soft:
            line += f"; every technical requirement is covered, but {', '.join(missing_soft[:2])} isn't evident."
        else:
            line += "."
        lines.append(line)
    if pref_t:
        lines.append(f"Has {pref_m} of {pref_t} nice-to-have skills.")

    strong = sorted((m for m in sem.matches if m.strength >= 0.5), key=lambda m: -m.similarity)
    if strong:
        best = strong[0]
        lines.append(f"Closest match to “{_shorten(best.requirement, 70)}”: “{_shorten(best.resume_line, 90)}”.")
    weak = [m for m in sem.matches if m.strength < 0.2]
    if sem.matches and len(weak) >= max(2, len(sem.matches) // 2):
        lines.append(f"{len(weak)} of {len(sem.matches)} requirements have no clearly related line in the resume.")

    if semantic_pct - keyword_pct >= 20:
        lines.append("Experience reads close to the role but uses different terminology; worth a manual look.")
    elif keyword_pct - semantic_pct >= 25:
        lines.append("Lists the right tools, but the experience narrative is a weaker fit for the role.")

    if profile.years_experience is not None:
        basis = "from employment dates" if profile.years_basis and "dates" in profile.years_basis else "as stated"
        lines.append(f"About {profile.years_experience:g} years of experience ({basis}).")
    return lines


def _shorten(text: str, n: int) -> str:
    """Trim to n characters at a word boundary, without trailing punctuation."""
    text = text.rstrip(". ")
    if len(text) <= n:
        return text
    cut = text[: n - 1].rsplit(" ", 1)[0].rstrip(",;:—-– ")
    return cut + "…"


def score_resume(job: JobProfile, resume: PreparedResume, engine: Engine, ctx) -> Candidate:
    kw = _keyword_layer(job, resume)
    sem = engine.score(ctx, resume.doc.text, resume.sentences)

    semantic_pct = round(sem.calibrated * 100, 1)
    keyword_pct = round(kw["keyword"] * 100, 1)
    w = settings.semantic_weight
    overall = round(w * semantic_pct + (1 - w) * keyword_pct, 1)

    profile = resume.profile
    warnings = []
    if not profile.contact.email:
        warnings.append("No email address found.")
    if "experience" not in profile.sections:
        warnings.append("No experience section heading detected; roles were inferred from the whole document.")
    if resume.doc.extractor != "pdfplumber":
        warnings.append(f"Text was recovered with the {resume.doc.extractor} fallback; layout may be imperfect.")
    if resume.doc.page_count is not None and resume.doc.page_count > settings.max_pages:
        warnings.append(f"Only the first {settings.max_pages} of {resume.doc.page_count} pages were analysed.")

    # Evidence: show requirement lines in JD order, strongest first within ties
    evidence = [
        Evidence(
            requirement=m.requirement,
            resume_line=m.resume_line,
            similarity=m.similarity,
            strength=m.strength,
            shared_terms=m.shared_terms,
        )
        for m in sem.matches
    ]

    req_m, req_t = kw["counts"]["required"]
    pref_m, pref_t = kw["counts"]["preferred"]
    return Candidate(
        id=resume.id,
        file_name=resume.file_name,
        contact=profile.contact,
        headline=profile.headline,
        summary=profile.summary,
        roles=profile.roles,
        experience_highlights=profile.highlights,
        education=profile.education,
        years_experience=profile.years_experience,
        years_basis=profile.years_basis,
        sections_found=sorted(profile.sections.keys()),
        page_count=resume.doc.page_count,
        source_format=resume.doc.source_format,
        word_count=resume.doc.word_count,
        scores=ScoreBreakdown(
            overall=overall,
            semantic=semantic_pct,
            keyword=keyword_pct,
            semantic_raw=round(sem.raw, 4),
            skill_coverage=round(kw["coverage"] * 100, 1),
            keyphrase_overlap=round(kw["phrase_overlap"] * 100, 1),
            required_matched=req_m,
            required_total=req_t,
            preferred_matched=pref_m,
            preferred_total=pref_t,
            keyphrases_matched=len(kw["phrases_hit"]),
            keyphrases_total=len(job.keyphrases),
            semantic_weight=w,
        ),
        matched_skills=kw["matched"],
        missing_skills=kw["missing"],
        extra_skills=kw["extras"],
        matched_keyphrases=kw["phrases_hit"],
        missing_keyphrases=kw["phrases_missed"],
        evidence=evidence,
        rationale=_rationale(kw, sem, profile, semantic_pct, keyword_pct),
        warnings=warnings,
        engine=engine.name,
        text_preview=resume.doc.text[:6000],
    )
