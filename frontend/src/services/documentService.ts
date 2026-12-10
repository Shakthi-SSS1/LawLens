import { apiClient } from './apiClient';
import type {
  DocumentAnalysisResponse,
  DocumentComparisonResponse,
  DocumentRecord,
  DocumentUploadResponse,
} from '../types/document';

export async function listDocuments(): Promise<DocumentRecord[]> {
  const response = await apiClient.get<DocumentRecord[]>('/documents');
  return response.data;
}

export async function uploadDocument(file: File): Promise<DocumentUploadResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await apiClient.post<DocumentUploadResponse>(
    '/documents/upload',
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    },
  );
  return response.data;
}

export async function analyzeDocument(
  documentId: number,
): Promise<DocumentAnalysisResponse> {
  const response = await apiClient.post<DocumentAnalysisResponse>(
    `/documents/${documentId}/analyze`,
  );
  return response.data;
}

export async function streamAnalyzeDocument(
  documentId: number,
  callbacks: {
    onStatus?: (message: string, stage?: string) => void;
    onToken?: (token: string) => void;
  },
): Promise<DocumentAnalysisResponse> {
  const baseUrl =
    import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

  const response = await fetch(`${baseUrl}/documents/${documentId}/analyze/stream`, {
    method: 'POST',
    headers: { Accept: 'text/event-stream' },
  });

  if (!response.ok || !response.body) {
    let detail = `Streaming analysis failed (HTTP ${response.status}).`;
    try {
      const errJson = (await response.json()) as { detail?: string };
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let finalResult: DocumentAnalysisResponse | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const events = buffer.split('\n\n');
    buffer = events.pop() ?? '';

    for (const rawEvent of events) {
      const lines = rawEvent.split('\n');
      let eventType = 'message';
      let dataLine = '';
      for (const line of lines) {
        if (line.startsWith('event:')) eventType = line.slice(6).trim();
        if (line.startsWith('data:')) dataLine += line.slice(5).trim();
      }
      if (!dataLine) continue;
      const parsed = JSON.parse(dataLine);

      if (eventType === 'status' && parsed.message) {
        callbacks.onStatus?.(parsed.message, parsed.stage);
      } else if (eventType === 'token' && parsed.token) {
        callbacks.onToken?.(parsed.token);
      } else if (eventType === 'error') {
        throw new Error(parsed.detail || 'AI streaming analysis failed.');
      } else if (eventType === 'complete') {
        finalResult = parsed as DocumentAnalysisResponse;
      }
    }
  }

  if (!finalResult) {
    throw new Error('Stream ended before a validated analysis response was received.');
  }
  return finalResult;
}

export async function getDocumentAnalysis(
  documentId: number,
): Promise<DocumentAnalysisResponse> {
  const response = await apiClient.get<DocumentAnalysisResponse>(
    `/documents/${documentId}/analysis`,
  );
  return response.data;
}

export async function compareDocuments(
  oldFile: File,
  newFile: File,
): Promise<DocumentComparisonResponse> {
  const formData = new FormData();
  formData.append('old_file', oldFile);
  formData.append('new_file', newFile);

  const response = await apiClient.post<DocumentComparisonResponse>(
    '/documents/compare',
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    },
  );
  return response.data;
}
