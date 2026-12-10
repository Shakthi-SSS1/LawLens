import json
from unittest.mock import AsyncMock, patch

import httpx
import pymupdf
from fastapi.testclient import TestClient

from app.main import app
from app.services.comparison_service import (
    compute_textual_diffs,
    normalize_extracted_text,
)

client = TestClient(app)


def _make_pdf_bytes(pages: list[str]) -> bytes:
    """Create an in-memory PDF with one page per string in pages."""
    doc = pymupdf.open()
    for content in pages:
        page = doc.new_page()
        if content:
            page.insert_text((72, 72), content)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_normalize_and_diff_identifies_added_removed_modified() -> None:
    old_raw = "[Page 1]\nSection 1:   General   Rules\nSection 2:   Legacy   Fax   Option\n\n[Page 2]\nNotify within 72 hours."
    new_raw = "[Page 1]\nSection 1: General Rules\n\n[Page 2]\nNotify within 24 hours.\nSection 3: Annual Audit Required."

    old_lines = normalize_extracted_text(old_raw)
    new_lines = normalize_extracted_text(new_raw)
    hunks = compute_textual_diffs(old_lines, new_lines)

    change_types = [h.change_type for h in hunks]
    assert "removed" in change_types
    assert "modified" in change_types
    assert "added" in change_types

    removed = next(h for h in hunks if h.change_type == "removed")
    assert removed.old_page_reference == "Page 1"
    assert "Legacy Fax Option" in (removed.old_text or "")

    modified = next(h for h in hunks if h.change_type == "modified")
    assert modified.old_page_reference == "Page 2"
    assert modified.new_page_reference == "Page 2"


def test_compare_two_pdf_versions_endpoint() -> None:
    old_pdf = _make_pdf_bytes(
        [
            "Section 1: Standard Compliance Terms.\nSection 2: Fax submissions are permitted.",
            "Section 3: Notify within 72 hours of a security incident.",
        ]
    )
    new_pdf = _make_pdf_bytes(
        [
            "Section 1: Standard Compliance Terms.",
            "Section 3: Notify within 24 hours of a security incident.\nSection 4: Submit annual SOC 2 attestation.",
        ]
    )

    llm_payload = {
        "meaningful_regulatory_changes": [
            {
                "diff_id": "diff-2",
                "topic": "Incident Notification Window",
                "change_type": "modified",
                "practical_meaning": "Reduces incident reporting window from 72 hours to 24 hours.",
                "supporting_evidence": "Old: 'Notify within 72 hours' -> New: 'Notify within 24 hours'",
                "old_page_reference": "Page 2",
                "new_page_reference": "Page 2",
            }
        ],
        "indeterminate_changes": [
            {
                "diff_id": "diff-1",
                "description": "Removal of Section 2 fax submission line.",
                "reason_indeterminate": "Whether alternative electronic portals are mandated elsewhere is not shown in this excerpt.",
                "old_page_reference": "Page 1",
                "new_page_reference": "Not applicable",
            }
        ],
    }

    mock_response = httpx.Response(
        status_code=200,
        json={"message": {"content": json.dumps(llm_payload)}},
        request=httpx.Request("POST", "http://localhost:11434/api/chat"),
    )

    with patch("app.services.comparison_service.httpx.AsyncClient") as mock_client_cls:
        mock_instance = AsyncMock()
        mock_instance.post.return_value = mock_response
        mock_client_cls.return_value.__aenter__.return_value = mock_instance

        response = client.post(
            "/api/v1/documents/compare",
            files={
                "old_file": ("reg_v1.pdf", old_pdf, "application/pdf"),
                "new_file": ("reg_v2.pdf", new_pdf, "application/pdf"),
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["old_filename"] == "reg_v1.pdf"
    assert body["new_filename"] == "reg_v2.pdf"
    assert body["old_page_count"] == 2
    assert body["new_page_count"] == 2
    assert body["summary"]["total_hunks"] >= 2
    assert len(body["textual_differences"]) == body["summary"]["total_hunks"]
    assert body["meaningful_regulatory_changes"][0]["diff_id"] == "diff-2"
    assert body["indeterminate_changes"][0]["diff_id"] == "diff-1"


def test_compare_identical_pdfs_returns_zero_diffs() -> None:
    pdf_bytes = _make_pdf_bytes(["Section 1: Identical regulatory clause."])

    response = client.post(
        "/api/v1/documents/compare",
        files={
            "old_file": ("same_v1.pdf", pdf_bytes, "application/pdf"),
            "new_file": ("same_v2.pdf", pdf_bytes, "application/pdf"),
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["total_hunks"] == 0
    assert body["textual_differences"] == []
    assert body["meaningful_regulatory_changes"] == []
    assert body["indeterminate_changes"] == []


def test_compare_rejects_scanned_pdf() -> None:
    valid_pdf = _make_pdf_bytes(["Section 1: Valid text."])
    scanned_pdf = _make_pdf_bytes([""])

    response = client.post(
        "/api/v1/documents/compare",
        files={
            "old_file": ("valid.pdf", valid_pdf, "application/pdf"),
            "new_file": ("scanned.pdf", scanned_pdf, "application/pdf"),
        },
    )

    assert response.status_code == 400
    assert "ocr" in response.json()["detail"].lower()
