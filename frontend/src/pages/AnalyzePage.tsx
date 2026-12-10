import {
  CheckCircle2,
  FileText,
  Loader2,
  ScanText,
  Sparkles,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ErrorAlert } from '../components/ErrorAlert';
import { PdfDropzone } from '../components/PdfDropzone';
import { getApiErrorMessage } from '../services/apiClient';
import {
  streamAnalyzeDocument,
  uploadDocument,
} from '../services/documentService';
import type { DocumentUploadResponse } from '../types/document';

const PIPELINE_STAGES = [
  { key: 'rendering_pages', label: '1. Rendering PDF pages' },
  { key: 'ocr_extracting', label: '2. Extracting text using OCR' },
  { key: 'preparing_content', label: '3. Preparing extracted content' },
  { key: 'analyzing', label: '4. Generating AI analysis' },
  { key: 'saving_results', label: '5. Saving results' },
] as const;

type PipelineStageKey = (typeof PIPELINE_STAGES)[number]['key'];

export function AnalyzePage() {
  const location = useLocation();
  const navigate = useNavigate();
  const initialFile =
    (location.state as { preselectedFile?: File } | null)?.preselectedFile ??
    null;

  const [selectedFile, setSelectedFile] = useState<File | null>(initialFile);
  const [uploadResult, setUploadResult] = useState<DocumentUploadResponse | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [currentStage, setCurrentStage] = useState<PipelineStageKey | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>('');
  const [streamPreview, setStreamPreview] = useState<string>('');
  const [error, setError] = useState<string | null>(null);

  const previewUrl = useMemo(() => {
    if (!selectedFile) return null;
    return URL.createObjectURL(selectedFile);
  }, [selectedFile]);

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const handleFileChange = (file: File | null) => {
    setSelectedFile(file);
    setUploadResult(null);
    setError(null);
    setStatusMessage('');
    setCurrentStage(null);
    setStreamPreview('');
  };

  const handleUploadAndAnalyze = async () => {
    if (!selectedFile || isUploading || isAnalyzing) return;
    setError(null);

    try {
      let currentUpload = uploadResult;

      if (!currentUpload) {
        setIsUploading(true);
        setCurrentStage(null);
        setStatusMessage('Uploading PDF and checking extractable text...');
        currentUpload = await uploadDocument(selectedFile);
        setUploadResult(currentUpload);
        setIsUploading(false);
      }

      setIsAnalyzing(true);
      setStreamPreview('');
      if (currentUpload.ocr_required) {
        setCurrentStage('rendering_pages');
        setStatusMessage(
          'Scanned PDF detected. OCR extraction will be performed before AI analysis.',
        );
      } else {
        setCurrentStage('preparing_content');
        setStatusMessage(
          `Preparing extracted content for ${currentUpload.page_count} page(s)...`,
        );
      }

      const analysisResponse = await streamAnalyzeDocument(
        currentUpload.document_id,
        {
          onStatus: (msg, stage) => {
            setStatusMessage(msg);
            if (
              stage === 'rendering_pages' ||
              stage === 'ocr_extracting' ||
              stage === 'preparing_content' ||
              stage === 'analyzing' ||
              stage === 'saving_results'
            ) {
              setCurrentStage(stage);
            }
          },
          onToken: (tok) => setStreamPreview((prev) => prev + tok),
        },
      );

      navigate(`/results/${currentUpload.document_id}`, {
        state: { analysisResponse },
      });
    } catch (err) {
      setError(getApiErrorMessage(err));
      setStatusMessage('');
      setCurrentStage(null);
    } finally {
      setIsUploading(false);
      setIsAnalyzing(false);
    }
  };

  const isBusy = isUploading || isAnalyzing;
  const activeStageIndex = currentStage
    ? PIPELINE_STAGES.findIndex((s) => s.key === currentStage)
    : -1;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-white">
          Analyze Document
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Upload a PDF document (native text or scanned image PDF) to extract page-numbered text and generate a plain-language AI analysis.
        </p>
      </div>

      {error && <ErrorAlert title="Document Processing Error" message={error} />}

      <div className="grid gap-6 lg:grid-cols-5">
        {/* Upload & Controls */}
        <div className="space-y-5 rounded-xl border border-slate-800 bg-[#0B1324] p-6 lg:col-span-2">
          <h2 className="text-base font-semibold text-white">
            1. Select PDF Document
          </h2>

          <PdfDropzone
            selectedFile={selectedFile}
            onFileSelect={handleFileChange}
          />

          {uploadResult && (
            <div
              className={`rounded-xl border p-3.5 text-xs space-y-1.5 ${
                uploadResult.ocr_required
                  ? 'border-orange-500/30 bg-orange-500/10 text-orange-200'
                  : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
              }`}
            >
              <div
                className={`flex items-center gap-2 font-semibold ${
                  uploadResult.ocr_required ? 'text-orange-300' : 'text-emerald-300'
                }`}
              >
                {uploadResult.ocr_required ? (
                  <ScanText className="h-4 w-4" />
                ) : (
                  <CheckCircle2 className="h-4 w-4" />
                )}
                <span>Uploaded (Document #{uploadResult.document_id})</span>
              </div>
              <p>
                Pages: {uploadResult.page_count} • Extraction:{' '}
                {uploadResult.extraction_status}
              </p>
              {uploadResult.ocr_required && (
                <p className="font-medium text-orange-200">
                  Scanned PDF detected. OCR extraction will be performed before AI analysis.
                </p>
              )}
            </div>
          )}

          <button
            type="button"
            onClick={handleUploadAndAnalyze}
            disabled={!selectedFile || isBusy}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500"
          >
            {isBusy ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>
                  {isUploading
                    ? 'Uploading PDF...'
                    : currentStage === 'rendering_pages' ||
                        currentStage === 'ocr_extracting'
                      ? 'Running OCR Extraction...'
                      : 'Analyzing with AI...'}
                </span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 text-orange-300" />
                <span>Analyze Document</span>
              </>
            )}
          </button>

          {isBusy && statusMessage && (
            <div className="space-y-3">
              <div className="rounded-xl border border-blue-500/30 bg-blue-500/10 p-3.5 text-xs text-blue-200">
                {statusMessage}
              </div>

              {isAnalyzing && (
                <div className="rounded-xl border border-slate-800 bg-[#070D19] p-3.5 space-y-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Processing Pipeline
                  </p>
                  <ul className="space-y-1.5 text-xs">
                    {PIPELINE_STAGES.map((stage, idx) => {
                      const isDone = activeStageIndex > idx;
                      const isCurrent = activeStageIndex === idx;
                      const isSkippedForNative =
                        !uploadResult?.ocr_required &&
                        (stage.key === 'rendering_pages' ||
                          stage.key === 'ocr_extracting');

                      return (
                        <li
                          key={stage.key}
                          className={`flex items-center justify-between ${
                            isCurrent
                              ? 'font-semibold text-blue-300'
                              : isDone
                                ? 'text-emerald-300'
                                : 'text-slate-500'
                          }`}
                        >
                          <span>{stage.label}</span>
                          <span className="text-[11px]">
                            {isSkippedForNative
                              ? 'Skipped (native text)'
                              : isCurrent
                                ? 'In progress...'
                                : isDone
                                  ? 'Done'
                                  : 'Pending'}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}

              {streamPreview && (
                <div className="rounded-xl border border-slate-800 bg-[#070D19] p-3 text-[11px] text-slate-400">
                  <p className="mb-1 font-semibold text-slate-300">
                    Generating structured output (validating on completion)...
                  </p>
                  <pre className="max-h-36 overflow-y-auto whitespace-pre-wrap break-words font-mono text-[10px] text-slate-400">
                    {streamPreview}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Document Preview */}
        <div className="flex flex-col rounded-xl border border-slate-800 bg-[#0B1324] p-6 lg:col-span-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-white">
              2. Document Preview
            </h2>
            {selectedFile && (
              <span className="text-xs text-slate-400">
                Local browser PDF preview
              </span>
            )}
          </div>

          <div className="mt-4 flex-1 min-h-[420px] overflow-hidden rounded-xl border border-slate-800 bg-[#070D19]">
            {previewUrl ? (
              <iframe
                src={previewUrl}
                title="PDF Document Preview"
                className="h-[460px] w-full"
              />
            ) : (
              <div className="flex h-[420px] flex-col items-center justify-center p-6 text-center">
                <FileText className="h-10 w-10 text-slate-600" />
                <p className="mt-3 text-sm font-medium text-slate-300">
                  No PDF selected yet
                </p>
                <p className="mt-1 max-w-xs text-xs text-slate-500">
                  Select a PDF document on the left to preview its pages before analysis.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
