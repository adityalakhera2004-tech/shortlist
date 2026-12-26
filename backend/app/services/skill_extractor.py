"""
Keyword layer: taxonomy-based skill detection, required/preferred inference for
job descriptions, and keyphrase extraction for exact-phrase matching.

Skill matching runs on lowercased *unlemmatized* text so that names like
"pandas", "redis" or "kubernetes" are never mangled by the lemmatizer.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from typing import cast

from app.data.skills import (
    CASE_SENSITIVE_PATTERNS,
    PREFERRED_HEADER,
    PREFERRED_INLINE,
    REQUIRED_HEADER,
    SKILLS,
)
from app.schemas import Importance, JobProfile, Skill, SkillKind
from app.services.text_processing import (
    content_tokens,
    is_bullet,
    is_stopword,
    lemmatize,
    split_sentences,
    strip_bullet,
    tokenize,
)

_PREFERRED_HEADER_RE = re.compile(PREFERRED_HEADER, re.I)
_REQUIRED_HEADER_RE = re.compile(REQUIRED_HEADER, re.I)
_PREFERRED_INLINE_RE = re.compile(PREFERRED_INLINE, re.I)
_PREFERRED_SPLIT_RE = re.compile(r"\b(nice[\s-]to[\s-]have|preferred|bonus|good[\s-]to[\s-]have|pluses)\s*:", re.I)
_ABOUT_HEADER_RE = re.compile(r"^(about (the )?(role|company|us|team)|who we are|benefits|perks|compensation)", re.I)


@dataclass
class SkillDef:
    name: str
    category: str
    kind: SkillKind
    aliases: list[str]
    patterns: list[re.Pattern]
    cs_patterns: list[re.Pattern] = field(default_factory=list)


def _alias_pattern(alias: str) -> str:
    escaped = re.escape(alias)
    plural = "(?:s|es)?" if alias[-1].isalpha() and len(alias) > 3 else ""
    return rf"(?<![a-z0-9+#]){escaped}{plural}(?![a-z0-9+#])"


@lru_cache(maxsize=1)
def skill_defs() -> list[SkillDef]:
    defs = []
    for name, category, kind, aliases in SKILLS:
        patterns = [re.compile(_alias_pattern(a.lower())) for a in aliases]
        cs = [re.compile(p) for p in CASE_SENSITIVE_PATTERNS.get(name, [])]
        if kind not in ("hard", "soft"):
            raise ValueError(f"Skill {name!r} has invalid kind {kind!r}")
        defs.append(SkillDef(name, category, cast(SkillKind, kind), [a.lower() for a in aliases], patterns, cs))
    return defs


@dataclass
class SkillHit:
    name: str
    category: str
    kind: str
    count: int
    spans: list[tuple[int, int]]  # spans in the lowercased text (cs spans map 1:1)


def find_skills(text: str) -> dict[str, SkillHit]:
    """Return every taxonomy skill present in text with mention counts."""
    lower = text.lower()
    hits: dict[str, SkillHit] = {}
    for sd in skill_defs():
        spans: list[tuple[int, int]] = []
        for pat in sd.patterns:
            spans.extend(m.span() for m in pat.finditer(lower))
        for pat in sd.cs_patterns:
            spans.extend(m.span() for m in pat.finditer(text))
        if spans:
            spans = sorted(set(spans))
            hits[sd.name] = SkillHit(sd.name, sd.category, sd.kind, len(spans), spans)
    return hits


def _is_header(line: str) -> bool:
    stripped = line.strip().rstrip(":").strip()
    if not stripped or is_bullet(line):
        return False
    # A line that ends like a sentence is content, however short ("We use Kafka.").
    # Treating it as a heading would lift its skills out of their section's context.
    if stripped[-1] in ".!?;,":
        return False
    words = stripped.split()
    return len(words) <= 7 and (
        line.strip().endswith(":") or stripped.istitle() or stripped.isupper() or len(words) <= 4
    )


def _classify_lines(text: str) -> list[tuple[str, str]]:
    """Tag each JD line with a context: 'required', 'preferred' or 'about'."""
    context = "required"
    tagged = []
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue
        if _is_header(line):
            if _PREFERRED_HEADER_RE.search(line):
                context = "preferred"
            elif _ABOUT_HEADER_RE.search(line):
                context = "about"
            elif _REQUIRED_HEADER_RE.search(line):
                context = "required"
            tagged.append((line, "header"))
            continue
        # "Python and Go. Nice to have: Rust" → split at the marker.
        split = _PREFERRED_SPLIT_RE.search(line)
        if split and context != "about":
            before, after = line[: split.start()].strip(), line[split.end() :].strip()
            if before:
                tagged.append((before, context))
            if after:
                tagged.append((after, "preferred"))
            continue
        line_ctx = context
        if context != "about" and _PREFERRED_INLINE_RE.search(line):
            line_ctx = "preferred"
        tagged.append((line, line_ctx))
    return tagged


# Generic action verbs/adjectives that make poor phrase anchors ("build ship",
# "write reliable"). Only used for keyphrase mining.
_PHRASE_STOP = {
    "build",
    "ship",
    "run",
    "own",
    "develop",
    "write",
    "improve",
    "integrate",
    "set",
    "apply",
    "present",
    "turn",
    "partner",
    "operate",
    "manage",
    "drive",
    "define",
    "take",
    "create",
    "evolve",
    "profile",
    "fix",
    "answer",
    "shape",
    "handle",
    "care",
    "rebuild",
    "used",
    "every",
    "together",
    "clearly",
    "comfortable",
    "expert",
    "modern",
    "reliable",
    "fast",
    "large",
    "complex",
    "key",
    "clear",
    "closely",
    "including",
    "such",
    "other",
    "another",
    "around",
    "behind",
    "help",
    "support",
    "ensure",
    "lead",
    "design",
    "recommend",
    "measure",
    "model",
    "familiar",
    "exposure",
    "advanced",
    "foundation",
    "grasp",
    "approach",
    "habit",
    "today",
}


def extract_keyphrases(text: str, exclude: set[str] | None = None, limit: int = 10) -> list[str]:
    """Two-word phrases of lemmatized content words mined from requirement and
    responsibility lines (not the company blurb). Phrases made only of skill
    words are dropped because skills are scored separately."""
    exclude = exclude or set()
    skill_words: set[str] = set()
    for sd in skill_defs():
        if sd.name in exclude:
            skill_words.update(content_tokens(sd.name))
            for alias in sd.aliases:
                skill_words.update(content_tokens(alias))

    counts: Counter[str] = Counter()
    first_seen: dict[str, int] = {}
    position = 0
    for line, ctx in _classify_lines(text):
        if ctx not in ("required", "preferred"):
            continue
        # Only pair words that are directly adjacent in the source: punctuation
        # and stopwords ("in", "with", "and") break a phrase.
        for segment in re.split(r"[,;:()!?]|\.\s|\s[-–—]\s", strip_bullet(line)):
            prev: str | None = None
            for raw in tokenize(segment):
                if is_stopword(raw) or raw.isdigit() or len(raw) < 3:
                    prev = None
                    continue
                tok = lemmatize(raw)
                if prev is not None:
                    a, b = prev, tok
                    if (
                        a != b
                        and a not in _PHRASE_STOP
                        and b not in _PHRASE_STOP
                        and not (a in skill_words and b in skill_words)
                        and not any(ch.isdigit() for ch in a + b)
                    ):
                        phrase = f"{a} {b}"
                        counts[phrase] += 1
                        first_seen.setdefault(phrase, position)
                        position += 1
                prev = tok
    ranked = sorted(counts, key=lambda p: (-counts[p], first_seen[p]))
    chosen: list[str] = []
    used_words: Counter[str] = Counter()
    for phrase in ranked:
        words = phrase.split()
        # Avoid near-duplicates that share a word with two chosen phrases already
        if any(used_words[w] >= 2 for w in words):
            continue
        chosen.append(phrase)
        used_words.update(words)
        if len(chosen) >= limit:
            break
    return chosen


def extract_requirements(text: str, limit: int = 14) -> list[str]:
    """Sentences from the JD that describe what the candidate should have or do.
    'About the company/benefits' lines are skipped."""
    tagged = _classify_lines(text)
    picked: list[tuple[int, str]] = []
    for line, ctx in tagged:
        if ctx in ("header", "about"):
            continue
        clean = strip_bullet(line)
        if len(clean.split()) < 4:
            continue
        rank = 0 if ctx == "required" else 1
        picked.append((rank, clean))
    # Required lines first but keep original order inside each group
    picked.sort(key=lambda x: x[0])
    result = [p[1] for p in picked[:limit]]
    if not result:
        result = split_sentences(text)[:limit]
    return result


def build_job_profile(text: str) -> JobProfile:
    tagged = _classify_lines(text)
    importance: dict[str, Importance] = {}
    mentions: Counter[str] = Counter()
    defs = {sd.name: sd for sd in skill_defs()}

    for line, ctx in tagged:
        hits = find_skills(line)
        for name, hit in hits.items():
            mentions[name] += hit.count
            if ctx in ("required", "header"):
                # Any appearance in a requirement context makes the skill required.
                importance[name] = "required"
            else:
                # "preferred" blocks and the company/about blurb only ever add
                # a skill as preferred.
                importance.setdefault(name, "preferred")

    skills = [
        Skill(
            name=name,
            category=defs[name].category,
            kind=defs[name].kind,
            importance=importance[name],
            mentions=mentions[name],
        )
        for name in importance
    ]
    order = {"required": 0, "preferred": 1}
    skills.sort(key=lambda s: (s.kind == "soft", order[s.importance], -s.mentions, s.name.lower()))

    keyphrases = extract_keyphrases(text, exclude={s.name for s in skills})
    return JobProfile(
        skills=skills,
        keyphrases=keyphrases,
        requirements=extract_requirements(text),
        word_count=len(text.split()),
    )


def phrase_present(phrase: str, resume_tokens: list[str], window: int = 4) -> bool:
    """True if all words of a lemmatized phrase occur in order within `window`
    tokens of each other in the resume."""
    words = phrase.split()
    positions: dict[str, list[int]] = {}
    for i, tok in enumerate(resume_tokens):
        if tok in words:
            positions.setdefault(tok, []).append(i)
    if any(w not in positions for w in words):
        return False
    for start in positions[words[0]]:
        cursor = start
        ok = True
        for w in words[1:]:
            nxt = [p for p in positions[w] if cursor < p <= cursor + window]
            if not nxt:
                ok = False
                break
            cursor = nxt[0]
        if ok:
            return True
    return False
