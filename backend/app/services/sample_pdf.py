"""Render the bundled sample resumes as real, text-based PDFs (reportlab)."""

from __future__ import annotations

import io
from functools import lru_cache
from xml.sax.saxutils import escape

from app.data.sample_data import get_resume


def render_resume_pdf(resume: dict) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=f"{resume['name']} — Resume",
        author=resume["name"],
    )
    ink = colors.HexColor("#1F2430")
    soft = colors.HexColor("#5A6070")
    name_style = ParagraphStyle("name", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=ink)
    headline_style = ParagraphStyle("headline", fontName="Helvetica", fontSize=11.5, leading=15, textColor=soft)
    contact_style = ParagraphStyle("contact", fontName="Helvetica", fontSize=9.5, leading=13, textColor=soft)
    section_style = ParagraphStyle(
        "section", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=ink, spaceBefore=12, spaceAfter=4
    )
    role_style = ParagraphStyle(
        "role", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=ink, spaceBefore=6
    )
    body_style = ParagraphStyle("body", fontName="Helvetica", fontSize=9.8, leading=13.5, textColor=ink)
    bullet_style = ParagraphStyle("bullet", parent=body_style, leftIndent=12, firstLineIndent=-9, spaceAfter=2)

    story = [
        Paragraph(escape(resume["name"]), name_style),
        Paragraph(escape(resume["headline"]), headline_style),
        Spacer(1, 3),
        Paragraph(" | ".join(escape(c) for c in resume["contact"]), contact_style),
        Spacer(1, 6),
        HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#C9CDD6")),
        Paragraph("Summary", section_style),
        Paragraph(escape(resume["summary"]), body_style),
        Paragraph("Experience", section_style),
    ]
    for job in resume["experience"]:
        story.append(Paragraph(f"{escape(job['title'])} — {escape(job['period'])}", role_style))
        for bullet in job["bullets"]:
            story.append(Paragraph(f"•&nbsp;&nbsp;{escape(bullet)}", bullet_style))
    story += [
        Paragraph("Skills", section_style),
        Paragraph(escape(resume["skills"]), body_style),
        Paragraph("Education", section_style),
    ]
    story += [Paragraph(escape(line), body_style) for line in resume["education"]]
    doc.build(story)
    return buf.getvalue()


@lru_cache(maxsize=32)
def sample_pdf_bytes(resume_id: str) -> bytes | None:
    resume = get_resume(resume_id)
    if resume is None:
        return None
    return render_resume_pdf(resume)


def sample_file_name(resume: dict) -> str:
    return f"{resume['name'].lower().replace(' ', '_')}_resume.pdf"
