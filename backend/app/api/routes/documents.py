import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.document import Document
from app.schemas.analysis import (
    AnalysisMetrics,
    DocumentAnalysisResponse,
    DocumentAnalysisResult,
)
from app.schemas.comparison import DocumentComparisonResponse
from app.schemas.document import DocumentResponse, DocumentUploadResponse
from app.services.comparison_service import compare_pdf_documents
from app.services.ocr_service import (
    OcrDocumentResult,
    OcrError,
    OcrProcessingError,
    TesseractNotFoundError,
    run_ocr_on_pdf,
)
from app.services.ollama_service import (
    OllamaConnectionError,
    OllamaResponseValidationError,
    OllamaServiceError,
    OllamaTimeoutError,
    analyze_document_with_metrics,
    stream_analyze_document_text,
)
from app.services.pdf_service import (
    EmptyFileError,
    FileTooLargeError,
    InvalidFileTypeError,
    InvalidPdfError,
    process_uploaded_pdf,
)

router = APIRouter(prefix="/documents", tags=["Documents"])


def _needs_ocr(document: Document) -> bool:
    """Return True when the document requires OCR before AI analysis."""
    return (
        document.extraction_status == "ocr_required"
        or (document.extraction_method == "ocr" and not document.original_text)
    )


def _apply_ocr_success(document: Document, ocr_result: OcrDocumentResult) -> None:
    """Persist successful OCR extraction fields on a Document ORM record."""
    document.original_text = ocr_result.combined_text
    document.extraction_method = "ocr"
    document.extraction_status = "completed"
    document.ocr_status = "completed"
    document.ocr_duration_ms = ocr_result.ocr_duration_ms
    document.ocr_confidence = ocr_result.mean_confidence
    document.status = "extracted"
    document.error_message = None


def _attach_ocr_metrics(document: Document, metrics: AnalysisMetrics) -> AnalysisMetrics:
    """Attach document extraction/OCR telemetry to AnalysisMetrics."""
    return metrics.model_copy(
        update={
            "extraction_method": document.extraction_method or "native_text",
            "ocr_duration_ms": document.ocr_duration_ms or 0.0,
            "ocr_confidence": document.ocr_confidence,
        }
    )


@router.get("", response_model=list[DocumentResponse])
def list_documents(db: Session = Depends(get_db)) -> list[Document]:
    """List stored documents ordered by most recent upload."""
    return db.query(Document).order_by(Document.created_at.desc()).all()


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DocumentUploadResponse:
    """Upload a PDF file, validate it, extract page-numbered text, and store metadata."""
    file_bytes = await file.read()

    try:
        processed = process_uploaded_pdf(
            file_bytes=file_bytes,
            filename=file.filename,
            content_type=file.content_type,
            upload_dir=Path(settings.UPLOAD_DIR),
            max_size_bytes=settings.MAX_UPLOAD_SIZE_BYTES,
        )
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except (EmptyFileError, InvalidFileTypeError, InvalidPdfError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    extraction = processed.extraction
    extraction_method = "ocr" if extraction.ocr_required else "native_text"
    ocr_status = "pending" if extraction.ocr_required else "not_required"

    document = Document(
        title=Path(processed.original_filename).stem,
        filename=processed.original_filename,
        stored_filename=processed.stored_filename,
        file_path=str(processed.file_path),
        file_size_bytes=processed.file_size_bytes,
        page_count=extraction.page_count,
        original_text=extraction.extracted_text or None,
        extraction_method=extraction_method,
        extraction_status=extraction.extraction_status,
        ocr_status=ocr_status,
        status="ocr_required" if extraction.ocr_required else "extracted",
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    message = (
        "Scanned PDF detected. OCR extraction will be performed before AI analysis."
        if extraction.ocr_required
        else "PDF uploaded and text extracted successfully."
    )

    return DocumentUploadResponse(
        document_id=document.id,
        filename=document.filename,
        page_count=document.page_count,
        extraction_method=document.extraction_method,
        extraction_status=document.extraction_status,
        ocr_status=document.ocr_status,
        ocr_required=extraction.ocr_required,
        message=message,
    )


@router.post(
    "/{document_id}/analyze",
    response_model=DocumentAnalysisResponse,
)
async def analyze_document(
    document_id: int,
    db: Session = Depends(get_db),
) -> DocumentAnalysisResponse:
    """Analyze a document using OCR (when scanned) and local Ollama."""
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found.",
        )

    if _needs_ocr(document):
        if not document.file_path:
            document.status = "failed"
            document.ocr_status = "failed"
            document.error_message = "Original PDF file path is missing for OCR processing."
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=document.error_message,
            )

        document.status = "ocr_processing"
        document.ocr_status = "processing"
        document.error_message = None
        db.commit()

        try:
            ocr_result = await asyncio.to_thread(run_ocr_on_pdf, Path(document.file_path))
        except TesseractNotFoundError as exc:
            document.status = "failed"
            document.ocr_status = "failed"
            document.error_message = str(exc)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except OcrProcessingError as exc:
            document.status = "failed"
            document.ocr_status = "failed"
            document.error_message = str(exc)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        _apply_ocr_success(document, ocr_result)
        db.commit()

    if not document.original_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Document has no extractable text and cannot be analyzed.",
        )

    document.status = "analyzing"
    document.error_message = None
    db.commit()

    try:
        analysis, raw_metrics = await analyze_document_with_metrics(
            document_text=document.original_text,
            filename=document.filename,
        )
    except OllamaTimeoutError as exc:
        document.status = "failed"
        document.error_message = str(exc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except OllamaConnectionError as exc:
        document.status = "failed"
        document.error_message = str(exc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (OllamaResponseValidationError, OllamaServiceError) as exc:
        document.status = "failed"
        document.error_message = str(exc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    metrics = _attach_ocr_metrics(document, raw_metrics)
    document.simplified_text = analysis.model_dump_json()
    document.status = "analyzed"
    document.error_message = None
    db.commit()

    return DocumentAnalysisResponse(
        document_id=document.id,
        filename=document.filename,
        model_used=metrics.model_used,
        analysis=analysis,
        metrics=metrics,
    )


@router.post("/{document_id}/analyze/stream")
async def stream_analyze_document(
    document_id: int,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream OCR + AI analysis progress and tokens via SSE, persisting only validated JSON."""
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found.",
        )

    requires_ocr = _needs_ocr(document)
    if requires_ocr and not document.file_path:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Original PDF file path is missing for OCR processing.",
        )

    if not requires_ocr and not document.original_text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Document has no extractable text and cannot be analyzed.",
        )

    async def event_generator():
        try:
            if requires_ocr:
                document.status = "ocr_processing"
                document.ocr_status = "processing"
                document.error_message = None
                db.commit()

                loop = asyncio.get_running_loop()
                progress_queue: asyncio.Queue[tuple[str, str] | None] = asyncio.Queue()

                def on_progress(stage: str, msg: str) -> None:
                    loop.call_soon_threadsafe(progress_queue.put_nowait, (stage, msg))

                def run_ocr_task() -> OcrDocumentResult:
                    try:
                        return run_ocr_on_pdf(
                            Path(document.file_path),  # type: ignore[arg-type]
                            progress_callback=on_progress,
                        )
                    finally:
                        loop.call_soon_threadsafe(progress_queue.put_nowait, None)

                ocr_future = asyncio.create_task(asyncio.to_thread(run_ocr_task))
                while True:
                    item = await progress_queue.get()
                    if item is None:
                        break
                    stage, msg = item
                    yield f"event: status\ndata: {json.dumps({'stage': stage, 'message': msg})}\n\n"

                ocr_result = await ocr_future
                _apply_ocr_success(document, ocr_result)
                db.commit()

            yield f"event: status\ndata: {json.dumps({'stage': 'preparing_content', 'message': 'Preparing extracted content...'})}\n\n"

            extracted_text = document.original_text or ""
            filename = document.filename

            document.status = "analyzing"
            document.error_message = None
            db.commit()

            async for item in stream_analyze_document_text(
                document_text=extracted_text,
                filename=filename,
            ):
                if item["event"] == "validated":
                    yield f"event: status\ndata: {json.dumps({'stage': 'saving_results', 'message': 'Saving results...'})}\n\n"

                    validated_analysis = DocumentAnalysisResult.model_validate(
                        item["data"]["analysis"]
                    )
                    raw_metrics = AnalysisMetrics.model_validate(item["data"]["metrics"])
                    metrics = _attach_ocr_metrics(document, raw_metrics)

                    document.simplified_text = validated_analysis.model_dump_json()
                    document.status = "analyzed"
                    document.error_message = None
                    db.commit()

                    complete_payload = DocumentAnalysisResponse(
                        document_id=document.id,
                        filename=document.filename,
                        model_used=metrics.model_used,
                        analysis=validated_analysis,
                        metrics=metrics,
                    ).model_dump()
                    yield f"event: complete\ndata: {json.dumps(complete_payload)}\n\n"
                else:
                    yield f"event: {item['event']}\ndata: {json.dumps(item['data'])}\n\n"
        except OcrError as exc:
            document.status = "failed"
            document.ocr_status = "failed"
            document.error_message = str(exc)
            db.commit()
            yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"
        except (
            OllamaTimeoutError,
            OllamaConnectionError,
            OllamaResponseValidationError,
            OllamaServiceError,
        ) as exc:
            document.status = "failed"
            document.error_message = str(exc)
            db.commit()
            yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@router.get(
    "/{document_id}/analysis",
    response_model=DocumentAnalysisResponse,
)
def get_document_analysis(
    document_id: int,
    db: Session = Depends(get_db),
) -> DocumentAnalysisResponse:
    """Retrieve a previously stored AI analysis for a document."""
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found.",
        )

    if not document.simplified_text:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} has not been analyzed yet.",
        )

    analysis = DocumentAnalysisResult.model_validate_json(document.simplified_text)
    return DocumentAnalysisResponse(
        document_id=document.id,
        filename=document.filename,
        model_used=settings.OLLAMA_MODEL,
        analysis=analysis,
    )


@router.post(
    "/compare",
    response_model=DocumentComparisonResponse,
)
async def compare_documents(
    old_file: UploadFile = File(...),
    new_file: UploadFile = File(...),
) -> DocumentComparisonResponse:
    """Compare old and new PDF regulation versions using difflib and Ollama."""
    old_bytes = await old_file.read()
    new_bytes = await new_file.read()

    try:
        return await compare_pdf_documents(
            old_bytes=old_bytes,
            old_filename=old_file.filename,
            old_content_type=old_file.content_type,
            new_bytes=new_bytes,
            new_filename=new_file.filename,
            new_content_type=new_file.content_type,
            max_size_bytes=settings.MAX_UPLOAD_SIZE_BYTES,
        )
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except (EmptyFileError, InvalidFileTypeError, InvalidPdfError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except OllamaTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except OllamaConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except (OllamaResponseValidationError, OllamaServiceError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
