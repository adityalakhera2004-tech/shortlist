"""
Structural parsing of resume text: contact details, sections, roles, a years-of-
experience estimate, education lines and experience highlights. Everything here
is heuristic and defensive—any field may come back empty.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from app.schemas import ContactInfo, RoleEntry
from app.services.text_processing import is_bullet, merge_wrapped_lines, strip_bullet

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?<![\w])(\+?\d[\d\s().-]{7,}\d)(?![\w])")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/[\w\-%]+/?", re.I)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[\w\-]+/?", re.I)
URL_RE = re.compile(
    r"(?:https?://|www\.)[\w\-.]+\.[a-z]{2,}(?:/[\w\-./%]*)?|\b[\w\-]+\.(?:dev|io|me|com|net|org|design)\b(?:/[\w\-./]*)?",
    re.I,
)
LOCATION_RE = re.compile(r"^[A-Z][A-Za-z.\-' ]{1,30},\s*[A-Z][A-Za-z.\- ]{1,30}$")

SECTION_ALIASES = {
    "summary": ["summary", "professional summary", "profile", "about", "about me", "objective", "career summary"],
    "experience": [
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "work history",
        "career history",
        "relevant experience",
    ],
    "education": ["education", "academic background", "education and training", "academics"],
    "skills": [
        "skills",
        "technical skills",
        "core competencies",
        "competencies",
        "tech stack",
        "tools",
        "technologies",
    ],
    "projects": ["projects", "selected projects", "personal projects", "side projects", "open source"],
    "certifications": ["certifications", "certificates", "licenses", "licenses and certifications"],
    "awards": ["awards", "honors", "achievements", "awards and honors"],
    "publications": ["publications", "talks", "speaking", "publications and talks"],
}
_SECTION_LOOKUP = {alias: key for key, aliases in SECTION_ALIASES.items() for alias in aliases}

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE_RANGE_RE = re.compile(
    rf"(?P<m1>{_MONTH}\s+)?(?P<y1>(?:19|20)\d{{2}})\s*(?:[-–—]|to)\s*"
    rf"(?:(?P<m2>{_MONTH}\s+)?(?P<y2>(?:19|20)\d{{2}})|(?P<now>present|current|now|today))",
    re.I,
)
STATED_YEARS_RE = re.compile(
    r"(\d{1,2})\+?\s*(?:years|yrs)(?:\s+of)?\s+(?:professional\s+|industry\s+|hands-on\s+)?experience", re.I
)
DEGREE_RE = re.compile(
    r"\b(b\.?s\.?c?|b\.?a\.?|b\.?tech|b\.?e\.?|bachelor'?s?|m\.?s\.?c?|m\.?a\.?|m\.?tech|master'?s?|mba|ph\.?d|doctorate|"
    r"associate'?s? degree|diploma)\b",
    re.I,
)


@dataclass
class ResumeProfile:
    contact: ContactInfo
    headline: str | None
    summary: str | None
    sections: dict[str, list[str]] = field(default_factory=dict)
    roles: list[RoleEntry] = field(default_factory=list)
    highlights: list[str] = field(default_factory=list)
    education: list[str] = field(default_factory=list)
    years_experience: float | None = None
    years_basis: str | None = None


def _section_key(line: str) -> str | None:
    cleaned = re.sub(r"[^a-z &]", "", line.lower()).strip()
    cleaned = cleaned.replace("&", "and")
    if len(cleaned.split()) > 4:
        return None
    return _SECTION_LOOKUP.get(cleaned)


def split_sections(text: str) -> tuple[list[str], dict[str, list[str]]]:
    """Return (header_lines, sections). Header lines are those before the first
    recognized section heading—typically name and contact details."""
    header: list[str] = []
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue
        key = _section_key(line)
        if key:
            current = key
            sections.setdefault(key, [])
            continue
        if current is None:
            header.append(line)
        else:
            sections[current].append(line)
    return header, sections


def _looks_like_name(line: str) -> bool:
    if any(ch.isdigit() for ch in line) or "@" in line or "/" in line or "|" in line:
        return False
    words = line.replace(",", " ").split()
    if not 2 <= len(words) <= 4:
        return False
    if _section_key(line):
        return False
    return all(w[:1].isupper() and re.fullmatch(r"[A-Za-z.'\-]+", w) for w in words)


def name_from_filename(file_name: str) -> str | None:
    stem = Path(file_name).stem
    stem = re.sub(r"(?i)\b(resume|cv|curriculum|vitae|final|updated|v\d+|\d{4})\b", " ", stem)
    parts = [p for p in re.split(r"[\s_\-.]+", stem) if p.isalpha()]
    if 1 < len(parts) <= 4:
        return " ".join(p.capitalize() for p in parts)
    return None


def extract_contact(text: str, header_lines: list[str], file_name: str) -> tuple[ContactInfo, str | None]:
    top = header_lines[:8] if header_lines else text.split("\n")[:8]
    top_text = "\n".join(top)
    scan_text = text[:2500]

    email = (EMAIL_RE.search(scan_text) or [None])[0]
    linkedin = (LINKEDIN_RE.search(scan_text) or [None])[0]
    github = (GITHUB_RE.search(scan_text) or [None])[0]

    phone = None
    for match in PHONE_RE.finditer(top_text + "\n" + scan_text):
        digits = re.sub(r"\D", "", match.group(1))
        if 9 <= len(digits) <= 15 and not re.fullmatch(r"(19|20)\d{2}(19|20)\d{2}", digits):
            phone = match.group(1).strip()
            break

    website = None
    for match in URL_RE.finditer(top_text):
        url = match.group(0)
        if "linkedin" in url.lower() or "github" in url.lower() or (email and url in email):
            continue
        website = url
        break

    name = next((line.strip() for line in top[:4] if _looks_like_name(line.strip())), None)
    if name and name.isupper():
        name = name.title()
    if not name:
        name = name_from_filename(file_name)

    location = None
    headline = None
    for line in top:
        pieces = [p.strip() for p in re.split(r"\s*[|•·]\s*|\s{3,}", line) if p.strip()]
        for piece in pieces:
            if location is None and LOCATION_RE.match(piece) and not EMAIL_RE.search(piece):
                location = piece
        if (
            headline is None
            and line.strip() != name
            and not EMAIL_RE.search(line)
            and not PHONE_RE.search(line)
            and not URL_RE.search(line)
            and len(line.split()) <= 12
            and not LOCATION_RE.match(line.strip())
        ):
            headline = line.strip()

    def tidy_url(url: str | None) -> str | None:
        if not url:
            return None
        url = url.rstrip("/.")
        return url if url.startswith("http") else f"https://{url}"

    contact = ContactInfo(
        name=name,
        email=email,
        phone=phone,
        location=location,
        linkedin=tidy_url(linkedin),
        github=tidy_url(github),
        website=tidy_url(website),
    )
    return contact, headline


def _month_index(month_text: str | None, year: int, default_month: int) -> int:
    month = default_month
    if month_text:
        month = MONTHS.get(
            month_text.strip().lower()[:4].rstrip("."), MONTHS.get(month_text.strip().lower()[:3], default_month)
        )
    return year * 12 + (month - 1)


def estimate_years(lines: list[str], full_text: str) -> tuple[float | None, str | None]:
    """Merge date ranges found in experience lines into total months worked."""
    today = date.today()
    now_idx = today.year * 12 + today.month - 1
    intervals = []
    for line in lines:
        for m in DATE_RANGE_RE.finditer(line):
            y1 = int(m.group("y1"))
            start = _month_index(m.group("m1"), y1, 1)
            end = now_idx if m.group("now") else _month_index(m.group("m2"), int(m.group("y2")), 12)
            if start <= end <= now_idx + 1 and end - start < 50 * 12:
                intervals.append((start, end))
    computed = None
    if intervals:
        intervals.sort()
        merged = [list(intervals[0])]
        for s, e in intervals[1:]:
            if s <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        months = sum(e - s + 1 for s, e in merged)
        computed = round(months / 12, 1)

    stated = [int(m.group(1)) for m in STATED_YEARS_RE.finditer(full_text[:3000])]
    stated_max = max(stated) if stated else None

    if computed is not None and computed > 0:
        return computed, "Calculated from employment dates"
    if stated_max is not None:
        return float(stated_max), "Stated in resume"
    return None, None


def extract_roles(lines: list[str]) -> list[RoleEntry]:
    roles = []
    for i, line in enumerate(lines):
        if is_bullet(line):
            continue
        m = DATE_RANGE_RE.search(line)
        if not m:
            continue
        title = (line[: m.start()] + line[m.end() :]).strip(" ,|–—-·()")
        title = re.sub(r"\s{2,}", " ", title)
        if len(title.split()) < 2 and i > 0 and not is_bullet(lines[i - 1]):
            title = f"{lines[i - 1].strip()} {title}".strip()
        if title:
            roles.append(RoleEntry(title=title[:120], period=m.group(0)))
    return roles[:8]


def extract_highlights(lines: list[str], limit: int = 6) -> list[str]:
    bullets = [strip_bullet(line) for line in lines if is_bullet(line) and len(line.split()) >= 5]
    if not bullets:
        bullets = [line for line in lines if len(line.split()) >= 8 and not DATE_RANGE_RE.search(line)]
    # Prefer bullets with numbers (measurable impact)
    scored = sorted(enumerate(bullets), key=lambda ib: (0 if re.search(r"\d", ib[1]) else 1, ib[0]))
    return [b for _, b in scored[:limit]]


def extract_education(sections: dict[str, list[str]], text: str) -> list[str]:
    lines = sections.get("education") or [line for line in text.split("\n") if DEGREE_RE.search(line)]
    out = []
    for line in lines:
        clean = strip_bullet(line)
        if len(clean) < 4:
            continue
        out.append(clean[:160])
        if len(out) >= 3:
            break
    return out


def build_profile(text: str, file_name: str) -> ResumeProfile:
    header, sections = split_sections(text)
    contact, headline = extract_contact(text, header, file_name)

    summary: str | None
    summary_lines = sections.get("summary")
    if summary_lines:
        summary = " ".join(strip_bullet(line) for line in summary_lines)[:700]
    else:
        long_lines = [line for line in text.split("\n")[:20] if len(line.split()) >= 10]
        summary = " ".join(long_lines[:3])[:700] or None

    exp_lines = merge_wrapped_lines(sections.get("experience") or text.split("\n"))
    years, basis = estimate_years(exp_lines, text)

    return ResumeProfile(
        contact=contact,
        headline=headline,
        summary=summary,
        sections=sections,
        roles=extract_roles(exp_lines),
        highlights=extract_highlights(exp_lines),
        education=extract_education(sections, text),
        years_experience=years,
        years_basis=basis,
    )
