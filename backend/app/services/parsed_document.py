"""The format-independent result of text extraction, and the shared post-processing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.config import settings
from app.errors import DocumentError
from app.services.text_processing import normalize_text, word_count

SourceFormat = Literal["pdf", "docx"]


@dataclass
class ParsedDocument:
    text: str
    page_count: int | None  # None for formats without fixed pages (DOCX)
    extractor: str
    word_count: int
    source_format: SourceFormat = "pdf"


def finalize_text(
    raw: str,
    *,
    page_count: int | None,
    extractor: str,
    source_format: SourceFormat,
    empty_message: str,
) -> ParsedDocument:
    """Normalise extracted text and reject documents with too little of it."""
    text = normalize_text(raw)
    words = word_count(text)
    if words == 0:
        raise DocumentError("no_text", empty_message)
    if words < settings.min_resume_words:
        raise DocumentError(
            "too_little_text",
            f"Only {words} words could be extracted. "
            "The resume may be mostly images or use an unsupported font encoding.",
        )
    return ParsedDocument(
        text=text, page_count=page_count, extractor=extractor, word_count=words, source_format=source_format
    )
