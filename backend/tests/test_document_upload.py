from collections.abc import Generator
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import Base, get_db
from app.main import app
from app.models.document import Document


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    """Create an in-memory PDF with one page per entry in pages_text."""
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[tuple[TestClient, sessionmaker], None, None]:
    """Provide an isolated SQLite database and temporary uploads directory."""
    db_path = tmp_path / "test_lawlens.db"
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

    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_upload_valid_multipage_pdf(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, session_factory = test_env
    pdf_bytes = _make_pdf_bytes(
        [
            "Section 1: Municipal Zoning Notice.",
            "Section 2: Public Hearing Schedule.",
        ]
    )

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("zoning_notice.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["filename"] == "zoning_notice.pdf"
    assert data["page_count"] == 2
    assert data["extraction_status"] == "completed"
    assert data["ocr_required"] is False
    assert isinstance(data["document_id"], int)

    with session_factory() as db:
        doc = db.get(Document, data["document_id"])
        assert doc is not None
        assert doc.original_text is not None
        assert "[Page 1]" in doc.original_text
        assert "Section 1: Municipal Zoning Notice." in doc.original_text
        assert "[Page 2]" in doc.original_text
        assert "Section 2: Public Hearing Schedule." in doc.original_text
        assert doc.file_path is not None
        assert Path(doc.file_path).exists()


def test_upload_scanned_pdf_requires_ocr(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, session_factory = test_env
    # Blank page simulates an image-only / scanned PDF with no extractable text
    scanned_pdf_bytes = _make_pdf_bytes([""])

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("scanned_contract.pdf", scanned_pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["filename"] == "scanned_contract.pdf"
    assert data["page_count"] == 1
    assert data["extraction_status"] == "ocr_required"
    assert data["ocr_required"] is True
    assert "OCR" in data["message"]

    with session_factory() as db:
        doc = db.get(Document, data["document_id"])
        assert doc is not None
        assert doc.original_text is None
        assert doc.extraction_status == "ocr_required"


def test_upload_empty_pdf_rejected(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, _ = test_env

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )

    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_upload_invalid_extension_rejected(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, _ = test_env

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("notes.txt", b"hello world", "application/pdf")},
    )

    assert response.status_code == 400
    assert ".pdf" in response.json()["detail"].lower()


def test_upload_invalid_mime_type_rejected(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, _ = test_env
    pdf_bytes = _make_pdf_bytes(["Valid PDF bytes"])

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("valid.pdf", pdf_bytes, "text/plain")},
    )

    assert response.status_code == 400
    assert "mime" in response.json()["detail"].lower()


def test_upload_corrupted_pdf_rejected(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, _ = test_env

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("corrupted.pdf", b"%PDF-not-a-real-pdf", "application/pdf")},
    )

    assert response.status_code == 400
    assert "valid pdf" in response.json()["detail"].lower()


def test_upload_oversized_pdf_rejected(
    test_env: tuple[TestClient, sessionmaker],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = test_env
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_BYTES", 50)
    pdf_bytes = _make_pdf_bytes(["This PDF is larger than 50 bytes."])

    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("large.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 413
    assert "maximum" in response.json()["detail"].lower()
