"""
Generate demo resumes.

    python scripts/generate_sample_resumes.py                         # PDFs in ./sample_resumes
    python scripts/generate_sample_resumes.py --out ../samples/resumes --docx --edge-cases

--docx writes a .docx copy of each resume to <out>/docx/.

--edge-cases also writes files that exercise the error handling:
  scanned_resume.pdf       image-only PDF with no selectable text   → no_text
  not_really_a.pdf         plain text renamed to .pdf                → invalid_pdf
  truncated_resume.pdf     a valid PDF cut off halfway               → unreadable_pdf
  password_protected.pdf   AES-encrypted PDF (password: secret)      → encrypted_pdf
  corrupt_resume.docx      zip header but not a Word document        → invalid_docx
  resume.txt               unsupported type (rejected in the browser) → unsupported_type

Run from the backend/ directory so the `app` package is importable.
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.data.sample_data import JOB_TEMPLATES, SAMPLE_RESUMES
from app.services.sample_pdf import render_resume_pdf, sample_file_name


def write_edge_cases(out: Path) -> None:
    from reportlab.lib.pagesizes import LETTER
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    # Grey bars that look like lines of text in a scan, but contain no text objects
    c.setFillGray(0.75)
    y = 720
    for width in (260, 180, 420, 400, 380, 410, 300, 390, 405, 360, 220):
        c.rect(72, y, width, 9, stroke=0, fill=1)
        y -= 22
    c.showPage()
    c.save()
    (out / "scanned_resume.pdf").write_bytes(buf.getvalue())

    (out / "not_really_a.pdf").write_text("Jane Doe\nThis is a plain text file with a .pdf extension.\n")

    full = render_resume_pdf(SAMPLE_RESUMES[0])
    (out / "truncated_resume.pdf").write_bytes(full[: len(full) // 2])

    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    writer.append(PdfReader(io.BytesIO(full)))
    writer.encrypt(user_password="secret", owner_password="owner", algorithm="AES-128")
    encrypted = io.BytesIO()
    writer.write(encrypted)
    (out / "password_protected.pdf").write_bytes(encrypted.getvalue())

    (out / "corrupt_resume.docx").write_bytes(b"PK\x03\x04 this is not a real Word document")
    (out / "resume.txt").write_text("Plain-text resumes are not supported; export to PDF or DOCX.\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default="sample_resumes", help="Output directory (default: ./sample_resumes)")
    parser.add_argument("--edge-cases", action="store_true", help="Also write invalid/scanned files for error demos")
    parser.add_argument("--with-jds", action="store_true", help="Also write the job description templates as .txt")
    parser.add_argument("--docx", action="store_true", help="Also write each resume as .docx in <out>/docx/")
    args = parser.parse_args()

    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    for resume in SAMPLE_RESUMES:
        path = out / sample_file_name(resume)
        path.write_bytes(render_resume_pdf(resume))
        print(f"  wrote {path.name:<32} {resume['headline']}")

    if args.docx:
        from app.services.sample_docx import render_resume_docx

        docx_dir = out / "docx"
        docx_dir.mkdir(exist_ok=True)
        for resume in SAMPLE_RESUMES:
            (docx_dir / sample_file_name(resume).replace(".pdf", ".docx")).write_bytes(render_resume_docx(resume))
        print(f"  wrote {len(SAMPLE_RESUMES)} .docx resumes to {docx_dir.name}/")

    if args.with_jds:
        jd_dir = out / "job_descriptions"
        jd_dir.mkdir(exist_ok=True)
        for t in JOB_TEMPLATES:
            (jd_dir / f"{t['id']}.txt").write_text(t["description"])
        print(f"  wrote {len(JOB_TEMPLATES)} job descriptions to {jd_dir.name}/")

    if args.edge_cases:
        write_edge_cases(out)
        print("  wrote 6 edge-case files (scanned, fake, truncated, encrypted, corrupt .docx, .txt)")

    print(f"\nDone → {out}")


if __name__ == "__main__":
    main()
