from typing import Literal

from pydantic import BaseModel, Field


class TextualDiffHunk(BaseModel):
    """Exact textual difference computed via Python difflib."""

    diff_id: str
    change_type: Literal["added", "removed", "modified"]
    old_page_reference: str
    new_page_reference: str
    old_text: str | None = None
    new_text: str | None = None


class MeaningfulRegulatoryChange(BaseModel):
    """Potentially meaningful regulatory or obligation change grounded in source diffs."""

    diff_id: str
    topic: str
    change_type: Literal["added", "removed", "modified"]
    practical_meaning: str
    supporting_evidence: str = Field(
        description="Direct quote or reference from old/new text supporting this assessment."
    )
    old_page_reference: str
    new_page_reference: str


class IndeterminateChange(BaseModel):
    """Change whose regulatory significance cannot be reliably determined from the diff alone."""

    diff_id: str
    description: str
    reason_indeterminate: str
    old_page_reference: str
    new_page_reference: str


class ComparisonInterpretation(BaseModel):
    """LLM-generated structured interpretation of difflib hunks."""

    meaningful_regulatory_changes: list[MeaningfulRegulatoryChange] = Field(
        default_factory=list
    )
    indeterminate_changes: list[IndeterminateChange] = Field(default_factory=list)
    disclaimer: str = Field(
        default=(
            "Comparison highlights textual differences and potential regulatory impacts "
            "for informational purposes only. Verify all legal obligations against the official PDFs."
        )
    )


class ComparisonSummaryCounts(BaseModel):
    """Counts of textual diff hunks by change type."""

    added: int
    removed: int
    modified: int
    total_hunks: int


class DocumentComparisonResponse(BaseModel):
    """Structured JSON response for old-vs-new regulation comparison."""

    old_filename: str
    new_filename: str
    old_page_count: int
    new_page_count: int
    model_used: str
    summary: ComparisonSummaryCounts
    textual_differences: list[TextualDiffHunk]
    meaningful_regulatory_changes: list[MeaningfulRegulatoryChange]
    indeterminate_changes: list[IndeterminateChange]
    disclaimer: str
