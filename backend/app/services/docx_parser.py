"""
DOCX → text with python-docx.

Before python-docx touches the file, the archive is checked cheaply:

* An OLE compound file (D0 CF 11 E0 …) is either a password-protected OOXML
  document — Office stores those as an `EncryptedPackage` stream inside a CFB
  container — or a legacy binary .doc renamed to .docx.
* The zip must contain `word/document.xml`.
* The total *uncompressed* size is capped, so a small zip bomb can't exhaust
  memory when the XML is parsed.

Paragraphs and tables are read in document order. List paragraphs get a "• "
prefix because downstream section/role detection relies on bullet markers,
which DOCX stores as numbering properties rather than characters.
"""

from __future__ import annotations

import io
import zipfile

from app.config import settings
from app.errors import DocumentError
from app.services.parsed_document import ParsedDocument, finalize_text

OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ENCRYPTED_MARKER = "EncryptedPackage".encode("utf-16-le")


def validate_docx_bytes(data: bytes) -> None:
    if data.startswith(OLE_SIGNATURE):
        if _ENCRYPTED_MARKER in data:
            raise DocumentError(
                "encrypted_docx", "This Word document is password-protected. Remove the password and upload it again."
            )
        raise DocumentError(
            "unsupported_type",
            "This is an older Word .doc file. Open it in Word and save it as .docx or PDF, then upload it again.",
        )
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = set(archive.namelist())
            uncompressed = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile as exc:
        raise DocumentError(
            "invalid_docx",
            "This file has a .docx extension but isn't a valid Word document. It may be corrupted or renamed.",
        ) from exc
    if "word/document.xml" not in names:
        raise DocumentError("invalid_docx", "This archive is not a Word document (word/document.xml is missing).")
    if uncompressed > settings.max_docx_uncompressed_bytes:
        raise DocumentError(
            "file_too_large",
            f"This document expands to {uncompressed / 1024 / 1024:.0f} MB when unpacked; "
            f"the limit is {settings.max_docx_uncompressed_mb:g} MB.",
        )


def _paragraph_text(paragraph) -> str:
    text = paragraph.text.strip()
    if not text:
        return ""
    p_pr = paragraph._p.pPr
    style_name = (paragraph.style.name or "") if paragraph.style is not None else ""
    is_list = (p_pr is not None and p_pr.numPr is not None) or style_name.lower().startswith("list")
    return f"• {text}" if is_list else text


def _iter_block_text(document) -> list[str]:
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    lines: list[str] = []
    for child in document.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            lines.append(_paragraph_text(Paragraph(child, document)))
        elif tag == "tbl":
            for row in Table(child, document).rows:
                cells: list[str] = []
                for cell in row.cells:
                    value = " ".join(p.text.strip() for p in cell.paragraphs if p.text.strip())
                    if value and value not in cells:  # merged cells repeat their text
                        cells.append(value)
                if cells:
                    lines.append(" | ".join(cells))
    return lines


def extract_docx(data: bytes) -> ParsedDocument:
    validate_docx_bytes(data)
    try:
        import docx
    except ImportError as exc:  # pragma: no cover - python-docx is a pinned dependency
        raise DocumentError("unsupported_type", "DOCX support is not installed on this server.") from exc
    try:
        document = docx.Document(io.BytesIO(data))
        lines = _iter_block_text(document)
    except DocumentError:
        raise
    except Exception as exc:  # lxml / python-docx raise assorted types on corrupt XML
        raise DocumentError(
            "unreadable_docx", "The Word document is damaged and no text could be read. Re-save it and try again."
        ) from exc

    return finalize_text(
        "\n".join(lines),
        page_count=None,
        extractor="python-docx",
        source_format="docx",
        empty_message="No text found in this Word document. It may contain only images.",
    )
