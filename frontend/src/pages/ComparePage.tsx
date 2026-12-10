import { GitCompareArrows, Loader2 } from 'lucide-react';
import { useState } from 'react';
import { ErrorAlert } from '../components/ErrorAlert';
import { PdfDropzone } from '../components/PdfDropzone';
import { StatusBadge } from '../components/StatusBadge';
import { getApiErrorMessage } from '../services/apiClient';
import { compareDocuments } from '../services/documentService';
import type {
  ClauseChangeType,
  DocumentComparisonResponse,
} from '../types/document';

const filterOptions: Array<{ label: string; value: 'all' | ClauseChangeType }> = [
  { label: 'All Hunks', value: 'all' },
  { label: 'Added', value: 'added' },
  { label: 'Removed', value: 'removed' },
  { label: 'Modified', value: 'modified' },
];

export function ComparePage() {
  const [oldPdf, setOldPdf] = useState<File | null>(null);
  const [newPdf, setNewPdf] = useState<File | null>(null);
  const [comparison, setComparison] =
    useState<DocumentComparisonResponse | null>(null);
  const [filter, setFilter] = useState<'all' | ClauseChangeType>('all');
  const [isComparing, setIsComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCompare = async () => {
    if (!oldPdf || !newPdf || isComparing) return;
    setError(null);
    setIsComparing(true);

    try {
      const result = await compareDocuments(oldPdf, newPdf);
      setComparison(result);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setIsComparing(false);
    }
  };

  const visibleHunks =
    comparison?.textual_differences.filter((h) =>
      filter === 'all' ? true : h.change_type === filter,
    ) ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white">
          Compare Documents
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Upload an old and new PDF regulation version to compute difflib changes and AI impact explanations.
        </p>
      </div>

      {error && <ErrorAlert title="Comparison Error" message={error} />}

      {/* Upload Old & New PDFs */}
      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-[#0B1324] p-5">
          <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Previous Version (Old PDF)
          </p>
          <PdfDropzone
            compact
            label="Upload Old PDF Version"
            hint="Select baseline document (.pdf)"
            selectedFile={oldPdf}
            onFileSelect={setOldPdf}
          />
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0B1324] p-5">
          <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-blue-400">
            Updated Version (New PDF)
          </p>
          <PdfDropzone
            compact
            label="Upload New PDF Version"
            hint="Select revised document (.pdf)"
            selectedFile={newPdf}
            onFileSelect={setNewPdf}
          />
        </div>
      </div>

      <div>
        <button
          type="button"
          onClick={handleCompare}
          disabled={!oldPdf || !newPdf || isComparing}
          className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500"
        >
          {isComparing ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Comparing Documents...</span>
            </>
          ) : (
            <>
              <GitCompareArrows className="h-4 w-4" />
              <span>Compare Versions</span>
            </>
          )}
        </button>
      </div>

      {/* Live Comparison Results */}
      {comparison && (
        <div className="space-y-6">
          {/* Meaningful Regulatory Changes */}
          <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6 space-y-4">
            <h2 className="text-base font-semibold text-white">
              Potentially Meaningful Regulatory Changes
            </h2>
            {comparison.meaningful_regulatory_changes.length === 0 ? (
              <p className="text-xs text-slate-400">
                No meaningful regulatory changes identified.
              </p>
            ) : (
              <div className="space-y-3">
                {comparison.meaningful_regulatory_changes.map((item) => (
                  <div
                    key={item.diff_id}
                    className="rounded-xl border border-slate-800 bg-[#070D19] p-4 space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-white">
                        {item.topic}
                      </p>
                      <StatusBadge
                        label={item.change_type.toUpperCase()}
                        variant={
                          item.change_type === 'added'
                            ? 'emerald'
                            : item.change_type === 'removed'
                              ? 'rose'
                              : 'orange'
                        }
                      />
                    </div>
                    <p className="text-xs leading-relaxed text-slate-300">
                      {item.practical_meaning}
                    </p>
                    <p className="text-xs text-slate-400">
                      <span className="font-semibold text-blue-400">
                        Evidence ({item.old_page_reference} →{' '}
                        {item.new_page_reference}):{' '}
                      </span>
                      {item.supporting_evidence}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Indeterminate Changes */}
          {comparison.indeterminate_changes.length > 0 && (
            <section className="rounded-xl border border-orange-500/30 bg-[#0B1324] p-6 space-y-3">
              <h2 className="text-base font-semibold text-white">
                Changes Whose Significance Cannot Be Determined
              </h2>
              {comparison.indeterminate_changes.map((item) => (
                <div
                  key={item.diff_id}
                  className="rounded-xl border border-slate-800 bg-[#070D19] p-4 text-xs space-y-1"
                >
                  <p className="font-semibold text-orange-300">
                    {item.diff_id}: {item.description}
                  </p>
                  <p className="text-slate-300">{item.reason_indeterminate}</p>
                  <p className="text-slate-500">
                    {item.old_page_reference} → {item.new_page_reference}
                  </p>
                </div>
              ))}
            </section>
          )}

          {/* Raw Textual Differences */}
          <section className="space-y-4 rounded-xl border border-slate-800 bg-[#0B1324] p-6">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-base font-semibold text-white">
                  Side-by-Side Textual Differences (difflib)
                </h2>
                <p className="text-xs text-slate-400">
                  {comparison.old_filename} ({comparison.old_page_count}p) →{' '}
                  {comparison.new_filename} ({comparison.new_page_count}p)
                </p>
              </div>

              <div className="flex flex-wrap gap-2">
                {filterOptions.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setFilter(opt.value)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                      filter === opt.value
                        ? 'bg-blue-600 text-white'
                        : 'border border-slate-700 bg-[#070D19] text-slate-300 hover:border-slate-600'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <StatusBadge
                label={`${comparison.summary.added} Added`}
                variant="emerald"
              />
              <StatusBadge
                label={`${comparison.summary.removed} Removed`}
                variant="rose"
              />
              <StatusBadge
                label={`${comparison.summary.modified} Modified`}
                variant="orange"
              />
            </div>

            {visibleHunks.length === 0 ? (
              <p className="text-xs text-slate-400">
                No textual differences in this filter.
              </p>
            ) : (
              <div className="space-y-4">
                {visibleHunks.map((hunk) => (
                  <div
                    key={hunk.diff_id}
                    className="rounded-xl border border-slate-800 bg-[#070D19] p-5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-blue-400">
                        {hunk.diff_id}
                      </span>
                      <StatusBadge
                        label={hunk.change_type.toUpperCase()}
                        variant={
                          hunk.change_type === 'added'
                            ? 'emerald'
                            : hunk.change_type === 'removed'
                              ? 'rose'
                              : 'orange'
                        }
                      />
                    </div>

                    <div className="mt-3 grid gap-4 md:grid-cols-2">
                      <div className="rounded-lg border border-slate-800 bg-[#0B1324] p-3.5">
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                          Old Version ({hunk.old_page_reference})
                        </p>
                        <p className="mt-1.5 whitespace-pre-wrap text-xs leading-relaxed text-slate-300">
                          {hunk.old_text ?? '— Not present in old version —'}
                        </p>
                      </div>
                      <div className="rounded-lg border border-slate-800 bg-[#0B1324] p-3.5">
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-blue-400">
                          New Version ({hunk.new_page_reference})
                        </p>
                        <p className="mt-1.5 whitespace-pre-wrap text-xs leading-relaxed text-slate-200">
                          {hunk.new_text ?? '— Removed in new version —'}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <p className="pt-2 text-xs text-slate-400">{comparison.disclaimer}</p>
          </section>
        </div>
      )}
    </div>
  );
}
