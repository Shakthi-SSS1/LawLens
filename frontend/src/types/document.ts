export interface DocumentRecord {
  id: number;
  title: string;
  filename: string;
  page_count: number;
  file_size_bytes: number;
  extraction_method?: string | null;
  extraction_status: string;
  ocr_status?: string;
  ocr_duration_ms?: number | null;
  ocr_confidence?: number | null;
  status: string;
  error_message?: string | null;
  created_at: string;
}

export interface DocumentUploadResponse {
  document_id: number;
  filename: string;
  page_count: number;
  extraction_method?: string | null;
  extraction_status: string;
  ocr_status?: string;
  ocr_required: boolean;
  message: string;
}

export interface LegalTermExplanation {
  term: string;
  plain_explanation: string;
  page_reference: string;
}

export interface AffectedPartyItem {
  group: string;
  category: string;
  applicability_basis: string;
  impact_level: string;
  page_reference: string;
}

export interface MandatoryActionItem {
  action: string;
  responsible_party: string;
  condition_or_trigger: string;
  page_reference: string;
}

export interface DeadlineOrDateItem {
  date_or_timeframe: string;
  description: string;
  consequence_if_missed: string;
  page_reference: string;
}

export interface ConditionOrExceptionItem {
  condition: string;
  exception_or_qualification: string;
  page_reference: string;
}

export interface SourceReferenceItem {
  section_or_topic: string;
  page_reference: string;
  supporting_excerpt: string;
}

export interface AmbiguityFlagItem {
  topic: string;
  issue: string;
  explicit_vs_interpretation: string;
  page_reference: string;
}

export interface DocumentAnalysisResult {
  plain_language_summary: string[];
  legal_terminology: LegalTermExplanation[];
  affected_parties: AffectedPartyItem[];
  mandatory_actions: MandatoryActionItem[];
  deadlines_and_dates: DeadlineOrDateItem[];
  conditions_and_exceptions: ConditionOrExceptionItem[];
  source_references: SourceReferenceItem[];
  ambiguous_or_incomplete: AmbiguityFlagItem[];
  disclaimer: string;
}

export interface AnalysisMetrics {
  extraction_method?: string;
  ocr_duration_ms?: number;
  ocr_confidence?: number | null;
  model_used: string;
  processor: string;
  model_loading_ms: number;
  inference_ms: number;
  total_api_ms: number;
  input_tokens: number;
  output_tokens: number;
  chunks_processed: number;
}

export interface DocumentAnalysisResponse {
  document_id: number;
  filename: string;
  model_used: string;
  analysis: DocumentAnalysisResult;
  metrics?: AnalysisMetrics | null;
}

export type ClauseChangeType = 'added' | 'removed' | 'modified';

export interface TextualDiffHunk {
  diff_id: string;
  change_type: ClauseChangeType;
  old_page_reference: string;
  new_page_reference: string;
  old_text: string | null;
  new_text: string | null;
}

export interface MeaningfulRegulatoryChange {
  diff_id: string;
  topic: string;
  change_type: ClauseChangeType;
  practical_meaning: string;
  supporting_evidence: string;
  old_page_reference: string;
  new_page_reference: string;
}

export interface IndeterminateChange {
  diff_id: string;
  description: string;
  reason_indeterminate: string;
  old_page_reference: string;
  new_page_reference: string;
}

export interface ComparisonSummaryCounts {
  added: number;
  removed: number;
  modified: number;
  total_hunks: number;
}

export interface DocumentComparisonResponse {
  old_filename: string;
  new_filename: string;
  old_page_count: number;
  new_page_count: number;
  model_used: string;
  summary: ComparisonSummaryCounts;
  textual_differences: TextualDiffHunk[];
  meaningful_regulatory_changes: MeaningfulRegulatoryChange[];
  indeterminate_changes: IndeterminateChange[];
  disclaimer: string;
}
