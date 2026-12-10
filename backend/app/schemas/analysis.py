from pydantic import BaseModel, Field


class LegalTermExplanation(BaseModel):
    """Plain-language explanation of a legal or regulatory term."""

    term: str
    plain_explanation: str
    page_reference: str = Field(
        default="Not specified in the document",
        description="Page number(s) where the term appears.",
    )


class AffectedPartyItem(BaseModel):
    """Individual, business, or institution affected by the document."""

    group: str
    category: str = Field(description="e.g. Individual, Business, Government/Institution")
    applicability_basis: str = Field(
        description="Explicit evidence from the document explaining why this group is affected."
    )
    impact_level: str = Field(description="High, Medium, Low, or Not specified in the document")
    page_reference: str = "Not specified in the document"


class MandatoryActionItem(BaseModel):
    """Mandatory compliance obligation or required action."""

    action: str
    responsible_party: str
    condition_or_trigger: str = "Not specified in the document"
    page_reference: str = "Not specified in the document"


class DeadlineOrDateItem(BaseModel):
    """Deadline, effective date, or time-sensitive milestone."""

    date_or_timeframe: str
    description: str
    consequence_if_missed: str = "Not specified in the document"
    page_reference: str = "Not specified in the document"


class ConditionOrExceptionItem(BaseModel):
    """Important condition, threshold, or exception in the document."""

    condition: str
    exception_or_qualification: str = "Not specified in the document"
    page_reference: str = "Not specified in the document"


class SourceReferenceItem(BaseModel):
    """Direct source page reference supporting extracted findings."""

    section_or_topic: str
    page_reference: str
    supporting_excerpt: str


class AmbiguityFlagItem(BaseModel):
    """Ambiguous, incomplete, or potentially unclear provision."""

    topic: str
    issue: str
    explicit_vs_interpretation: str
    page_reference: str = "Not specified in the document"


class DocumentAnalysisResult(BaseModel):
    """Structured AI analysis output validated against Pydantic schemas."""

    plain_language_summary: list[str] = Field(min_length=1)
    legal_terminology: list[LegalTermExplanation] = Field(default_factory=list)
    affected_parties: list[AffectedPartyItem] = Field(default_factory=list)
    mandatory_actions: list[MandatoryActionItem] = Field(default_factory=list)
    deadlines_and_dates: list[DeadlineOrDateItem] = Field(default_factory=list)
    conditions_and_exceptions: list[ConditionOrExceptionItem] = Field(default_factory=list)
    source_references: list[SourceReferenceItem] = Field(default_factory=list)
    ambiguous_or_incomplete: list[AmbiguityFlagItem] = Field(default_factory=list)
    disclaimer: str = Field(
        default=(
            "This explanation is generated for informational purposes only and does not "
            "constitute legal advice. Verify all obligations and dates against the official source document."
        )
    )


class AnalysisMetrics(BaseModel):
    """Performance and token telemetry for an AI analysis request."""

    extraction_method: str = "native_text"
    ocr_duration_ms: float = 0.0
    ocr_confidence: float | None = None
    model_used: str
    processor: str = "unknown"
    model_loading_ms: float = 0.0
    inference_ms: float = 0.0
    total_api_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    chunks_processed: int = 1


class DocumentAnalysisResponse(BaseModel):
    """API response returned by the document analysis endpoint."""

    document_id: int
    filename: str
    model_used: str
    analysis: DocumentAnalysisResult
    metrics: AnalysisMetrics | None = None
