import { apiGet, apiPost } from '@/services/apiClient';
import { saveSessionToken } from '@/services/clientIdentity';
import type {
  AssessmentCatalogResponse,
  AssessmentHistoryResponse,
  AssessmentResultResponse,
  DifficultyLevel,
  StartAssessmentResponse,
  StudentSkillProfileResponse,
  SubmitAnswerRequest,
  SubmitAnswerResponse,
} from '@/types/domain';

export async function fetchAssessmentCatalog(
  signal?: AbortSignal,
): Promise<AssessmentCatalogResponse> {
  return apiGet<AssessmentCatalogResponse>('/api/v1/assessments', { signal });
}

export async function startAssessmentSession(
  assessmentId: string,
  startingLevel: DifficultyLevel,
): Promise<StartAssessmentResponse> {
  const result = await apiPost<StartAssessmentResponse>('/api/v1/assessments/sessions', {
    assessment_id: assessmentId,
    starting_level: startingLevel,
  });
  saveSessionToken(result.session_id, result.session_token);
  return result;
}

export async function submitAssessmentAnswer(
  sessionId: string,
  sessionToken: string,
  payload: SubmitAnswerRequest,
): Promise<SubmitAnswerResponse> {
  return apiPost<SubmitAnswerResponse>(
    `/api/v1/assessments/sessions/${sessionId}/answer`,
    payload,
    { headers: { 'X-Session-Token': sessionToken } },
  );
}

export async function completeAssessmentSession(
  sessionId: string,
  sessionToken: string,
): Promise<AssessmentResultResponse> {
  return apiPost<AssessmentResultResponse>(
    `/api/v1/assessments/sessions/${sessionId}/complete`,
    undefined,
    { headers: { 'X-Session-Token': sessionToken } },
  );
}

export async function fetchAssessmentResults(
  sessionId: string,
  sessionToken: string,
): Promise<AssessmentResultResponse> {
  return apiGet<AssessmentResultResponse>(
    `/api/v1/assessments/sessions/${sessionId}/results`,
    { headers: { 'X-Session-Token': sessionToken } },
  );
}

export async function fetchAssessmentHistory(
  signal?: AbortSignal,
): Promise<AssessmentHistoryResponse> {
  return apiGet<AssessmentHistoryResponse>('/api/v1/assessments/history', { signal });
}

export async function fetchSkillProfile(
  signal?: AbortSignal,
): Promise<StudentSkillProfileResponse> {
  return apiGet<StudentSkillProfileResponse>('/api/v1/skills/profile', { signal });
}
