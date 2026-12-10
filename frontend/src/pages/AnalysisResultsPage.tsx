import {
  AlertTriangle,
  BookOpen,
  BookText,
  CalendarClock,
  CheckSquare,
  FileText,
  Loader2,
  Quote,
  Scale,
  Users,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { ErrorAlert } from '../components/ErrorAlert';
import { StatusBadge } from '../components/StatusBadge';
import { getApiErrorMessage } from '../services/apiClient';
import { getDocumentAnalysis } from '../services/documentService';
import type { DocumentAnalysisResponse } from '../types/document';

export function AnalysisResultsPage() {
  const { documentId } = useParams();
  const location = useLocation();
  const passedResponse =
    (location.state as { analysisResponse?: DocumentAnalysisResponse } | null)
      ?.analysisResponse ?? null;

  const [data, setData] = useState<DocumentAnalysisResponse | null>(
    passedResponse,
  );
  const [loading, setLoading] = useState(!passedResponse);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (passedResponse || !documentId) return;
    const numericId = Number(documentId);
    if (Number.isNaN(numericId)) {
      setError('Invalid document ID.');
      setLoading(false);
      return;
    }

    let active = true;
    getDocumentAnalysis(numericId)
      .then((res) => {
        if (active) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) setError(getApiErrorMessage(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [documentId, passedResponse]);

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-400">
        <Loader2 className="h-5 w-5 animate-spin text-blue-400" />
        <span>Loading analysis results from backend...</span>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="space-y-4">
        <ErrorAlert
          title="Unable to Load Analysis"
          message={error ?? 'No analysis data found for this document.'}
        />
        <Link
          to="/analyze"
          className="inline-flex rounded-xl bg-blue-600 px-4 py-2 text-xs font-medium text-white hover:bg-blue-500"
        >
          Analyze a Document
        </Link>
      </div>
    );
  }

  const { analysis } = data;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-white">
              Analysis Results
            </h1>
            <StatusBadge label={`Model: ${data.model_used}`} variant="blue" />
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Document #{data.document_id} — {data.filename}
          </p>
        </div>
        <Link
          to="/history"
          className="self-start rounded-xl border border-slate-700 px-4 py-2 text-xs font-medium text-slate-300 hover:border-blue-500/50 hover:text-white"
        >
          Back to History
        </Link>
      </div>

      {/* Plain-Language Summary & Document Metadata */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6 lg:col-span-2">
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-blue-400" />
            <h2 className="text-base font-semibold text-white">
              Plain-Language Summary
            </h2>
          </div>
          <div className="mt-4 space-y-3 text-sm leading-relaxed text-slate-300">
            {analysis.plain_language_summary.map((paragraph, idx) => (
              <p key={idx}>{paragraph}</p>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-blue-400" />
            <h2 className="text-base font-semibold text-white">
              Document Details
            </h2>
          </div>
          <dl className="mt-4 space-y-2.5 text-xs">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Document ID</dt>
              <dd className="font-medium text-slate-200">#{data.document_id}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">Filename</dt>
              <dd className="truncate font-medium text-slate-200">
                {data.filename}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-400">AI Model</dt>
              <dd className="font-medium text-blue-400">{data.model_used}</dd>
            </div>
          </dl>
        </section>
      </div>

      {/* Affected Parties & Mandatory Actions */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
          <div className="flex items-center gap-2">
            <Users className="h-4 w-4 text-blue-400" />
            <h2 className="text-base font-semibold text-white">
              Affected Parties
            </h2>
          </div>
          <div className="mt-4 space-y-3">
            {analysis.affected_parties.length === 0 ? (
              <p className="text-xs text-slate-400">Not specified in the document.</p>
            ) : (
              analysis.affected_parties.map((party, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-800 bg-[#070D19] p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium text-white">
                      {party.group}
                    </p>
                    <StatusBadge label={party.impact_level} variant="blue" />
                  </div>
                  <p className="mt-1 text-[11px] text-slate-500">
                    {party.category} • {party.page_reference}
                  </p>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                    {party.applicability_basis}
                  </p>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
          <div className="flex items-center gap-2">
            <CheckSquare className="h-4 w-4 text-orange-400" />
            <h2 className="text-base font-semibold text-white">
              Mandatory Actions &amp; Obligations
            </h2>
          </div>
          <div className="mt-4 space-y-3">
            {analysis.mandatory_actions.length === 0 ? (
              <p className="text-xs text-slate-400">Not specified in the document.</p>
            ) : (
              analysis.mandatory_actions.map((item, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-800 bg-[#070D19] p-4"
                >
                  <p className="text-sm font-medium text-white">{item.action}</p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    Responsible: {item.responsible_party} • {item.page_reference}
                  </p>
                  <p className="mt-1.5 text-xs text-slate-400">
                    Condition: {item.condition_or_trigger}
                  </p>
                </div>
              ))
            )}
          </div>
        </section>
      </div>

      {/* Deadlines & Legal Terminology */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
          <div className="flex items-center gap-2">
            <CalendarClock className="h-4 w-4 text-orange-400" />
            <h2 className="text-base font-semibold text-white">
              Deadlines &amp; Important Dates
            </h2>
          </div>
          <div className="mt-4 space-y-3">
            {analysis.deadlines_and_dates.length === 0 ? (
              <p className="text-xs text-slate-400">Not specified in the document.</p>
            ) : (
              analysis.deadlines_and_dates.map((dl, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-800 bg-[#070D19] p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-orange-300">
                      {dl.date_or_timeframe}
                    </span>
                    <span className="text-[11px] text-slate-500">
                      {dl.page_reference}
                    </span>
                  </div>
                  <p className="mt-1 text-sm font-medium text-white">
                    {dl.description}
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    Consequence: {dl.consequence_if_missed}
                  </p>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
          <div className="flex items-center gap-2">
            <BookText className="h-4 w-4 text-blue-400" />
            <h2 className="text-base font-semibold text-white">
              Legal Terminology Explained
            </h2>
          </div>
          <div className="mt-4 space-y-3">
            {analysis.legal_terminology.length === 0 ? (
              <p className="text-xs text-slate-400">None flagged.</p>
            ) : (
              analysis.legal_terminology.map((term, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-800 bg-[#070D19] p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium text-white">{term.term}</p>
                    <span className="text-[11px] text-slate-500">
                      {term.page_reference}
                    </span>
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-slate-300">
                    {term.plain_explanation}
                  </p>
                </div>
              ))
            )}
          </div>
        </section>
      </div>

      {/* Conditions & Source References */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
          <div className="flex items-center gap-2">
            <Scale className="h-4 w-4 text-blue-400" />
            <h2 className="text-base font-semibold text-white">
              Conditions &amp; Exceptions
            </h2>
          </div>
          <div className="mt-4 space-y-3">
            {analysis.conditions_and_exceptions.length === 0 ? (
              <p className="text-xs text-slate-400">Not specified in the document.</p>
            ) : (
              analysis.conditions_and_exceptions.map((cond, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-800 bg-[#070D19] p-4"
                >
                  <p className="text-xs font-medium text-white">
                    {cond.condition}
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    Exception: {cond.exception_or_qualification} ({cond.page_reference})
                  </p>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
          <div className="flex items-center gap-2">
            <Quote className="h-4 w-4 text-blue-400" />
            <h2 className="text-base font-semibold text-white">
              Source References
            </h2>
          </div>
          <div className="mt-4 space-y-3">
            {analysis.source_references.length === 0 ? (
              <p className="text-xs text-slate-400">No source references returned.</p>
            ) : (
              analysis.source_references.map((ref, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-800 bg-[#070D19] p-4"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-blue-400">
                      {ref.section_or_topic}
                    </span>
                    <span className="text-slate-500">{ref.page_reference}</span>
                  </div>
                  <p className="mt-2 text-xs italic leading-relaxed text-slate-300">
                    {ref.supporting_excerpt}
                  </p>
                </div>
              ))
            )}
          </div>
        </section>
      </div>

      {/* Ambiguous / Incomplete & AI Limitations */}
      <section className="rounded-xl border border-orange-500/30 bg-[#0B1324] p-6 space-y-4">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-orange-400" />
          <h2 className="text-base font-semibold text-white">
            Ambiguities &amp; AI Limitations
          </h2>
        </div>

        {analysis.ambiguous_or_incomplete.length > 0 && (
          <div className="space-y-2.5">
            {analysis.ambiguous_or_incomplete.map((item, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-slate-800 bg-[#070D19] p-3.5 text-xs"
              >
                <p className="font-semibold text-orange-300">
                  {item.topic} ({item.page_reference})
                </p>
                <p className="mt-1 text-slate-300">{item.issue}</p>
                <p className="mt-1 text-slate-400">
                  {item.explicit_vs_interpretation}
                </p>
              </div>
            ))}
          </div>
        )}

        <p className="text-xs leading-relaxed text-slate-300">
          {analysis.disclaimer}
        </p>
      </section>

      {data.metrics && (
        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-5">
          <h2 className="text-sm font-semibold text-white">
            Extraction &amp; Performance Telemetry
          </h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            <div className="rounded-lg border border-slate-800 bg-[#070D19] p-3">
              <p className="text-slate-400">Extraction Method</p>
              <p className="mt-1 font-semibold text-white">
                {data.metrics.extraction_method === 'ocr'
                  ? 'Tesseract OCR'
                  : 'Native PDF Text'}
              </p>
            </div>
            {data.metrics.extraction_method === 'ocr' && (
              <div className="rounded-lg border border-slate-800 bg-[#070D19] p-3">
                <p className="text-slate-400">OCR Duration / Confidence</p>
                <p className="mt-1 font-semibold text-white">
                  {((data.metrics.ocr_duration_ms ?? 0) / 1000).toFixed(2)}s
                  {data.metrics.ocr_confidence != null
                    ? ` (${data.metrics.ocr_confidence.toFixed(1)}%)`
                    : ''}
                </p>
              </div>
            )}
            <div className="rounded-lg border border-slate-800 bg-[#070D19] p-3">
              <p className="text-slate-400">AI Inference ({data.metrics.processor})</p>
              <p className="mt-1 font-semibold text-white">
                {(data.metrics.inference_ms / 1000).toFixed(2)}s (Total:{' '}
                {(data.metrics.total_api_ms / 1000).toFixed(2)}s)
              </p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-[#070D19] p-3">
              <p className="text-slate-400">Tokens (In / Out)</p>
              <p className="mt-1 font-semibold text-white">
                {data.metrics.input_tokens} / {data.metrics.output_tokens} (
                {data.metrics.chunks_processed} chunk
                {data.metrics.chunks_processed === 1 ? '' : 's'})
              </p>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
