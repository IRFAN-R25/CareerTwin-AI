import { apiGet, apiPostFormData } from '@/services/apiClient';
import type { ResumeAnalysisResponse, ResumeHistoryResponse } from '@/types/domain';

export async function analyzeResumeFile(params: {
  file: File;
  careerId: string;
  jobDescription?: string;
  aiResumeConsent?: boolean;
}): Promise<ResumeAnalysisResponse> {
  const formData = new FormData();
  formData.append('file', params.file);
  formData.append('career_id', params.careerId);
  formData.append('job_description', params.jobDescription ?? '');
  formData.append('ai_resume_consent', params.aiResumeConsent ? 'true' : 'false');

  return apiPostFormData<ResumeAnalysisResponse>('/api/v1/resumes/analyze', formData);
}

export async function fetchResumeHistory(
  signal?: AbortSignal,
): Promise<ResumeHistoryResponse> {
  return apiGet<ResumeHistoryResponse>('/api/v1/resumes/history', { signal });
}
