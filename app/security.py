"""Security utilities: PDF validation, filename sanitization, and read-only SQL guards."""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
from typing import Any

import fitz  # PyMuPDF

from app.config import MAX_PDF_BYTES


class SecurityValidationError(ValueError):
    """Raised when an uploaded file or user input fails security checks."""


class QuotaExceededError(RuntimeError):
    """Raised when the global 100-paper extraction limit would be exceeded."""


def sanitize_filename(raw_name: str) -> str:
    """Strip directory traversal and control characters while keeping a readable PDF name."""
    base = Path(raw_name or "paper.pdf").name
    cleaned = re.sub(r"[\x00-\x1f\x7f<>:\"/\\|?*]+", "_", base).strip(" .")
    if not cleaned:
        cleaned = "paper.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:180]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_and_inspect_pdf(data: bytes, filename: str) -> dict[str, Any]:
    """Validate uploaded PDF magic bytes, size, parseability, and extractable text."""
    if not data:
        raise SecurityValidationError(f"'{filename}' is empty.")
    if len(data) > MAX_PDF_BYTES:
        mb = len(data) / (1024 * 1024)
        limit_mb = MAX_PDF_BYTES / (1024 * 1024)
        raise SecurityValidationError(
            f"'{filename}' is {mb:.1f} MB, exceeding the {limit_mb:.0f} MB per-file limit."
        )
    if not data[:1024].lstrip().startswith(b"%PDF-"):
        raise SecurityValidationError(
            f"'{filename}' is not a valid PDF file (missing %PDF- header)."
        )

    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise SecurityValidationError(f"'{filename}' could not be parsed as a PDF: {exc}") from exc

    try:
        page_count = len(doc)
        if page_count <= 0:
            raise SecurityValidationError(f"'{filename}' contains zero pages.")
        text_chars = 0
        for page in doc:
            text_chars += len(page.get_text("text").strip())
            if text_chars >= 40:
                break
        if text_chars < 20:
            raise SecurityValidationError(
                f"'{filename}' has no extractable text (scanned image-only PDFs are not supported yet)."
            )
    finally:
        doc.close()

    return {
        "safe_filename": sanitize_filename(filename),
        "sha256": sha256_bytes(data),
        "size_bytes": len(data),
        "page_count": page_count,
    }
