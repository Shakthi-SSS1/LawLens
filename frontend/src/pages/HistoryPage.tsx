import { Loader2, Search } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ErrorAlert } from '../components/ErrorAlert';
import { StatusBadge } from '../components/StatusBadge';
import { getApiErrorMessage } from '../services/apiClient';
import { listDocuments } from '../services/documentService';
import type { DocumentRecord } from '../types/document';

const statusOptions = ['All', 'analyzed', 'extracted', 'ocr_required', 'pending'];

export function HistoryPage() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');

  useEffect(() => {
    let active = true;
    listDocuments()
      .then((data) => {
        if (active) {
          setDocuments(data);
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
  }, []);

  const filteredDocs = useMemo(() => {
    const q = query.trim().toLowerCase();
    return documents.filter((doc) => {
      const matchesQuery =
        !q ||
        doc.title.toLowerCase().includes(q) ||
        doc.filename.toLowerCase().includes(q);
      const matchesStatus =
        statusFilter === 'All' || doc.status === statusFilter;
      return matchesQuery && matchesStatus;
    });
  }, [documents, query, statusFilter]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white">
          Document History
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Browse, search, and filter documents stored in the backend SQLite database.
        </p>
      </div>

      {error && <ErrorAlert title="Failed to Load History" message={error} />}

      {/* Search & Filters */}
      <div className="grid gap-3 rounded-xl border border-slate-800 bg-[#0B1324] p-4 sm:grid-cols-2">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by title or filename..."
            className="w-full rounded-lg border border-slate-700 bg-[#070D19] py-2 pl-9 pr-3 text-sm text-slate-100 placeholder:text-slate-500 focus:border-blue-500 focus:outline-none"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-[#070D19] px-3 py-2 text-sm text-slate-200 focus:border-blue-500 focus:outline-none"
        >
          {statusOptions.map((st) => (
            <option key={st} value={st}>
              Status: {st}
            </option>
          ))}
        </select>
      </div>

      {/* Results Table */}
      <div className="overflow-hidden rounded-xl border border-slate-800 bg-[#0B1324]">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-800 bg-[#0F192E] text-xs uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-5 py-3.5">Document</th>
                <th className="px-5 py-3.5">Pages</th>
                <th className="px-5 py-3.5">Extraction</th>
                <th className="px-5 py-3.5">Status</th>
                <th className="px-5 py-3.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-5 py-10 text-center text-sm text-slate-400">
                    <span className="inline-flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin text-blue-400" />
                      Loading document history...
                    </span>
                  </td>
                </tr>
              ) : filteredDocs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-5 py-10 text-center text-sm text-slate-400">
                    No documents found matching your criteria.
                  </td>
                </tr>
              ) : (
                filteredDocs.map((doc) => (
                  <tr
                    key={doc.id}
                    className="transition-colors hover:bg-[#0F192E]/60"
                  >
                    <td className="px-5 py-4">
                      <p className="font-medium text-white">{doc.title}</p>
                      <p className="mt-0.5 text-xs text-slate-400">
                        {doc.filename} • {new Date(doc.created_at).toLocaleString()}
                      </p>
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-300">
                      {doc.page_count}
                    </td>
                    <td className="px-5 py-4">
                      <StatusBadge
                        label={doc.extraction_status}
                        variant={
                          doc.extraction_status === 'completed'
                            ? 'emerald'
                            : 'orange'
                        }
                      />
                    </td>
                    <td className="px-5 py-4">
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
                    </td>
                    <td className="px-5 py-4 text-right">
                      {doc.status === 'analyzed' ? (
                        <Link
                          to={`/results/${doc.id}`}
                          className="inline-flex rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-blue-500/50 hover:text-white"
                        >
                          View Results
                        </Link>
                      ) : (
                        <span className="text-xs text-slate-500">
                          {doc.extraction_status === 'ocr_required'
                            ? 'OCR needed'
                            : 'Not analyzed'}
                        </span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
