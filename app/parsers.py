"""Extracts plain text from uploaded documents so the classifier has
something to reason over.
"""

from __future__ import annotations

import io
from pathlib import Path


class UnsupportedFileTypeError(Exception):
    pass


class EmptyDocumentError(Exception):
    pass


def extract_text(filename: str, content: bytes) -> str:
    """Dispatch to the right parser based on file extension.

    Raises UnsupportedFileTypeError for unknown extensions and
    EmptyDocumentError if extraction yields no usable text.
    """
    suffix = Path(filename).suffix.lower()

    if suffix == ".txt":
        text = _extract_txt(content)
    elif suffix == ".pdf":
        text = _extract_pdf(content)
    elif suffix == ".docx":
        text = _extract_docx(content)
    else:
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{suffix}'. Supported: .txt, .pdf, .docx"
        )

    text = text.strip()
    if not text:
        raise EmptyDocumentError(
            f"No extractable text found in '{filename}' "
            "(it may be a scanned/image-only document)."
        )
    return text


def _extract_txt(content: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    # Last resort: decode with replacement so we never hard-crash on odd bytes.
    return content.decode("utf-8", errors="replace")


def _extract_pdf(content: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages)


def _extract_docx(content: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(content))
    paragraphs = [p.text for p in document.paragraphs]
    return "\n".join(paragraphs)
