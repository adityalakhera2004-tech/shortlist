import json

import pytest

from app.data.sample_data import JOB_TEMPLATES, SAMPLE_RESUMES
from app.errors import PDFParseError
from app.services.pdf_parser import extract_text
from app.services.skill_extractor import build_job_profile, find_skills
from app.services.text_processing import merge_wrapped_lines, normalize_text

EXPECTED_TOP = {
    "senior-react": "Maya Chen",
    "data-scientist": "Priya Raman",
    "backend-python": "Arjun Mehta",
    "platform-engineer": "Lukas Brandt",
}


def screen(client, jd, pdfs):
    files = [("files", (f"{rid}.pdf", data, "application/pdf")) for rid, data in pdfs.items()]
    r = client.post("/api/screen", data={"job_description": jd, "client_ids": json.dumps(list(pdfs))}, files=files)
    assert r.status_code == 200
    return [json.loads(line) for line in r.text.splitlines()]


def test_normalize_handles_ligatures_hyphens_and_cid_bullets():
    raw = "(cid:127) Built a ﬁne-grained cache for develop-\nment builds"
    assert normalize_text(raw) == "• Built a fine-grained cache for development builds"


def test_merge_wrapped_lines_rejoins_bullets():
    lines = [
        "• Cut p95 latency from 480 ms to 90 ms for 15k requests per",
        "second across the API.",
        "• Next bullet here",
    ]
    assert merge_wrapped_lines(lines)[0].endswith("per second across the API.")


def test_skill_matching_respects_word_boundaries_and_case():
    hits = find_skills("JavaScript developer who likes to go hiking. Wrote services in Go and R, plus Node.")
    assert "JavaScript" in hits and "Java" not in hits
    assert "Go" in hits and hits["Go"].count == 1
    assert "R" in hits and "Node.js" in hits


def test_required_vs_preferred_sections():
    profile = build_job_profile(
        "Requirements\n- Python and SQL\n\nNice to have\n- Experience with Airflow\n- Spark is a plus"
    )
    importance = {s.name: s.importance for s in profile.skills}
    assert importance == {"Python": "required", "SQL": "required", "Airflow": "preferred", "Spark": "preferred"}


def test_pdf_errors_have_codes():
    with pytest.raises(PDFParseError) as e:
        extract_text("resume.txt", b"plain text")
    assert e.value.code == "unsupported_type"
    with pytest.raises(PDFParseError) as e:
        extract_text("resume.pdf", b"hello world")
    assert e.value.code == "invalid_pdf"


def test_sample_pdf_round_trip(sample_pdfs):
    doc = extract_text("maya.pdf", sample_pdfs["maya-chen"])
    assert "Lumen Analytics" in doc.text and doc.page_count == 1


@pytest.mark.parametrize("template", JOB_TEMPLATES, ids=lambda t: t["id"])
def test_end_to_end_ranking(client, sample_pdfs, template):
    events = screen(client, template["description"], sample_pdfs)
    assert events[0]["event"] == "start" and events[-1]["event"] == "done"
    results = [e["candidate"] for e in events if e["event"] == "result"]
    assert len(results) == len(SAMPLE_RESUMES)
    ranked = sorted(results, key=lambda c: -c["scores"]["overall"])
    assert ranked[0]["contact"]["name"] == EXPECTED_TOP[template["id"]]
    assert ranked[0]["scores"]["overall"] > 60
    assert ranked[-1]["scores"]["overall"] < 25
    stages = [e["stage"] for e in events if e["event"] == "stage" and e["id"] == "maya-chen"]
    assert stages == ["parsing", "parsed", "scoring"]


def test_bad_file_reports_error_but_batch_continues(client, sample_pdfs):
    files = [
        ("files", ("broken.pdf", b"not a pdf at all", "application/pdf")),
        ("files", ("maya.pdf", sample_pdfs["maya-chen"], "application/pdf")),
    ]
    r = client.post(
        "/api/screen",
        data={"job_description": JOB_TEMPLATES[0]["description"], "client_ids": '["bad","good"]'},
        files=files,
    )
    events = [json.loads(line) for line in r.text.splitlines()]
    assert {"event": "error", "id": "bad", "code": "invalid_pdf"}.items() <= next(
        e for e in events if e["event"] == "error"
    ).items()
    assert any(e["event"] == "result" and e["id"] == "good" for e in events)
    assert events[-1] == {**events[-1], "screened": 1, "failed": 1}


def test_validation_errors(client):
    r = client.post(
        "/api/screen", data={"job_description": "short"}, files=[("files", ("a.pdf", b"%PDF-", "application/pdf"))]
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "job_description_too_short"
