import { apiDelete, apiGet, apiPost, apiPut } from '@/services/apiClient';
import type {
  CareerCatalogResponse,
  CareerCompareResponse,
  CareerDetailResponse,
  RecommendationHistoryResponse,
  RecommendationListResponse,
  SavedCareerEntry,
  SavedCareersResponse,
  StudentCareerProfileRequest,
  StudentCareerProfileResponse,
} from '@/types/domain';

export async function fetchCareerProfile(
  signal?: AbortSignal,
): Promise<StudentCareerProfileResponse> {
  return apiGet<StudentCareerProfileResponse>('/api/v1/profile', { signal });
}

export async function saveCareerProfile(
  payload: StudentCareerProfileRequest,
): Promise<StudentCareerProfileResponse> {
  return apiPut<StudentCareerProfileResponse>('/api/v1/profile', payload);
}

export async function fetchCareerCatalog(
  params?: { domain?: string; search?: string },
  signal?: AbortSignal,
): Promise<CareerCatalogResponse> {
  const query = new URLSearchParams();
  if (params?.domain && params.domain !== 'All') {
    query.set('domain', params.domain);
  }
  if (params?.search?.trim()) {
    query.set('search', params.search.trim());
  }
  const qs = query.toString();
  const path = qs ? `/api/v1/careers?${qs}` : '/api/v1/careers';
  return apiGet<CareerCatalogResponse>(path, { signal });
}

export async function fetchCareerDetail(
  careerId: string,
  signal?: AbortSignal,
): Promise<CareerDetailResponse> {
  return apiGet<CareerDetailResponse>(`/api/v1/careers/${careerId}`, { signal });
}

export async function fetchRecommendations(
  signal?: AbortSignal,
): Promise<RecommendationListResponse> {
  return apiGet<RecommendationListResponse>('/api/v1/recommendations', { signal });
}

export async function refreshRecommendations(): Promise<RecommendationListResponse> {
  return apiPost<RecommendationListResponse>('/api/v1/recommendations/refresh');
}

export async function fetchRecommendationHistory(
  signal?: AbortSignal,
): Promise<RecommendationHistoryResponse> {
  return apiGet<RecommendationHistoryResponse>('/api/v1/recommendations/history', { signal });
}

export async function compareCareers(careerIds: string[]): Promise<CareerCompareResponse> {
  return apiPost<CareerCompareResponse>('/api/v1/careers/compare', {
    career_ids: careerIds,
  });
}

export async function fetchSavedCareers(signal?: AbortSignal): Promise<SavedCareersResponse> {
  return apiGet<SavedCareersResponse>('/api/v1/careers/saved/list', { signal });
}

export async function savePreferredCareer(
  careerId: string,
  notes = '',
): Promise<SavedCareerEntry> {
  return apiPost<SavedCareerEntry>('/api/v1/careers/saved', {
    career_id: careerId,
    notes,
  });
}

export async function removeSavedCareer(careerId: string): Promise<void> {
  await apiDelete(`/api/v1/careers/saved/${careerId}`);
}
