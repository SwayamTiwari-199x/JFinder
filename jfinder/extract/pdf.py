from __future__ import annotations

import io

from pypdf import PdfReader


class NoTextLayer(Exception):
    """The PDF has no extractable text (almost always a scan)."""


def pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:  # pypdf raises several unrelated types on malformed input
        raise NoTextLayer(f"could not read this PDF: {exc}") from exc
    if not text.strip():
        raise NoTextLayer("this PDF has no text layer — export it again from the source document")
    return text
