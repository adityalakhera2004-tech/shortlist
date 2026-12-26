"""Format dispatch for uploaded resumes: shared size checks, then PDF or DOCX extraction."""

from __future__ import annotations

from pathlib import PurePath

from app.config import settings
from app.errors import DocumentError
from app.services.docx_parser import extract_docx
from app.services.parsed_document import ParsedDocument
from app.services.pdf_parser import extract_pdf

SUPPORTED_EXTENSIONS = {".pdf": extract_pdf, ".docx": extract_docx}


def validate_upload(file_name: str, data: bytes) -> str:
    """Checks that apply to every format. Returns the lower-case extension."""
    ext = PurePath(file_name or "").suffix.lower()
    if ext == ".doc":
        raise DocumentError(
            "unsupported_type", "Older .doc files aren't supported. Save the resume as .docx or PDF and try again."
        )
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentError(
            "unsupported_type", "Only PDF and DOCX files are supported. Export the resume and try again."
        )
    if not data:
        raise DocumentError("empty_file", "The file is empty (0 bytes).")
    if len(data) > settings.max_file_bytes:
        raise DocumentError(
            "file_too_large",
            f"File is {len(data) / 1024 / 1024:.1f} MB; the limit is {settings.max_file_mb:g} MB.",
        )
    return ext


def extract_document(file_name: str, data: bytes) -> ParsedDocument:
    """Validate and extract text. Raises DocumentError with a stable code and a user-facing message."""
    ext = validate_upload(file_name, data)
    return SUPPORTED_EXTENSIONS[ext](data)
