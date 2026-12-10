import json
import logging
import time
from collections.abc import AsyncGenerator
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.analysis import AnalysisMetrics, DocumentAnalysisResult
from app.services.analysis_prompt import SYSTEM_PROMPT, build_analysis_user_prompt
from app.services.pdf_service import chunk_document_by_sections

logger = logging.getLogger(__name__)


class OllamaServiceError(Exception):
    """Base exception for Ollama communication or response errors."""


class OllamaConnectionError(OllamaServiceError):
    """Raised when the Ollama server cannot be reached."""


class OllamaTimeoutError(OllamaServiceError):
    """Raised when an Ollama request exceeds the configured timeout."""


class OllamaResponseValidationError(OllamaServiceError):
    """Raised when the Ollama response is not valid JSON or fails schema validation."""


def compute_optimal_num_ctx(prompt_chars: int) -> int:
    """Choose the smallest context window tier that fits the prompt and output budget."""
    estimated_input_tokens = int(prompt_chars / 3.2) + 250
    required_tokens = estimated_input_tokens + settings.OLLAMA_MAX_OUTPUT_TOKENS
    for tier in (2048, 4096, 8192, 16384):
        if required_tokens <= tier and tier <= settings.OLLAMA_MAX_CTX:
            return tier
    return settings.OLLAMA_MAX_CTX


async def check_ollama_status() -> str:
    """Check whether the local Ollama server is reachable."""
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags")
            if response.status_code == 200:
                return "connected"
            return f"unhealthy (status {response.status_code})"
    except httpx.HTTPError:
        return "unreachable"


async def get_running_model_processor(model_name: str) -> str:
    """Query Ollama /api/ps to determine whether inference uses GPU or CPU."""
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/ps")
            if response.status_code != 200:
                return "unknown"
            for model in response.json().get("models", []):
                if model.get("name") == model_name or model.get("model") == model_name:
                    size_vram = model.get("size_vram", 0)
                    size_total = model.get("size", 0)
                    if size_vram and size_total and size_vram >= size_total:
                        return "GPU (100%)"
                    if size_vram and size_vram > 0:
                        return "GPU+CPU (hybrid)"
                    return "CPU (100%)"
    except httpx.HTTPError:
        return "unknown"
    return "unknown"


def _strip_markdown_fences(raw_text: str) -> str:
    """Remove optional markdown code fences around JSON output."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def parse_and_validate_analysis(raw_content: str) -> DocumentAnalysisResult:
    """Parse raw model text into a validated DocumentAnalysisResult."""
    cleaned = _strip_markdown_fences(raw_content)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Failed to decode JSON from Ollama response: %s", exc)
        raise OllamaResponseValidationError(
            "AI model returned invalid JSON output."
        ) from exc

    try:
        return DocumentAnalysisResult.model_validate(payload)
    except ValidationError as exc:
        logger.error("Ollama JSON failed Pydantic validation: %s", exc)
        raise OllamaResponseValidationError(
            f"AI model output failed schema validation: {exc.errors()[0]['msg']}"
        ) from exc


def _merge_chunk_results(results: list[DocumentAnalysisResult]) -> DocumentAnalysisResult:
    """Merge structured results from multiple document chunks without extra LLM calls."""
    if len(results) == 1:
        return results[0]

    merged_summary: list[str] = []
    seen_summary: set[str] = set()
    for res in results:
        for line in res.plain_language_summary:
            if line not in seen_summary:
                seen_summary.add(line)
                merged_summary.append(line)

    return DocumentAnalysisResult(
        plain_language_summary=merged_summary[:5],
        legal_terminology=[item for r in results for item in r.legal_terminology],
        affected_parties=[item for r in results for item in r.affected_parties],
        mandatory_actions=[item for r in results for item in r.mandatory_actions],
        deadlines_and_dates=[item for r in results for item in r.deadlines_and_dates],
        conditions_and_exceptions=[item for r in results for item in r.conditions_and_exceptions],
        source_references=[item for r in results for item in r.source_references],
        ambiguous_or_incomplete=[item for r in results for item in r.ambiguous_or_incomplete],
        disclaimer=results[0].disclaimer,
    )


def _build_chat_payload(
    model_name: str,
    user_prompt: str,
    stream: bool,
) -> dict[str, Any]:
    """Build optimized Ollama /api/chat request payload."""
    num_ctx = compute_optimal_num_ctx(len(SYSTEM_PROMPT) + len(user_prompt))
    return {
        "model": model_name,
        "stream": stream,
        "format": "json",
        "keep_alive": settings.OLLAMA_KEEP_ALIVE,
        "options": {
            "temperature": settings.OLLAMA_TEMPERATURE,
            "num_predict": settings.OLLAMA_MAX_OUTPUT_TOKENS,
            "num_ctx": num_ctx,
        },
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }


async def _invoke_single_chunk(
    chunk_text: str,
    filename: str,
    model_name: str,
) -> tuple[DocumentAnalysisResult, dict[str, float | int]]:
    """Run non-streaming Ollama /api/chat for one chunk and extract telemetry."""
    chat_url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"
    user_prompt = build_analysis_user_prompt(document_text=chunk_text, filename=filename)
    request_body = _build_chat_payload(model_name=model_name, user_prompt=user_prompt, stream=False)

    start_time = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
            response = await client.post(chat_url, json=request_body)
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        elapsed = time.monotonic() - start_time
        logger.error("Ollama request timed out after %.2fs for '%s'", elapsed, filename)
        raise OllamaTimeoutError(
            f"AI analysis timed out after {settings.OLLAMA_TIMEOUT_SECONDS:.0f}s."
        ) from exc
    except httpx.ConnectError as exc:
        logger.error("Could not connect to Ollama at %s: %s", chat_url, exc)
        raise OllamaConnectionError(
            "Could not connect to local Ollama server. Ensure Ollama is running."
        ) from exc
    except httpx.HTTPStatusError as exc:
        logger.error(
            "Ollama returned HTTP %s for '%s': %s",
            exc.response.status_code,
            filename,
            exc.response.text[:300],
        )
        raise OllamaServiceError(
            f"Ollama returned an error status ({exc.response.status_code})."
        ) from exc
    except httpx.HTTPError as exc:
        logger.error("Unexpected HTTP error communicating with Ollama: %s", exc)
        raise OllamaServiceError("Unexpected error communicating with Ollama.") from exc

    data = response.json()
    raw_content = data.get("message", {}).get("content", "")
    if not raw_content:
        raise OllamaResponseValidationError("Ollama returned an empty response.")

    result = parse_and_validate_analysis(raw_content)
    telemetry: dict[str, float | int] = {
        "model_loading_ms": round(data.get("load_duration", 0) / 1_000_000, 2),
        "inference_ms": round(data.get("eval_duration", 0) / 1_000_000, 2),
        "input_tokens": int(data.get("prompt_eval_count", 0) or 0),
        "output_tokens": int(data.get("eval_count", 0) or 0),
    }
    return result, telemetry


async def analyze_document_with_metrics(
    document_text: str,
    filename: str,
    model_override: str | None = None,
) -> tuple[DocumentAnalysisResult, AnalysisMetrics]:
    """Analyze document text using configured model with fallback and full telemetry."""
    if not document_text.strip():
        raise OllamaResponseValidationError("Cannot analyze empty document text.")

    primary_model = model_override or settings.OLLAMA_MODEL
    fallback_model = settings.OLLAMA_FALLBACK_MODEL
    chunks = chunk_document_by_sections(
        document_text,
        max_chars=settings.ANALYSIS_CHUNK_MAX_CHARS,
    )

    total_start = time.perf_counter()
    active_model = primary_model
    chunk_results: list[DocumentAnalysisResult] = []
    agg_load_ms = 0.0
    agg_infer_ms = 0.0
    agg_in_tokens = 0
    agg_out_tokens = 0

    logger.info(
        "Starting Ollama analysis for '%s' (%d chunk(s)) using model '%s'",
        filename,
        len(chunks),
        active_model,
    )

    for idx, chunk in enumerate(chunks, start=1):
        try:
            res, tel = await _invoke_single_chunk(chunk, filename, active_model)
        except (OllamaServiceError,) as exc:
            if (
                not isinstance(exc, (OllamaConnectionError, OllamaTimeoutError))
                and fallback_model
                and fallback_model != active_model
            ):
                logger.warning(
                    "Primary model '%s' failed on chunk %d (%s); falling back to '%s'",
                    active_model,
                    idx,
                    exc,
                    fallback_model,
                )
                active_model = fallback_model
                res, tel = await _invoke_single_chunk(chunk, filename, active_model)
            else:
                raise

        chunk_results.append(res)
        agg_load_ms += float(tel["model_loading_ms"])
        agg_infer_ms += float(tel["inference_ms"])
        agg_in_tokens += int(tel["input_tokens"])
        agg_out_tokens += int(tel["output_tokens"])

    total_ms = round((time.perf_counter() - total_start) * 1000.0, 2)
    processor = await get_running_model_processor(active_model)
    merged = _merge_chunk_results(chunk_results)

    metrics = AnalysisMetrics(
        model_used=active_model,
        processor=processor,
        model_loading_ms=round(agg_load_ms, 2),
        inference_ms=round(agg_infer_ms, 2),
        total_api_ms=total_ms,
        input_tokens=agg_in_tokens,
        output_tokens=agg_out_tokens,
        chunks_processed=len(chunks),
    )
    logger.info(
        "Completed analysis for '%s' | model=%s | processor=%s | load=%.1fms | infer=%.1fms | total=%.1fms | tokens_in=%d | tokens_out=%d",
        filename,
        metrics.model_used,
        metrics.processor,
        metrics.model_loading_ms,
        metrics.inference_ms,
        metrics.total_api_ms,
        metrics.input_tokens,
        metrics.output_tokens,
    )
    return merged, metrics


async def analyze_document_text(
    document_text: str,
    filename: str,
) -> DocumentAnalysisResult:
    """Backward-compatible wrapper returning only DocumentAnalysisResult."""
    result, _ = await analyze_document_with_metrics(
        document_text=document_text,
        filename=filename,
    )
    return result


async def stream_analyze_document_text(
    document_text: str,
    filename: str,
) -> AsyncGenerator[dict[str, Any], None]:
    """Stream Ollama analysis tokens and emit a final validated result with metrics."""
    if not document_text.strip():
        raise OllamaResponseValidationError("Cannot analyze empty document text.")

    chunks = chunk_document_by_sections(
        document_text,
        max_chars=settings.ANALYSIS_CHUNK_MAX_CHARS,
    )
    model_name = settings.OLLAMA_MODEL
    chat_url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat"

    total_start = time.perf_counter()
    chunk_results: list[DocumentAnalysisResult] = []
    agg_load_ms = 0.0
    agg_infer_ms = 0.0
    agg_in_tokens = 0
    agg_out_tokens = 0

    for idx, chunk in enumerate(chunks, start=1):
        yield {
            "event": "status",
            "data": {
                "stage": "analyzing",
                "message": f"Analyzing section {idx} of {len(chunks)} with {model_name}...",
            },
        }
        user_prompt = build_analysis_user_prompt(document_text=chunk, filename=filename)
        request_body = _build_chat_payload(
            model_name=model_name,
            user_prompt=user_prompt,
            stream=True,
        )

        buffer_parts: list[str] = []
        last_chunk_meta: dict[str, Any] = {}

        try:
            async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
                async with client.stream("POST", chat_url, json=request_body) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        obj = json.loads(line)
                        token = obj.get("message", {}).get("content", "")
                        if token:
                            buffer_parts.append(token)
                            yield {"event": "token", "data": {"token": token}}
                        if obj.get("done"):
                            last_chunk_meta = obj
        except httpx.TimeoutException as exc:
            raise OllamaTimeoutError(
                f"AI analysis timed out after {settings.OLLAMA_TIMEOUT_SECONDS:.0f}s."
            ) from exc
        except httpx.ConnectError as exc:
            raise OllamaConnectionError(
                "Could not connect to local Ollama server. Ensure Ollama is running."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise OllamaServiceError(
                f"Ollama returned an error status ({exc.response.status_code})."
            ) from exc

        raw_content = "".join(buffer_parts)
        validated = parse_and_validate_analysis(raw_content)
        chunk_results.append(validated)

        agg_load_ms += float(last_chunk_meta.get("load_duration", 0) or 0) / 1_000_000
        agg_infer_ms += float(last_chunk_meta.get("eval_duration", 0) or 0) / 1_000_000
        agg_in_tokens += int(last_chunk_meta.get("prompt_eval_count", 0) or 0)
        agg_out_tokens += int(last_chunk_meta.get("eval_count", 0) or 0)

    total_ms = round((time.perf_counter() - total_start) * 1000.0, 2)
    processor = await get_running_model_processor(model_name)
    merged = _merge_chunk_results(chunk_results)
    metrics = AnalysisMetrics(
        model_used=model_name,
        processor=processor,
        model_loading_ms=round(agg_load_ms, 2),
        inference_ms=round(agg_infer_ms, 2),
        total_api_ms=total_ms,
        input_tokens=agg_in_tokens,
        output_tokens=agg_out_tokens,
        chunks_processed=len(chunks),
    )
    yield {
        "event": "validated",
        "data": {
            "analysis": merged.model_dump(),
            "metrics": metrics.model_dump(),
        },
    }
