import { apiGet } from '@/services/apiClient';
import type { StudentAnalyticsOverviewResponse } from '@/types/domain';

export async function fetchAnalyticsOverview(
  signal?: AbortSignal,
): Promise<StudentAnalyticsOverviewResponse> {
  return apiGet<StudentAnalyticsOverviewResponse>('/api/v1/analytics/overview', { signal });
}
