import json
from collections.abc import Generator
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import Base, get_db
from app.main import app
from app.models.document import Document
from app.schemas.analysis import AnalysisMetrics, DocumentAnalysisResult
from app.services.ocr_service import (
    OcrProcessingError,
    TesseractNotFoundError,
    resolve_tesseract_cmd,
    run_ocr_on_pdf,
)


def _make_blank_pdf_bytes(page_count: int = 2) -> bytes:
    """Create a PDF with blank (no native text) pages to simulate a scanned PDF."""
    doc = pymupdf.open()
    for _ in range(page_count):
        doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture()
def ocr_db_client(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker, Path], None, None]:
    """Provide isolated SQLite DB, uploads directory, and TestClient."""
    db_path = tmp_path / "test_ocr.db"
    upload_dir = tmp_path / "uploads"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    original_upload_dir = settings.UPLOAD_DIR
    settings.UPLOAD_DIR = str(upload_dir)
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal, upload_dir

    settings.UPLOAD_DIR = original_upload_dir
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_resolve_tesseract_cmd_invalid_path_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "TESSERACT_CMD", "C:/nonexistent/path/tesseract.exe")
    with pytest.raises(TesseractNotFoundError):
        resolve_tesseract_cmd()


def test_run_ocr_on_pdf_preserves_pages_and_confidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf_path = tmp_path / "scanned.pdf"
    pdf_path.write_bytes(_make_blank_pdf_bytes(page_count=2))

    monkeypatch.setattr(
        "app.services.ocr_service.resolve_tesseract_cmd",
        lambda: "tesseract",
    )

    page_payloads = [
        {
            "text": ["Municipal", "Procurement", "Notice"],
            "block_num": [1, 1, 1],
            "par_num": [1, 1, 1],
            "line_num": [1, 1, 1],
            "conf": ["95", "92", "90"],
        },
        {
            "text": ["Deadline", "2026-12-31"],
            "block_num": [1, 1],
            "par_num": [1, 1],
            "line_num": [1, 1],
            "conf": ["88", "91"],
        },
    ]

    with patch(
        "app.services.ocr_service.pytesseract.image_to_data",
        side_effect=page_payloads,
    ):
        result = run_ocr_on_pdf(pdf_path)

    assert result.page_count == 2
    assert len(result.pages) == 2
    assert "[Page 1]\nMunicipal Procurement Notice" in result.combined_text
    assert "[Page 2]\nDeadline 2026-12-31" in result.combined_text
    assert result.empty_pages == []
    assert result.mean_confidence is not None
    assert result.mean_confidence > 85.0


def test_run_ocr_on_pdf_rejects_all_empty_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf_path = tmp_path / "empty_scan.pdf"
    pdf_path.write_bytes(_make_blank_pdf_bytes(page_count=1))

    monkeypatch.setattr(
        "app.services.ocr_service.resolve_tesseract_cmd",
        lambda: "tesseract",
    )

    with patch(
        "app.services.ocr_service.pytesseract.image_to_data",
        return_value={"text": ["", " "], "block_num": [1, 1], "par_num": [1, 1], "line_num": [1, 1], "conf": ["-1", "-1"]},
    ):
        with pytest.raises(OcrProcessingError, match="no readable text"):
            run_ocr_on_pdf(pdf_path)


def test_run_ocr_on_pdf_timeout_reports_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf_path = tmp_path / "timeout_scan.pdf"
    pdf_path.write_bytes(_make_blank_pdf_bytes(page_count=1))

    monkeypatch.setattr(
        "app.services.ocr_service.resolve_tesseract_cmd",
        lambda: "tesseract",
    )

    with patch(
        "app.services.ocr_service.pytesseract.image_to_data",
        side_effect=RuntimeError("Tesseract process timeout"),
    ):
        with pytest.raises(OcrProcessingError, match="page 1"):
            run_ocr_on_pdf(pdf_path)


def test_scanned_pdf_upload_and_ocr_analyze_flow(
    ocr_db_client: tuple[TestClient, sessionmaker, Path],
) -> None:
    client, session_factory, _ = ocr_db_client
    scanned_bytes = _make_blank_pdf_bytes(page_count=2)

    upload_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("scanned_notice.pdf", scanned_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 201
    upload_body = upload_resp.json()
    assert upload_body["ocr_required"] is True
    assert upload_body["extraction_method"] == "ocr"
    assert upload_body["ocr_status"] == "pending"
    doc_id = upload_body["document_id"]

    from app.services.ocr_service import OcrDocumentResult, OcrPageResult

    fake_ocr = OcrDocumentResult(
        pages=[
            OcrPageResult(page_number=1, text="Page 1 scanned text", mean_confidence=91.5, is_empty=False),
            OcrPageResult(page_number=2, text="Page 2 deadline 2026-12-31", mean_confidence=89.5, is_empty=False),
        ],
        combined_text="[Page 1]\nPage 1 scanned text\n\n[Page 2]\nPage 2 deadline 2026-12-31",
        page_count=2,
        ocr_duration_ms=412.5,
        mean_confidence=90.5,
        empty_pages=[],
    )
    fake_analysis = DocumentAnalysisResult(
        plain_language_summary=["Scanned procurement notice summarized."],
    )
    fake_metrics = AnalysisMetrics(
        model_used=settings.OLLAMA_MODEL,
        processor="CPU (100%)",
        model_loading_ms=50.0,
        inference_ms=400.0,
        total_api_ms=450.0,
        input_tokens=150,
        output_tokens=90,
        chunks_processed=1,
    )

    with (
        patch("app.api.routes.documents.run_ocr_on_pdf", return_value=fake_ocr),
        patch(
            "app.api.routes.documents.analyze_document_with_metrics",
            new=AsyncMock(return_value=(fake_analysis, fake_metrics)),
        ),
    ):
        analyze_resp = client.post(f"/api/v1/documents/{doc_id}/analyze")

    assert analyze_resp.status_code == 200
    body = analyze_resp.json()
    assert body["metrics"]["extraction_method"] == "ocr"
    assert body["metrics"]["ocr_duration_ms"] == 412.5
    assert body["metrics"]["ocr_confidence"] == 90.5

    with session_factory() as db:
        doc = db.get(Document, doc_id)
        assert doc is not None
        assert doc.status == "analyzed"
        assert doc.ocr_status == "completed"
        assert doc.extraction_method == "ocr"
        assert doc.original_text == fake_ocr.combined_text
        assert doc.simplified_text is not None
