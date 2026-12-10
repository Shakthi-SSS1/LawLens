import pymupdf

from app.services.ollama_service import compute_optimal_num_ctx
from app.services.pdf_service import (
    chunk_document_by_sections,
    extract_text_from_pdf,
)


def test_repeated_headers_and_footers_stripped() -> None:
    doc = pymupdf.open()
    for i in range(1, 5):
        page = doc.new_page()
        page.insert_text(
            (72, 72),
            f"CITY MUNICIPAL CODE HEADER\nSection {i}: Unique body content for page {i}.\nCONFIDENTIAL DRAFT FOOTER",
        )
    pdf_bytes = doc.tobytes()
    doc.close()

    result = extract_text_from_pdf(pdf_bytes)
    assert result.page_count == 4
    assert result.extraction_time_ms >= 0
    assert "CITY MUNICIPAL CODE HEADER" not in result.extracted_text
    assert "CONFIDENTIAL DRAFT FOOTER" not in result.extracted_text
    assert "Unique body content for page 1." in result.extracted_text
    assert "[Page 4]" in result.extracted_text


def test_section_chunking_preserves_page_markers() -> None:
    text = (
        "[Page 1]\nSection 1: First rule.\n"
        + ("Detail A. " * 20)
        + "\n[Page 2]\nSection 2: Second rule.\n"
        + ("Detail B. " * 20)
    )
    chunks = chunk_document_by_sections(text, max_chars=220)
    assert len(chunks) >= 2
    assert chunks[0].startswith("[Page 1]")
    assert any("[Page 2]" in c for c in chunks)


def test_compute_optimal_num_ctx_scales_with_prompt() -> None:
    assert compute_optimal_num_ctx(1000) == 2048
    assert compute_optimal_num_ctx(6000) == 4096
    assert compute_optimal_num_ctx(15000) == 8192
