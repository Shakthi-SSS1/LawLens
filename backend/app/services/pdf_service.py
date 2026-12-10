import logging
import re
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import pymupdf

logger = logging.getLogger(__name__)

ALLOWED_MIME_TYPES = {"application/pdf", "application/x-pdf"}
_SECTION_BOUNDARY_RE = re.compile(r"^(?:Section|SECTION|Article|ARTICLE|\d+\.)\s+")


class PdfProcessingError(Exception):
    """Base exception for PDF validation and extraction failures."""


class InvalidFileTypeError(PdfProcessingError):
    """Raised when the uploaded file is not a PDF by extension or MIME type."""


class EmptyFileError(PdfProcessingError):
    """Raised when the uploaded file has zero bytes."""


class FileTooLargeError(PdfProcessingError):
    """Raised when the uploaded file exceeds the configured size limit."""


class InvalidPdfError(PdfProcessingError):
    """Raised when a PDF is corrupted, unreadable, encrypted, or has no pages."""


@dataclass(frozen=True)
class PdfExtractionResult:
    """Result of validating and extracting text from a PDF document."""

    page_count: int
    extracted_text: str
    ocr_required: bool
    extraction_status: str
    extraction_time_ms: float = 0.0


@dataclass(frozen=True)
class ProcessedPdfUpload:
    """Combined result of PDF extraction and storage."""

    original_filename: str
    stored_filename: str
    file_path: Path
    file_size_bytes: int
    extraction: PdfExtractionResult


def _clean_page_lines(raw_text: str) -> list[str]:
    """Normalize horizontal whitespace and drop blank lines within a page."""
    cleaned: list[str] = []
    for line in raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        collapsed = re.sub(r"[ \t]+", " ", line).strip()
        if collapsed:
            cleaned.append(collapsed)
    return cleaned


def _strip_repeated_headers_footers(pages_lines: list[list[str]]) -> list[list[str]]:
    """Remove identical header/footer lines repeated across >= 60% of pages (3+ pages)."""
    if len(pages_lines) < 3:
        return pages_lines

    threshold = max(2, int(len(pages_lines) * 0.6))
    top_counts = Counter(lines[0] for lines in pages_lines if lines)
    bottom_counts = Counter(lines[-1] for lines in pages_lines if len(lines) > 1)

    repeated_tops = {line for line, count in top_counts.items() if count >= threshold}
    repeated_bottoms = {line for line, count in bottom_counts.items() if count >= threshold}

    if not repeated_tops and not repeated_bottoms:
        return pages_lines

    result: list[list[str]] = []
    for lines in pages_lines:
        filtered = list(lines)
        if filtered and filtered[0] in repeated_tops:
            filtered = filtered[1:]
        if filtered and filtered[-1] in repeated_bottoms:
            filtered = filtered[:-1]
        result.append(filtered)
    return result


def chunk_document_by_sections(extracted_text: str, max_chars: int = 6000) -> list[str]:
    """Split long page-marked text into chunks at [Page N] or Section boundaries."""
    if len(extracted_text) <= max_chars:
        return [extracted_text]

    chunks: list[str] = []
    current_lines: list[str] = []
    current_len = 0
    active_page_marker = "[Page 1]"

    for line in extracted_text.split("\n"):
        if line.startswith("[Page ") and line.endswith("]"):
            active_page_marker = line

        is_boundary = (
            line.startswith("[Page ") and line.endswith("]")
        ) or bool(_SECTION_BOUNDARY_RE.match(line))

        if current_len + len(line) + 1 > max_chars and current_lines and is_boundary:
            chunks.append("\n".join(current_lines).strip())
            current_lines = [active_page_marker] if not line.startswith("[Page ") else []
            current_len = sum(len(x) + 1 for x in current_lines)

        current_lines.append(line)
        current_len += len(line) + 1

        if current_len >= max_chars and not is_boundary:
            chunks.append("\n".join(current_lines).strip())
            current_lines = [active_page_marker]
            current_len = len(active_page_marker) + 1

    if current_lines and not (len(current_lines) == 1 and current_lines[0] == active_page_marker):
        chunks.append("\n".join(current_lines).strip())

    return chunks or [extracted_text]


def validate_pdf_upload(
    filename: str | None,
    content_type: str | None,
    file_size: int,
    max_size_bytes: int,
) -> str:
    """Validate PDF filename extension, MIME type, and byte size."""
    safe_name = Path(filename or "").name.strip()
    if not safe_name or not safe_name.lower().endswith(".pdf"):
        raise InvalidFileTypeError("Only files with a .pdf extension are accepted.")

    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    if normalized_mime not in ALLOWED_MIME_TYPES:
        raise InvalidFileTypeError(
            f"Unsupported MIME type '{content_type}'. Expected application/pdf."
        )

    if file_size == 0:
        raise EmptyFileError("Uploaded PDF file is empty.")

    if file_size > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise FileTooLargeError(
            f"Uploaded file exceeds the maximum allowed size of {max_mb:.1f} MB."
        )

    return safe_name


def extract_text_from_pdf(file_bytes: bytes) -> PdfExtractionResult:
    """Extract, clean, and page-tag text from every page of a PDF."""
    if not file_bytes:
        raise EmptyFileError("Uploaded PDF file is empty.")

    start_time = time.perf_counter()
    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise InvalidPdfError("The uploaded file is not a valid PDF document.") from exc

    try:
        if doc.needs_pass:
            raise InvalidPdfError("Password-protected PDFs are not supported.")

        page_count = doc.page_count
        if page_count == 0:
            raise InvalidPdfError("The uploaded PDF contains no pages.")

        raw_pages_lines = [
            _clean_page_lines(page.get_text("text")) for page in doc
        ]
        cleaned_pages_lines = _strip_repeated_headers_footers(raw_pages_lines)

        has_text = any(bool(lines) for lines in cleaned_pages_lines)
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        if not has_text:
            logger.info(
                "PDF extraction completed in %.2fms (%d pages, OCR required)",
                elapsed_ms,
                page_count,
            )
            return PdfExtractionResult(
                page_count=page_count,
                extracted_text="",
                ocr_required=True,
                extraction_status="ocr_required",
                extraction_time_ms=round(elapsed_ms, 2),
            )

        page_sections = [
            f"[Page {page_num}]\n" + "\n".join(lines)
            for page_num, lines in enumerate(cleaned_pages_lines, start=1)
        ]
        extracted_text = "\n\n".join(page_sections)
        logger.info(
            "PDF extraction completed in %.2fms (%d pages, %d chars)",
            elapsed_ms,
            page_count,
            len(extracted_text),
        )

        return PdfExtractionResult(
            page_count=page_count,
            extracted_text=extracted_text,
            ocr_required=False,
            extraction_status="completed",
            extraction_time_ms=round(elapsed_ms, 2),
        )
    finally:
        doc.close()


def save_uploaded_pdf(
    file_bytes: bytes,
    safe_filename: str,
    upload_dir: Path,
) -> tuple[str, Path]:
    """Persist validated PDF bytes to the backend uploads directory."""
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid4().hex}_{safe_filename}"
    destination = upload_dir / stored_filename
    destination.write_bytes(file_bytes)
    return stored_filename, destination


def process_uploaded_pdf(
    file_bytes: bytes,
    filename: str | None,
    content_type: str | None,
    upload_dir: Path,
    max_size_bytes: int,
) -> ProcessedPdfUpload:
    """Validate, extract text, and store an uploaded PDF document."""
    file_size = len(file_bytes)
    safe_filename = validate_pdf_upload(
        filename=filename,
        content_type=content_type,
        file_size=file_size,
        max_size_bytes=max_size_bytes,
    )
    extraction = extract_text_from_pdf(file_bytes)
    stored_filename, saved_path = save_uploaded_pdf(
        file_bytes=file_bytes,
        safe_filename=safe_filename,
        upload_dir=upload_dir,
    )
    return ProcessedPdfUpload(
        original_filename=safe_filename,
        stored_filename=stored_filename,
        file_path=saved_path,
        file_size_bytes=file_size,
        extraction=extraction,
    )
