import { apiGet, apiPost } from '@/services/apiClient';
import type { LearningRoadmapResponse, RoadmapHistoryResponse } from '@/types/domain';

export async function fetchCurrentRoadmap(
  signal?: AbortSignal,
): Promise<LearningRoadmapResponse | null> {
  return apiGet<LearningRoadmapResponse | null>('/api/v1/roadmaps/current', { signal });
}

export async function generateRoadmap(careerId: string): Promise<LearningRoadmapResponse> {
  return apiPost<LearningRoadmapResponse>('/api/v1/roadmaps/generate', {
    career_id: careerId,
  });
}

export async function toggleRoadmapTask(
  taskId: string,
  completed: boolean,
  careerId?: string,
): Promise<LearningRoadmapResponse> {
  return apiPost<LearningRoadmapResponse>(
    `/api/v1/roadmaps/tasks/${encodeURIComponent(taskId)}`,
    { completed, career_id: careerId ?? null },
  );
}

export async function fetchRoadmapHistory(
  signal?: AbortSignal,
): Promise<RoadmapHistoryResponse> {
  return apiGet<RoadmapHistoryResponse>('/api/v1/roadmaps/history', { signal });
}
