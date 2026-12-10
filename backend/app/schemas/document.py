from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentBase(BaseModel):
    """Shared document fields."""

    title: str
    filename: str


class DocumentResponse(DocumentBase):
    """Response schema for a stored document record."""

    id: int
    page_count: int
    file_size_bytes: int
    extraction_method: str | None = None
    extraction_status: str
    ocr_status: str = "not_required"
    ocr_duration_ms: float | None = None
    ocr_confidence: float | None = None
    status: str
    error_message: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentUploadResponse(BaseModel):
    """Response schema returned after uploading and extracting a PDF document."""

    document_id: int
    filename: str
    page_count: int
    extraction_method: str | None = None
    extraction_status: str
    ocr_status: str = "not_required"
    ocr_required: bool
    message: str
