import { apiGet } from '@/services/apiClient';
import type { BackendHealthPayload, BackendVersionPayload } from '@/types/domain';

export async function fetchBackendHealth(signal?: AbortSignal): Promise<BackendHealthPayload> {
  return apiGet<BackendHealthPayload>('/api/v1/health', signal);
}

export async function fetchBackendVersion(signal?: AbortSignal): Promise<BackendVersionPayload> {
  return apiGet<BackendVersionPayload>('/api/v1/version', signal);
}
