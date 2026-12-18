import { apiGet, apiPost } from '@/services/apiClient';
import type {
  InterviewHistoryResponse,
  InterviewMode,
  InterviewSessionDetail,
} from '@/types/domain';

export async function startInterviewSession(
  careerId: string,
  mode: InterviewMode,
): Promise<InterviewSessionDetail> {
  return apiPost<InterviewSessionDetail>('/api/v1/interviews/sessions', {
    career_id: careerId,
    mode,
  });
}

export async function submitInterviewAnswer(
  sessionId: string,
  questionId: string,
  answerText: string,
): Promise<InterviewSessionDetail> {
  return apiPost<InterviewSessionDetail>(
    `/api/v1/interviews/sessions/${encodeURIComponent(sessionId)}/answers`,
    { question_id: questionId, answer_text: answerText },
  );
}

export async function fetchInterviewSession(
  sessionId: string,
  signal?: AbortSignal,
): Promise<InterviewSessionDetail> {
  return apiGet<InterviewSessionDetail>(
    `/api/v1/interviews/sessions/${encodeURIComponent(sessionId)}`,
    { signal },
  );
}

export async function fetchInterviewHistory(
  signal?: AbortSignal,
): Promise<InterviewHistoryResponse> {
  return apiGet<InterviewHistoryResponse>('/api/v1/interviews/history', { signal });
}
