"""Skill taxonomy matching, requirement weighting and implied skills."""

import pytest

from app.data.skills import IMPLIES, SKILLS
from app.schemas import JobProfile, Skill
from app.services.parsed_document import ParsedDocument
from app.services.scorer import _keyword_layer, prepare_resume
from app.services.skill_extractor import build_job_profile, extract_keyphrases, find_skills


@pytest.mark.parametrize(
    ("text", "skill", "present"),
    [
        # aliases
        ("Ran k8s clusters", "Kubernetes", True),
        ("Used postgres heavily", "PostgreSQL", True),
        ("Wrote services in golang", "Go", True),
        ("Python3 scripts", "Python", True),
        # word boundaries
        ("JavaScript engineer", "Java", False),
        ("Experienced in Reactive programming", "React", False),
        ("C++ and C# developer", "C++", True),
        ("C++ and C# developer", "C#", True),
        # plurals
        ("Built microservices", "Microservices", True),
        ("Designed REST APIs", "REST APIs", True),
        # case-sensitive names that are also English words
        ("Wrote services in Go and Python", "Go", True),
        ("Let's go to the office", "Go", False),
        ("Ready to Go live next week", "Go", False),
        ("Built pipelines in R and SQL", "R", True),
        ("Worked in R&D on new features", "R", False),
        ("Built APIs with Express and Node", "Express", True),
        ("We express interest in this role", "Express", False),
    ],
)
def test_find_skills(text, skill, present):
    assert (skill in find_skills(text)) is present


def test_mentions_are_counted_once_per_occurrence():
    hits = find_skills("Python, more python, and PYTHON3. Also Kubernetes (k8s).")
    assert hits["Python"].count == 3
    assert hits["Kubernetes"].count == 2


def test_taxonomy_integrity():
    names = [name for name, *_ in SKILLS]
    assert len(names) == len(set(names)), "duplicate skill names"
    assert all(kind in ("hard", "soft") for _, _, kind, _ in SKILLS)
    for tool, broader in IMPLIES.items():
        assert tool in names and all(b in names for b in broader), tool


# ── required vs preferred ───────────────────────────────────────────────────


def importance(jd: str) -> dict[str, str]:
    return {s.name: s.importance for s in build_job_profile(jd).skills}


def test_sections_set_importance():
    jd = "Requirements\n- Python and SQL\n\nNice to have\n- Experience with Airflow\n- Spark is a plus"
    assert importance(jd) == {"Python": "required", "SQL": "required", "Airflow": "preferred", "Spark": "preferred"}


def test_inline_nice_to_have_splits_a_line():
    assert importance("We need Go and Python engineers. Nice to have: Rust") == {
        "Go": "required",
        "Python": "required",
        "Rust": "preferred",
    }


def test_inline_preferred_marker():
    assert importance("Requirements\n- Terraform experience (preferred)\n- Strong Python") == {
        "Python": "required",
        "Terraform": "preferred",
    }


def test_required_wins_when_a_skill_appears_in_both():
    jd = "Requirements\n- Docker in production\n\nNice to have\n- Docker Compose and Helm"
    assert importance(jd) == {"Docker": "required", "Helm": "preferred"}


def test_short_sentences_keep_their_section_context():
    """Regression: 'We use Kafka internally.' used to be mistaken for a heading and marked required."""
    jd = (
        "Requirements\n- Python and Docker\n\n"
        "About the company\nWe use Kafka internally.\n\n"
        "Nice to have\nRedis or RabbitMQ."
    )
    assert importance(jd) == {
        "Python": "required",
        "Docker": "required",
        "Kafka": "preferred",
        "Redis": "preferred",
        "RabbitMQ": "preferred",
    }


def test_keyphrases_exclude_pure_skill_phrases():
    jd = "Requirements\n- Build churn prediction models with Python and SQL\n- Own churn prediction end to end"
    phrases = extract_keyphrases(jd, exclude={s.name for s in build_job_profile(jd).skills})
    assert "churn prediction" in phrases
    assert "python sql" not in phrases


# ── keyword layer maths ─────────────────────────────────────────────────────


def _job(*skills: tuple[str, str, str], phrases: list[str] | None = None) -> JobProfile:
    return JobProfile(
        skills=[Skill(name=n, category="x", kind=k, importance=i) for n, k, i in skills],  # type: ignore[arg-type]
        keyphrases=phrases or [],
        requirements=[],
        word_count=0,
    )


def _resume(text: str):
    doc = ParsedDocument(text=text, page_count=1, extractor="test", word_count=len(text.split()))
    return prepare_resume("r1", "r1.pdf", doc)


def test_weighted_coverage_uses_importance_and_soft_skill_multiplier():
    job = _job(
        ("Python", "hard", "required"),  # weight 1.0 — matched
        ("Kafka", "hard", "required"),  # weight 1.0 — missing
        ("Terraform", "hard", "preferred"),  # weight 0.5 — matched
        ("Mentoring", "soft", "required"),  # weight 0.6 — matched
    )
    kw = _keyword_layer(job, _resume("Python services, Terraform modules, and mentoring two engineers."))
    assert kw["coverage"] == pytest.approx((1.0 + 0.5 + 0.6) / (1.0 + 1.0 + 0.5 + 0.6))
    assert kw["counts"] == {"required": [2, 3], "preferred": [1, 1]}
    assert [s.name for s in kw["missing"]] == ["Kafka"]


def test_keyword_score_blends_skills_and_phrases():
    job = _job(("Python", "hard", "required"), phrases=["churn prediction", "feature store"])
    kw = _keyword_layer(job, _resume("Built churn prediction models in Python."))
    assert kw["keyword"] == pytest.approx(0.75 * 1.0 + 0.25 * 0.5)


def test_implied_skill_counts_and_is_labelled():
    job = _job(("SQL", "hard", "required"))
    kw = _keyword_layer(job, _resume("Tuned PostgreSQL indexes for reporting queries."))
    assert kw["coverage"] == 1.0
    (match,) = kw["matched"]
    assert match.implied_by == "PostgreSQL" and match.mentions == 0
    assert "PostgreSQL" in (match.evidence or "")


def test_implication_is_single_hop():
    """Helm implies Kubernetes, but that inferred Kubernetes does not in turn imply Docker."""
    job = _job(("Kubernetes", "hard", "required"), ("Docker", "hard", "required"))
    kw = _keyword_layer(job, _resume("Packaged releases as Helm charts."))
    assert [s.name for s in kw["matched"]] == ["Kubernetes"]
    assert [s.name for s in kw["missing"]] == ["Docker"]


def test_empty_job_profile_scores_zero_without_dividing_by_zero():
    kw = _keyword_layer(_job(), _resume("Python developer"))
    assert kw["keyword"] == 0.0 and kw["coverage"] == 0.0
