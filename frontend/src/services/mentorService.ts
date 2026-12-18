import { env } from '@/config/env';
import { apiDelete, apiGet, apiPost, getAuthAccessToken } from '@/services/apiClient';
import type {
  AIStatusResponse,
  AIUsageSummaryResponse,
  MentorChatResponse,
  MentorConversationDetail,
  MentorConversationListResponse,
} from '@/types/domain';

export async function fetchAIStatus(signal?: AbortSignal): Promise<AIStatusResponse> {
  return apiGet<AIStatusResponse>('/api/v1/ai/status', { signal });
}

export async function fetchAIUsage(signal?: AbortSignal): Promise<AIUsageSummaryResponse> {
  return apiGet<AIUsageSummaryResponse>('/api/v1/ai/usage', { signal });
}

export async function listMentorConversations(
  signal?: AbortSignal,
): Promise<MentorConversationListResponse> {
  return apiGet<MentorConversationListResponse>('/api/v1/mentor/conversations', { signal });
}

export async function getMentorConversation(
  conversationId: string,
  signal?: AbortSignal,
): Promise<MentorConversationDetail> {
  return apiGet<MentorConversationDetail>(`/api/v1/mentor/conversations/${conversationId}`, {
    signal,
  });
}

export async function sendMentorMessage(
  payload: { message: string; conversation_id?: string | null },
  signal?: AbortSignal,
): Promise<MentorChatResponse> {
  return apiPost<MentorChatResponse>('/api/v1/mentor/chat', payload, { signal });
}

export async function deleteMentorConversation(
  conversationId: string,
): Promise<{ deleted: boolean; conversation_id: string }> {
  return apiDelete<{ deleted: boolean; conversation_id: string }>(
    `/api/v1/mentor/conversations/${conversationId}`,
  );
}

export async function streamMentorMessage(
  payload: { message: string; conversation_id?: string | null },
  handlers: {
    onDelta: (chunk: string) => void;
    onDone: (final: MentorChatResponse) => void;
    signal?: AbortSignal;
  },
): Promise<void> {
  const token = getAuthAccessToken();
  const headers: Record<string, string> = {
    Accept: 'text/event-stream',
    'Content-Type': 'application/json',
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${env.apiBaseUrl}/api/v1/mentor/chat/stream`, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
    signal: handlers.signal,
  });

  if (!response.ok) {
    const errText = await response.text().catch(() => '');
    throw new Error(errText || `Mentor stream failed (${String(response.status)})`);
  }

  const contentType = response.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    const jsonRes = (await response.json()) as MentorChatResponse;
    handlers.onDone(jsonRes);
    return;
  }

  if (!response.body) {
    const fallback = await sendMentorMessage(payload, handlers.signal);
    handlers.onDone(fallback);
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let currentEvent = 'delta';

  let readResult = await reader.read();
  while (!readResult.done) {
    buffer += decoder.decode(readResult.value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() ?? '';

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) {
        currentEvent = 'delta';
        continue;
      }
      if (line.startsWith('event:')) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        const jsonPart = line.slice(5).trim();
        if (!jsonPart) continue;
        const parsed = JSON.parse(jsonPart) as { text?: string } & MentorChatResponse;
        if (currentEvent === 'done') {
          handlers.onDone(parsed);
        } else if (parsed.text) {
          handlers.onDelta(parsed.text);
        }
      }
    }
    readResult = await reader.read();
  }
}
