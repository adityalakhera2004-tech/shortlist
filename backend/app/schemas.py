from typing import Literal

from pydantic import BaseModel, Field

Importance = Literal["required", "preferred"]
SkillKind = Literal["hard", "soft"]


class Skill(BaseModel):
    name: str
    category: str
    kind: SkillKind
    importance: Importance = "required"
    mentions: int = 1


class SkillMatch(Skill):
    evidence: str | None = None  # resume sentence that mentions the skill
    implied_by: str | None = None  # set when matched via a more specific tool


class JobProfile(BaseModel):
    skills: list[Skill]
    keyphrases: list[str]
    requirements: list[str]  # requirement sentences used for semantic evidence
    word_count: int


class ExtractRequest(BaseModel):
    text: str = Field(default="", max_length=20000)


class JobTemplate(BaseModel):
    id: str
    title: str
    team: str
    description: str


class ContactInfo(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    linkedin: str | None = None
    github: str | None = None
    website: str | None = None


class RoleEntry(BaseModel):
    title: str
    period: str | None = None


class Evidence(BaseModel):
    requirement: str
    resume_line: str
    similarity: float  # raw cosine
    strength: float  # 0..1 calibrated for display
    shared_terms: list[str]


class ScoreBreakdown(BaseModel):
    overall: float  # 0..100 at the server's default weighting
    semantic: float  # 0..100 calibrated semantic alignment
    keyword: float  # 0..100 combined keyword score
    semantic_raw: float  # raw cosine similarity
    skill_coverage: float  # 0..100 weighted skill coverage
    keyphrase_overlap: float  # 0..100
    required_matched: int
    required_total: int
    preferred_matched: int
    preferred_total: int
    keyphrases_matched: int
    keyphrases_total: int
    semantic_weight: float


class Candidate(BaseModel):
    id: str
    file_name: str
    contact: ContactInfo
    headline: str | None = None
    summary: str | None = None
    roles: list[RoleEntry]
    experience_highlights: list[str]
    education: list[str]
    years_experience: float | None = None
    years_basis: str | None = None
    sections_found: list[str]
    page_count: int | None = None  # None for DOCX
    source_format: Literal["pdf", "docx"] = "pdf"
    word_count: int
    scores: ScoreBreakdown
    matched_skills: list[SkillMatch]
    missing_skills: list[Skill]
    extra_skills: list[str]
    matched_keyphrases: list[str]
    missing_keyphrases: list[str]
    evidence: list[Evidence]
    rationale: list[str]
    warnings: list[str]
    engine: str
    text_preview: str


class SampleResume(BaseModel):
    id: str
    file_name: str
    name: str
    headline: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    engine: str
    engine_status: Literal["loading", "ready", "fallback", "error"]
    engine_detail: str | None = None
    semantic_weight: float
    limits: dict
