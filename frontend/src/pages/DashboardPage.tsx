import {
  Activity,
  ArrowRight,
  Clock,
  FileText,
  FolderCheck,
  Loader2,
  Server,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ErrorAlert } from '../components/ErrorAlert';
import { MetricCard } from '../components/MetricCard';
import { PdfDropzone } from '../components/PdfDropzone';
import { StatusBadge } from '../components/StatusBadge';
import { getApiErrorMessage } from '../services/apiClient';
import { listDocuments } from '../services/documentService';
import { getHealthStatus } from '../services/healthService';
import type { HealthCheckResponse } from '../types/api';
import type { DocumentRecord } from '../types/document';

export function DashboardPage() {
  const navigate = useNavigate();
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [health, setHealth] = useState<HealthCheckResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [quickFile, setQuickFile] = useState<File | null>(null);

  useEffect(() => {
    let active = true;
    Promise.allSettled([listDocuments(), getHealthStatus()])
      .then(([docsRes, healthRes]) => {
        if (!active) return;
        if (docsRes.status === 'fulfilled') {
          setDocuments(docsRes.value);
          setError(null);
        } else {
          setError(getApiErrorMessage(docsRes.reason));
        }

        if (healthRes.status === 'fulfilled') {
          setHealth(healthRes.value);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const analyzedCount = documents.filter((d) => d.status === 'analyzed').length;
  const ocrCount = documents.filter(
    (d) => d.extraction_status === 'ocr_required',
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Workspace Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Monitor uploaded legal documents, AI analysis status, and backend services.
          </p>
        </div>
        <Link
          to="/analyze"
          className="inline-flex items-center gap-2 self-start rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-blue-500"
        >
          <span>New Analysis</span>
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      {error && <ErrorAlert title="Backend Connection Error" message={error} />}

      {/* Overview Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Stored Documents"
          value={documents.length}
          subtitle="Saved in SQLite database"
          icon={FileText}
          accent="blue"
        />
        <MetricCard
          title="Analyzed"
          value={analyzedCount}
          subtitle="Completed AI simplifications"
          icon={FolderCheck}
          accent="blue"
        />
        <MetricCard
          title="OCR Required"
          value={ocrCount}
          subtitle="Scanned PDFs without text"
          icon={Clock}
          accent="orange"
        />
        <MetricCard
          title="Ollama Runtime"
          value={health?.ollama ?? 'Unknown'}
          subtitle={health ? `Model: ${health.ollama_model}` : 'Checking API'}
          icon={Server}
          accent="orange"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Recent Documents */}
        <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-white">
              Recent Documents
            </h2>
            <Link
              to="/history"
              className="text-xs font-medium text-blue-400 hover:text-blue-300"
            >
              View all
            </Link>
          </div>

          {loading ? (
            <div className="flex items-center gap-2 py-10 text-xs text-slate-400">
              <Loader2 className="h-4 w-4 animate-spin text-blue-400" />
              <span>Loading documents from database...</span>
            </div>
          ) : documents.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-400">
              No documents uploaded yet. Upload a PDF to begin.
            </div>
          ) : (
            <div className="mt-4 divide-y divide-slate-800/80">
              {documents.slice(0, 5).map((doc) => (
                <div
                  key={doc.id}
                  className="flex flex-col gap-3 py-3.5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-100">
                      {doc.title}
                    </p>
                    <p className="mt-0.5 text-xs text-slate-400">
                      {doc.filename} • {doc.page_count} pages •{' '}
                      {(doc.file_size_bytes / 1024).toFixed(1)} KB
                    </p>
                  </div>

                  <div className="flex items-center gap-2.5 shrink-0">
                    <StatusBadge
                      label={doc.status}
                      variant={
                        doc.status === 'analyzed'
                          ? 'emerald'
                          : doc.status === 'ocr_required'
                            ? 'orange'
                            : 'blue'
                      }
                    />
                    {doc.status === 'analyzed' && (
                      <Link
                        to={`/results/${doc.id}`}
                        className="rounded-lg border border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-300 hover:border-blue-500/50 hover:text-white"
                      >
                        Results
                      </Link>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Quick Upload & Recent Activity */}
        <div className="space-y-6">
          <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
            <h2 className="text-base font-semibold text-white">
              Quick Document Upload
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Select a PDF to stage for upload and AI analysis.
            </p>
            <div className="mt-4">
              <PdfDropzone
                compact
                label="Drop PDF here"
                hint="Click or drag a .pdf file"
                selectedFile={quickFile}
                onFileSelect={setQuickFile}
              />
            </div>
            <button
              type="button"
              onClick={() =>
                navigate('/analyze', { state: { preselectedFile: quickFile } })
              }
              disabled={!quickFile}
              className="mt-4 w-full rounded-xl bg-blue-600 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500"
            >
              Continue to Analyze
            </button>
          </section>

          <section className="rounded-xl border border-slate-800 bg-[#0B1324] p-6">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-orange-400" />
              <h2 className="text-base font-semibold text-white">
                Recent Uploads
              </h2>
            </div>
            {documents.length === 0 ? (
              <p className="mt-3 text-xs text-slate-500">
                No recent upload activity.
              </p>
            ) : (
              <ul className="mt-4 space-y-3.5">
                {documents.slice(0, 3).map((doc) => (
                  <li
                    key={doc.id}
                    className="border-l-2 border-slate-700 pl-3 text-xs"
                  >
                    <p className="font-medium text-slate-200">
                      Status: {doc.status}
                    </p>
                    <p className="mt-0.5 truncate text-slate-400">
                      {doc.filename}
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      {new Date(doc.created_at).toLocaleString()}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
