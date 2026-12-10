export interface HealthCheckResponse {
  status: string;
  app_name: string;
  version: string;
  database: string;
  ollama: string;
  ollama_model: string;
}

export interface DocumentSummary {
  id: number;
  title: string;
  filename: string;
  status: string;
  created_at: string;
}
