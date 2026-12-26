"""Document ingestion: every failure mode maps to a stable error code."""

import io
import zipfile

import pytest
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.data.sample_data import SAMPLE_RESUMES
from app.errors import DocumentError
from app.services.documents import extract_document
from app.services.resume_profile import build_profile
from app.services.sample_docx import render_resume_docx
from app.services.sample_pdf import render_resume_pdf
from tests.conftest import override_settings

MAYA = SAMPLE_RESUMES[0]


@pytest.fixture(scope="module")
def maya_pdf() -> bytes:
    return render_resume_pdf(MAYA)


@pytest.fixture(scope="module")
def maya_docx() -> bytes:
    return render_resume_docx(MAYA)


def code_of(name: str, data: bytes) -> str:
    with pytest.raises(DocumentError) as exc:
        extract_document(name, data)
    return exc.value.code


def make_pdf(pages: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    for text in pages:
        y = 720
        for line in text.split("\n"):
            c.drawString(72, y, line)
            y -= 14
        c.showPage()
    c.save()
    return buf.getvalue()


def encrypt_pdf(data: bytes, user_password: str) -> bytes:
    writer = PdfWriter()
    writer.append(PdfReader(io.BytesIO(data)))
    writer.encrypt(user_password=user_password, owner_password="owner", algorithm="AES-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


# ── format-independent checks ───────────────────────────────────────────────


@pytest.mark.parametrize(
    ("name", "expected"),
    [("resume.txt", "unsupported_type"), ("resume", "unsupported_type"), ("resume.doc", "unsupported_type")],
)
def test_unsupported_extensions(name, expected, maya_pdf):
    assert code_of(name, maya_pdf) == expected


def test_extension_check_is_case_insensitive(maya_pdf):
    assert extract_document("MAYA_RESUME.PDF", maya_pdf).word_count > 100


@pytest.mark.parametrize("name", ["empty.pdf", "empty.docx"])
def test_empty_file(name):
    assert code_of(name, b"") == "empty_file"


def test_oversized_file_rejected_before_parsing(maya_pdf):
    with override_settings(max_file_mb=0.001):  # ~1 KB
        assert code_of("big.pdf", maya_pdf) == "file_too_large"


# ── PDF ──────────────────────────────────────────────────────────────────────


def test_pdf_password_protected(maya_pdf):
    assert code_of("locked.pdf", encrypt_pdf(maya_pdf, "secret")) == "encrypted_pdf"


def test_pdf_with_owner_password_only_is_readable(maya_pdf):
    doc = extract_document("owner_only.pdf", encrypt_pdf(maya_pdf, ""))
    assert "Lumen Analytics" in doc.text


@pytest.mark.parametrize("fraction", [0.5, 0.9])
def test_pdf_truncated(maya_pdf, fraction):
    assert code_of("cut.pdf", maya_pdf[: int(len(maya_pdf) * fraction)]) == "unreadable_pdf"


def test_pdf_signature_missing():
    assert code_of("fake.pdf", b"Jane Doe\nNot a PDF at all") == "invalid_pdf"


def test_pdf_with_leading_junk_still_parses(maya_pdf):
    assert extract_document("junk.pdf", b"garbage\n" + maya_pdf).word_count > 100


def test_pdf_image_only_reports_no_text():
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    c.rect(72, 600, 300, 100, fill=1)
    c.showPage()
    c.save()
    assert code_of("scan.pdf", buf.getvalue()) == "no_text"


def test_pdf_with_too_few_words():
    assert code_of("short.pdf", make_pdf(["Jane Doe\nEngineer at Acme"])) == "too_little_text"


def test_pdf_page_limit_applies(maya_pdf):
    filler = "\n".join(f"Line {i} describing Python and Kubernetes work on page" for i in range(10))
    data = make_pdf([filler] * 6)
    with override_settings(max_pages=2):
        doc = extract_document("long.pdf", data)
    assert doc.page_count == 6
    assert doc.word_count < 6 * 70  # only the first two pages were read


# ── DOCX ─────────────────────────────────────────────────────────────────────


def test_docx_extracts_bullets_tables_and_profile(maya_docx):
    doc = extract_document("maya.docx", maya_docx)
    assert doc.source_format == "docx" and doc.page_count is None
    assert doc.text.count("• ") == sum(len(job["bullets"]) for job in MAYA["experience"])
    assert "Technical | React" in doc.text  # table rows are kept, in document order
    profile = build_profile(doc.text, "maya.docx")
    assert profile.contact.name == "Maya Chen"
    assert profile.contact.email == "maya.chen@mailbox.dev"
    assert [r.title for r in profile.roles][:1] == ["Senior Frontend Engineer, Lumen Analytics"]


def test_docx_and_pdf_yield_the_same_profile(maya_pdf, maya_docx):
    from_pdf = build_profile(extract_document("m.pdf", maya_pdf).text, "m.pdf")
    from_docx = build_profile(extract_document("m.docx", maya_docx).text, "m.docx")
    assert from_docx.contact == from_pdf.contact
    assert from_docx.years_experience == from_pdf.years_experience
    assert [r.title for r in from_docx.roles] == [r.title for r in from_pdf.roles]


def test_docx_password_protected(maya_docx):
    ooxml = pytest.importorskip("msoffcrypto.format.ooxml")
    out = io.BytesIO()
    ooxml.OOXMLFile(io.BytesIO(maya_docx)).encrypt("secret", out)
    assert code_of("locked.docx", out.getvalue()) == "encrypted_docx"


def test_legacy_doc_renamed_to_docx():
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 1024
    assert code_of("old.docx", ole) == "unsupported_type"


def _zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in entries.items():
            z.writestr(name, content)
    return buf.getvalue()


@pytest.mark.parametrize(
    "data",
    [b"PK\x03\x04 not really a zip", _zip({"readme.txt": b"hello"})],
    ids=["not-a-zip", "zip-without-document-xml"],
)
def test_invalid_docx(data):
    assert code_of("bad.docx", data) == "invalid_docx"


def test_docx_with_corrupt_xml():
    assert code_of("broken.docx", _zip({"word/document.xml": b"<w:document><unclosed>"})) == "unreadable_docx"


def test_docx_zip_bomb_rejected_without_decompressing():
    bomb = _zip({"word/document.xml": b"<w:t>" + b"A" * 5_000_000 + b"</w:t>"})
    assert len(bomb) < 50_000  # tiny on the wire...
    with override_settings(max_docx_uncompressed_mb=1):  # ...but 5 MB unpacked
        assert code_of("bomb.docx", bomb) == "file_too_large"


def test_docx_without_text():
    import docx

    buf = io.BytesIO()
    docx.Document().save(buf)
    assert code_of("blank.docx", buf.getvalue()) == "no_text"
