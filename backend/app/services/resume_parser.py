"""Strict in-memory PDF and plain-text extraction with untrusted upload validation."""

import io
import re
from dataclasses import dataclass
from typing import Literal

from fastapi import status
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.exceptions import AppError

MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_PDF_PAGES = 15
MIN_EXTRACTED_CHARS = 40
MAX_EXTRACTED_CHARS = 50_000

DISALLOWED_TEXT_SIGNATURES = (
    b"MZ",
    b"\x7fELF",
    b"PK\x03\x04",
    b"%PDF-",
)


@dataclass(frozen=True)
class ExtractedResumeText:
    """Validated in-memory extracted text (source binary is discarded immediately)."""

    source_type: Literal["pdf", "txt"]
    text: str
    word_count: int
    char_count: int


def _normalize_extracted_text(raw_text: str) -> str:
    without_ctrl = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]+", " ", raw_text)
    collapsed = re.sub(r"[ \t]+", " ", without_ctrl)
    return re.sub(r"\n{3,}", "\n\n", collapsed).strip()


def extract_safe_resume_text(
    *,
    filename: str | None,
    content_type: str | None,
    raw_bytes: bytes,
) -> ExtractedResumeText:
    """Validate file type/magic/size and extract text safely in memory without executing content."""
    if not raw_bytes:
        raise AppError(
            message="Uploaded resume file is empty.",
            code="EMPTY_RESUME_FILE",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    if len(raw_bytes) > MAX_RESUME_BYTES:
        raise AppError(
            message="Resume file exceeds the strict 5 MB maximum size limit.",
            code="RESUME_FILE_TOO_LARGE",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        )

    lower_name = (filename or "").strip().lower()
    mime = (content_type or "").split(";")[0].strip().lower()

    is_pdf_candidate = lower_name.endswith(".pdf") or mime == "application/pdf"
    is_txt_candidate = lower_name.endswith(".txt") or mime == "text/plain"

    if not is_pdf_candidate and not is_txt_candidate:
        raise AppError(
            message="Only PDF (.pdf) and plain-text (.txt) resume uploads are supported.",
            code="UNSUPPORTED_RESUME_TYPE",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )

    source_type: Literal["pdf", "txt"]
    if is_pdf_candidate:
        if not raw_bytes.lstrip().startswith(b"%PDF-"):
            raise AppError(
                message="Invalid PDF signature. Upload a genuine PDF document.",
                code="INVALID_PDF_SIGNATURE",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        source_type = "pdf"
        try:
            reader = PdfReader(io.BytesIO(raw_bytes), strict=False)
        except (PdfReadError, ValueError, OSError) as exc:
            raise AppError(
                message="Unable to parse uploaded PDF document safely.",
                code="CORRUPT_PDF_DOCUMENT",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            ) from exc

        if reader.is_encrypted:
            raise AppError(
                message="Password-protected PDFs are not supported. Upload an unencrypted PDF.",
                code="ENCRYPTED_PDF_UNSUPPORTED",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        if len(reader.pages) > MAX_PDF_PAGES:
            raise AppError(
                message=f"PDF exceeds the {MAX_PDF_PAGES}-page analysis safety cap.",
                code="PDF_TOO_MANY_PAGES",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        chunks: list[str] = []
        total_len = 0
        for page in reader.pages:
            page_text = page.extract_text() or ""
            chunks.append(page_text)
            total_len += len(page_text)
            if total_len > MAX_EXTRACTED_CHARS:
                raise AppError(
                    message="Extracted resume text exceeds the 50,000-character limit.",
                    code="RESUME_TEXT_TOO_LONG",
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
        raw_text = "\n".join(chunks)
    else:
        source_type = "txt"
        if b"\x00" in raw_bytes or any(
            raw_bytes.startswith(sig) for sig in DISALLOWED_TEXT_SIGNATURES
        ):
            raise AppError(
                message="Plain-text upload appears to contain binary or non-text content.",
                code="INVALID_TEXT_RESUME",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                raw_text = raw_bytes.decode("latin-1")
            except UnicodeDecodeError as exc:
                raise AppError(
                    message="Plain-text resume must be UTF-8 encoded text.",
                    code="INVALID_TEXT_ENCODING",
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                ) from exc

    cleaned_text = _normalize_extracted_text(raw_text)
    if len(cleaned_text) < MIN_EXTRACTED_CHARS:
        raise AppError(
            message=(
                "Insufficient readable text extracted (minimum 40 characters required). "
                "Scanned image PDFs without embedded text are not supported."
            ),
            code="RESUME_TEXT_TOO_SHORT",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    if len(cleaned_text) > MAX_EXTRACTED_CHARS:
        raise AppError(
            message="Extracted resume text exceeds the 50,000-character limit.",
            code="RESUME_TEXT_TOO_LONG",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    word_count = len([w for w in cleaned_text.split() if w])
    return ExtractedResumeText(
        source_type=source_type,
        text=cleaned_text,
        word_count=word_count,
        char_count=len(cleaned_text),
    )
