import logging
import re
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image, ImageEnhance, ImageOps
from pytesseract import Output, TesseractError, TesseractNotFoundError as PytesseractNotFoundError

from app.core.config import settings

logger = logging.getLogger(__name__)

_COMMON_WINDOWS_TESSERACT_PATHS = (
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
)


class OcrError(Exception):
    """Base exception for OCR processing failures."""


class TesseractNotFoundError(OcrError):
    """Raised when Tesseract OCR is not installed or the configured executable path is invalid."""


class OcrProcessingError(OcrError):
    """Raised when a scanned PDF cannot be rendered or OCR fails/produces no readable text."""


@dataclass(frozen=True)
class OcrPageResult:
    """OCR result for a single rendered PDF page."""

    page_number: int
    text: str
    mean_confidence: float | None
    is_empty: bool


@dataclass(frozen=True)
class OcrDocumentResult:
    """Combined OCR result across all pages of a scanned PDF."""

    pages: list[OcrPageResult]
    combined_text: str
    page_count: int
    ocr_duration_ms: float
    mean_confidence: float | None
    empty_pages: list[int]

    def to_pages_payload(self) -> dict[str, list[dict[str, object]]]:
        """Return structured per-page representation."""
        return {
            "pages": [
                {"page_number": page.page_number, "text": page.text}
                for page in self.pages
            ]
        }


def resolve_tesseract_cmd() -> str:
    """Resolve and validate the Tesseract executable path."""
    configured = (settings.TESSERACT_CMD or "").strip()
    if configured:
        candidate = Path(configured)
        if not candidate.is_file():
            raise TesseractNotFoundError(
                f"Configured TESSERACT_CMD path does not exist: '{configured}'."
            )
        return str(candidate)

    in_path = shutil.which("tesseract")
    if in_path:
        return in_path

    for default_path in _COMMON_WINDOWS_TESSERACT_PATHS:
        if default_path.is_file():
            return str(default_path)

    raise TesseractNotFoundError(
        "Tesseract OCR is not installed or not found in PATH. "
        "Install Tesseract OCR or set TESSERACT_CMD in backend/.env."
    )


def _preprocess_page_image(image: Image.Image) -> Image.Image:
    """Convert rendered page image to grayscale and enhance contrast for OCR."""
    grayscale = ImageOps.grayscale(image)
    autocontrast = ImageOps.autocontrast(grayscale, cutoff=1)
    enhanced = ImageEnhance.Contrast(autocontrast).enhance(1.5)
    if autocontrast is not grayscale:
        autocontrast.close()
    grayscale.close()
    return enhanced


def _reconstruct_text_and_confidence(ocr_data: dict[str, list]) -> tuple[str, float | None]:
    """Reconstruct line-ordered text and mean word confidence from pytesseract image_to_data."""
    n_boxes = len(ocr_data.get("text", []))
    lines_map: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []

    for i in range(n_boxes):
        word = (ocr_data["text"][i] or "").strip()
        if not word:
            continue

        key = (
            int(ocr_data["block_num"][i]),
            int(ocr_data["par_num"][i]),
            int(ocr_data["line_num"][i]),
        )
        lines_map.setdefault(key, []).append(word)

        raw_conf = ocr_data["conf"][i]
        try:
            conf_val = float(raw_conf)
            if conf_val >= 0:
                confidences.append(conf_val)
        except (TypeError, ValueError):
            pass

    reconstructed_lines: list[str] = []
    for key in sorted(lines_map.keys()):
        line_text = re.sub(r"[ \t]+", " ", " ".join(lines_map[key])).strip()
        if line_text:
            reconstructed_lines.append(line_text)

    combined = "\n".join(reconstructed_lines).strip()
    mean_conf = round(sum(confidences) / len(confidences), 2) if confidences else None
    return combined, mean_conf


def _has_meaningful_text(text: str) -> bool:
    """Return True if extracted OCR text contains meaningful alphanumeric content."""
    return bool(re.search(r"[A-Za-z0-9]{2,}", text))


def run_ocr_on_pdf(
    pdf_path: Path,
    dpi: int | None = None,
    language: str | None = None,
    timeout_seconds: float | None = None,
    progress_callback: Callable[[str, str], None] | None = None,
) -> OcrDocumentResult:
    """Render each PDF page sequentially at 250-300 DPI and extract text with Tesseract OCR."""
    if not pdf_path.is_file():
        raise OcrProcessingError(f"PDF file not found on disk: '{pdf_path}'.")

    tesseract_cmd = resolve_tesseract_cmd()
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    effective_dpi = max(200, min(dpi or settings.OCR_DPI, 300))
    effective_lang = language or settings.OCR_LANGUAGE
    effective_timeout = timeout_seconds or settings.OCR_TIMEOUT_SECONDS
    ocr_config = "--oem 3 --psm 3"

    start_time = time.perf_counter()

    try:
        doc = pymupdf.open(str(pdf_path))
    except Exception as exc:
        raise OcrProcessingError(f"Failed to open PDF for OCR: {exc}") from exc

    try:
        if doc.needs_pass:
            raise OcrProcessingError("Password-protected PDFs are not supported for OCR.")
        page_count = doc.page_count
        if page_count == 0:
            raise OcrProcessingError("The PDF contains no pages to OCR.")

        pages: list[OcrPageResult] = []
        empty_pages: list[int] = []
        page_confidences: list[float] = []

        for page_index in range(page_count):
            page_num = page_index + 1
            if progress_callback:
                progress_callback(
                    "rendering_pages",
                    f"Rendering PDF page {page_num} of {page_count} at {effective_dpi} DPI...",
                )

            pix = None
            raw_img = None
            processed_img = None
            try:
                page = doc.load_page(page_index)
                pix = page.get_pixmap(dpi=effective_dpi, colorspace=pymupdf.csRGB, alpha=False)
                raw_img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            except Exception as exc:
                raise OcrProcessingError(
                    f"Failed to render page {page_num} for OCR: {exc}"
                ) from exc
            finally:
                if pix is not None:
                    del pix

            try:
                processed_img = _preprocess_page_image(raw_img)
            finally:
                if raw_img is not None:
                    raw_img.close()
                    del raw_img

            if progress_callback:
                progress_callback(
                    "ocr_extracting",
                    f"Extracting text using OCR (page {page_num} of {page_count})...",
                )

            try:
                ocr_data = pytesseract.image_to_data(
                    processed_img,
                    lang=effective_lang,
                    config=ocr_config,
                    output_type=Output.DICT,
                    timeout=effective_timeout,
                )
            except PytesseractNotFoundError as exc:
                raise TesseractNotFoundError(
                    "Tesseract executable could not be invoked. Verify installation and TESSERACT_CMD."
                ) from exc
            except RuntimeError as exc:
                raise OcrProcessingError(
                    f"OCR timed out on page {page_num} after {effective_timeout:.0f}s."
                ) from exc
            except TesseractError as exc:
                raise OcrProcessingError(
                    f"Tesseract OCR failed on page {page_num}: {exc}"
                ) from exc
            except Exception as exc:
                raise OcrProcessingError(
                    f"Unexpected OCR failure on page {page_num}: {exc}"
                ) from exc
            finally:
                if processed_img is not None:
                    processed_img.close()
                    del processed_img

            page_text, mean_conf = _reconstruct_text_and_confidence(ocr_data)
            is_empty = not _has_meaningful_text(page_text)
            if is_empty:
                empty_pages.append(page_num)
                logger.warning("OCR detected empty/unreadable page %d in '%s'", page_num, pdf_path.name)
            elif mean_conf is not None:
                page_confidences.append(mean_conf)

            pages.append(
                OcrPageResult(
                    page_number=page_num,
                    text=page_text,
                    mean_confidence=mean_conf,
                    is_empty=is_empty,
                )
            )

        non_empty_sections = [
            f"[Page {page.page_number}]\n{page.text}"
            for page in pages
            if not page.is_empty
        ]

        if not non_empty_sections:
            raise OcrProcessingError(
                "OCR completed, but no readable text was detected on any page. "
                "Please upload a clearer scan."
            )

        combined_text = "\n\n".join(non_empty_sections)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
        overall_conf = (
            round(sum(page_confidences) / len(page_confidences), 2)
            if page_confidences
            else None
        )

        logger.info(
            "OCR completed for '%s' in %.2fms | pages=%d | empty_pages=%s | mean_conf=%s | chars=%d",
            pdf_path.name,
            elapsed_ms,
            page_count,
            empty_pages,
            overall_conf,
            len(combined_text),
        )

        return OcrDocumentResult(
            pages=pages,
            combined_text=combined_text,
            page_count=page_count,
            ocr_duration_ms=elapsed_ms,
            mean_confidence=overall_conf,
            empty_pages=empty_pages,
        )
    finally:
        doc.close()
