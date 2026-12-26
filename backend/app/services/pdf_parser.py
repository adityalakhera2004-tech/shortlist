"""
PDF → text.

pdfplumber is the primary extractor because it keeps reading order and line
breaks well for single- and two-column resumes. pypdf is the fallback for
files pdfplumber chokes on (malformed xref tables, some encrypted-with-empty-
password files, etc.).
"""

from __future__ import annotations

import io
import logging

from app.config import settings
from app.errors import DocumentError
from app.services.parsed_document import ParsedDocument, finalize_text

log = logging.getLogger(__name__)

_ENCRYPTED_MESSAGE = "This PDF is password-protected. Remove the password and upload it again."


def validate_pdf_bytes(data: bytes) -> None:
    # The PDF header may be preceded by a few junk bytes in the wild.
    if b"%PDF-" not in data[:1024]:
        raise DocumentError(
            "invalid_pdf",
            "This file has a .pdf extension but isn't a valid PDF. It may be corrupted or renamed from another format.",
        )


def _extract_with_pdfplumber(data: bytes) -> tuple[str, int]:
    import pdfplumber

    pages: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        page_count = len(pdf.pages)
        for page in pdf.pages[: settings.max_pages]:
            pages.append(page.extract_text(x_tolerance=1.5, y_tolerance=3) or "")
    return "\n\n".join(pages), page_count


def _extract_with_pypdf(data: bytes) -> tuple[str, int]:
    from pypdf import PdfReader
    from pypdf.errors import FileNotDecryptedError

    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        try:
            if not reader.decrypt(""):
                raise DocumentError("encrypted_pdf", _ENCRYPTED_MESSAGE)
        except (FileNotDecryptedError, NotImplementedError) as exc:
            raise DocumentError("encrypted_pdf", _ENCRYPTED_MESSAGE) from exc
    pages = [page.extract_text() or "" for page in reader.pages[: settings.max_pages]]
    return "\n\n".join(pages), len(reader.pages)


def extract_pdf(data: bytes) -> ParsedDocument:
    """Extract text from validated PDF bytes. Raises DocumentError with a user-facing message."""
    validate_pdf_bytes(data)

    text, page_count, extractor = "", 0, "pdfplumber"
    primary_error: Exception | None = None
    try:
        text, page_count = _extract_with_pdfplumber(data)
    except DocumentError:
        raise
    except Exception as exc:  # pdfplumber/pdfminer raise many unrelated types
        primary_error = exc
        log.info("pdfplumber failed (%s); trying pypdf", type(exc).__name__)

    if primary_error is not None or len(text.strip()) < 20:
        try:
            fb_text, fb_pages = _extract_with_pypdf(data)
            if len(fb_text.strip()) > len(text.strip()):
                text, page_count, extractor = fb_text, fb_pages, "pypdf"
        except DocumentError:
            raise
        except Exception as exc:
            if primary_error is not None:
                message = str(primary_error).lower()
                if "password" in message or "encrypt" in message:
                    raise DocumentError("encrypted_pdf", _ENCRYPTED_MESSAGE) from exc
                raise DocumentError(
                    "unreadable_pdf",
                    "The PDF structure is damaged and no text could be read. Re-export it from the original document.",
                ) from exc

    return finalize_text(
        text,
        page_count=page_count,
        extractor=extractor,
        source_format="pdf",
        empty_message="No selectable text found. This looks like a scanned image; "
        "export a text-based PDF or run OCR first.",
    )


def extract_text(file_name: str, data: bytes) -> ParsedDocument:
    """Backwards-compatible entry point; prefer app.services.documents.extract_document."""
    from app.services.documents import extract_document

    return extract_document(file_name, data)
