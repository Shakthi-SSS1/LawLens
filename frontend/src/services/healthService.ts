import { apiClient } from './apiClient';
import type { HealthCheckResponse } from '../types/api';

export async function getHealthStatus(): Promise<HealthCheckResponse> {
  const response = await apiClient.get<HealthCheckResponse>('/health');
  return response.data;
}
