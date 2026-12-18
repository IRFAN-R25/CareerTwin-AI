import { apiGet, apiPost } from '@/services/apiClient';
import type { SkillGapAnalysisResponse, SkillGapHistoryResponse } from '@/types/domain';

export async function fetchSkillGapAnalysis(
  careerId: string,
  signal?: AbortSignal,
): Promise<SkillGapAnalysisResponse> {
  return apiGet<SkillGapAnalysisResponse>(`/api/v1/skill-gaps/${careerId}`, { signal });
}

export async function refreshSkillGapAnalysis(
  careerId: string,
): Promise<SkillGapAnalysisResponse> {
  return apiPost<SkillGapAnalysisResponse>(`/api/v1/skill-gaps/${careerId}/refresh`);
}

export async function fetchSkillGapHistory(
  careerId?: string,
  signal?: AbortSignal,
): Promise<SkillGapHistoryResponse> {
  const qs = careerId ? `?career_id=${encodeURIComponent(careerId)}` : '';
  return apiGet<SkillGapHistoryResponse>(`/api/v1/skill-gaps/history/list${qs}`, { signal });
}
