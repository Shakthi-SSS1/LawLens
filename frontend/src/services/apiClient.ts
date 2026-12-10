import axios from 'axios';

const baseURL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export const apiClient = axios.create({
  baseURL,
  timeout: 310000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export function getApiErrorMessage(
  error: unknown,
  fallback = 'An unexpected error occurred.',
): string {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED') {
      return 'The request timed out while waiting for the backend AI service.';
    }
    if (!error.response) {
      return `Unable to connect to the LawLens AI backend (${baseURL}). Verify the FastAPI server is running.`;
    }
    const detail = (error.response.data as { detail?: string } | undefined)?.detail;
    if (detail) {
      return detail;
    }
    return `Backend returned HTTP ${error.response.status}.`;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return fallback;
}
