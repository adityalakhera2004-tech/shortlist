"""Render the bundled sample resumes as .docx files (python-docx)."""

from __future__ import annotations

import io

from app.data.sample_data import get_resume


def render_resume_docx(resume: dict) -> bytes:
    import docx

    document = docx.Document()
    document.core_properties.title = f"{resume['name']} — Resume"
    document.add_heading(resume["name"], level=0)
    document.add_paragraph(resume["headline"])
    document.add_paragraph(" | ".join(resume["contact"]))

    document.add_heading("Summary", level=1)
    document.add_paragraph(resume["summary"])

    document.add_heading("Experience", level=1)
    for job in resume["experience"]:
        role = document.add_paragraph()
        role.add_run(f"{job['title']} — {job['period']}").bold = True
        for bullet in job["bullets"]:
            document.add_paragraph(bullet, style="List Bullet")

    document.add_heading("Skills", level=1)
    # A table, as many real resumes use for skills
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Technical"
    table.cell(0, 1).text = resume["skills"]

    document.add_heading("Education", level=1)
    for line in resume["education"]:
        document.add_paragraph(line)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def sample_docx_bytes(resume_id: str) -> bytes | None:
    resume = get_resume(resume_id)
    return render_resume_docx(resume) if resume else None
