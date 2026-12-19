import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Bot,
  MessageSquarePlus,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  Trash2,
} from 'lucide-react';
import { useSearchParams } from 'react-router-dom';
import { PageHeader } from '@/components/layout/PageHeader';
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EmptyState, ErrorState, LoadingState, PageSkeleton } from '@/components/ui/StatusStates';
import {
  deleteMentorConversation,
  fetchAIStatus,
  getMentorConversation,
  listMentorConversations,
  streamMentorMessage,
} from '@/services/mentorService';
import type {
  AIStatusResponse,
  MentorConversationSummary,
  MentorMessageView,
} from '@/types/domain';

const DEFAULT_STARTERS = [
  'Which career is suitable for me and why?',
  'What skills am I missing for my target career?',
  'What should I study today?',
  'Why did my roadmap change?',
  'How can I improve my interview performance?',
  'How can I improve my resume?',
];

function renderInlineBold(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function SafeMentorMessageContent({ content }: { content: string }) {
  const lines = content.split('\n');
  return (
    <div className="space-y-1.5 text-xs leading-relaxed sm:text-sm">
      {lines.map((rawLine, idx) => {
        const line = rawLine.trim();
        if (!line) return null;
        if (line.startsWith('- ') || line.startsWith('• ')) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-current opacity-70" />
              <span>{renderInlineBold(line.slice(2))}</span>
            </div>
          );
        }
        return <p key={idx}>{renderInlineBold(line)}</p>;
      })}
    </div>
  );
}

export function CareerMentorPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [aiStatus, setAiStatus] = useState<AIStatusResponse | null>(null);
  const [conversations, setConversations] = useState<MentorConversationSummary[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MentorMessageView[]>([]);
  const [followUps, setFollowUps] = useState<string[]>([]);
  const [draft, setDraft] = useState(() => searchParams.get('prompt') ?? '');
  const [loading, setLoading] = useState(true);
  const [loadingThread, setLoadingThread] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [streamDraftText, setStreamDraftText] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [lastFailedPrompt, setLastFailedPrompt] = useState<string | null>(null);

  const streamAbortRef = useRef<AbortController | null>(null);

  const loadWorkspace = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const [statusRes, listRes] = await Promise.all([
        fetchAIStatus(signal),
        listMentorConversations(signal),
      ]);
      setAiStatus(statusRes);
      setConversations(listRes.conversations);
      const firstId = listRes.conversations[0]?.conversation_id ?? null;
      if (firstId) {
        const detail = await getMentorConversation(firstId, signal);
        setActiveConversationId(detail.conversation_id);
        setMessages(detail.messages);
      } else {
        setActiveConversationId(null);
        setMessages([]);
      }
    } catch (err: unknown) {
      if (err instanceof Error && err.name === 'AbortError') return;
      setErrorMsg(err instanceof Error ? err.message : 'Unable to load Career Mentor.');
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const prefill = searchParams.get('prompt');
    if (prefill) {
      setDraft(prefill);
      setActiveConversationId(null);
      setMessages([]);
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  useEffect(() => {
    const controller = new AbortController();
    void loadWorkspace(controller.signal);
    return () => {
      controller.abort();
      streamAbortRef.current?.abort();
    };
  }, [loadWorkspace]);

  const handleSelectConversation = async (conversationId: string) => {
    setLoadingThread(true);
    setErrorMsg(null);
    try {
      const detail = await getMentorConversation(conversationId);
      setActiveConversationId(detail.conversation_id);
      setMessages(detail.messages);
      setFollowUps([]);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not load conversation thread.');
    } finally {
      setLoadingThread(false);
    }
  };

  const handleNewConversation = () => {
    streamAbortRef.current?.abort();
    setStreaming(false);
    setStreamDraftText('');
    setActiveConversationId(null);
    setMessages([]);
    setFollowUps([]);
    setErrorMsg(null);
    setLastFailedPrompt(null);
  };

  const handleDeleteConversation = async (conversationId: string) => {
    try {
      await deleteMentorConversation(conversationId);
      setConversations((prev) => prev.filter((c) => c.conversation_id !== conversationId));
      if (activeConversationId === conversationId) {
        setActiveConversationId(null);
        setMessages([]);
        setFollowUps([]);
      }
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to delete conversation.');
    }
  };

  const handleCancelGeneration = () => {
    streamAbortRef.current?.abort();
    streamAbortRef.current = null;
    setStreaming(false);
    setStreamDraftText('');
  };

  const handleSend = async (explicitText?: string) => {
    const textToSend = (explicitText ?? draft).trim();
    if (textToSend.length < 2 || streaming) return;

    const controller = new AbortController();
    streamAbortRef.current = controller;
    setStreaming(true);
    setStreamDraftText('');
    setErrorMsg(null);
    setLastFailedPrompt(null);
    if (!explicitText) {
      setDraft('');
    }

    const optimisticUserMsg: MentorMessageView = {
      message_id: `pending-${String(Date.now())}`,
      role: 'user',
      content: textToSend,
      ai_mode: 'rule_based',
      mode_label: 'Student Question',
      cited_evidence: [],
      limitations: '',
      fallback_used: false,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      await streamMentorMessage(
        { message: textToSend, conversation_id: activeConversationId },
        {
          signal: controller.signal,
          onDelta: (chunk) => {
            setStreamDraftText((prev) => prev + chunk);
          },
          onDone: (final) => {
            setActiveConversationId(final.conversation_id);
            setMessages((prev) => {
              const withoutPending = prev.filter((m) => m.message_id !== optimisticUserMsg.message_id);
              return [...withoutPending, final.user_message, final.assistant_message];
            });
            setFollowUps(final.suggested_follow_ups);
          },
        },
      );

      const [listRes, statusRes] = await Promise.all([
        listMentorConversations(),
        fetchAIStatus(),
      ]);
      setConversations(listRes.conversations);
      setAiStatus(statusRes);
    } catch (err: unknown) {
      setMessages((prev) => prev.filter((m) => m.message_id !== optimisticUserMsg.message_id));
      if (err instanceof Error && err.name === 'AbortError') {
        setErrorMsg('Response generation was cancelled.');
      } else {
        setLastFailedPrompt(textToSend);
        setErrorMsg(
          err instanceof Error ? err.message : 'Career Mentor failed to generate a response.',
        );
      }
    } finally {
      setStreaming(false);
      setStreamDraftText('');
      streamAbortRef.current = null;
    }
  };

  if (loading) {
    return <PageSkeleton label="Initializing AI Career Mentor workspace..." />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Career Mentor"
        description="Context-aware career guidance grounded strictly in your verified assessments, skill gaps, roadmap, mock interviews, and sanitized resume metrics."
        badgeText={aiStatus ? aiStatus.mode_label : 'Rule-based analysis'}
        badgeVariant={aiStatus?.is_live_ai ? 'ai' : aiStatus?.is_simulated ? 'royal' : 'neutral'}
        actions={
          <Button variant="outline" size="sm" onClick={handleNewConversation}>
            <MessageSquarePlus className="mr-1.5 h-4 w-4" aria-hidden="true" />
            New Conversation
          </Button>
        }
      />

      {/* Advisory & Grounding Banner */}
      <Card className="border-ai-200 bg-ai-50/40">
        <CardContent className="flex flex-col gap-2 p-3.5 text-xs text-navy-900 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-ai-700" aria-hidden="true" />
            <div>
              <p className="font-semibold">
                Grounded &amp; Read-Only Guidance — {aiStatus?.limitations ?? 'Local verification active.'}
              </p>
              <p className="mt-0.5 text-slate-600">
                Mentor answers reference verified records only and cannot alter assessment scores or roadmap completion automatically.
              </p>
            </div>
          </div>
          {aiStatus && (
            <div className="shrink-0">
              <AIModeBadge mode={aiStatus.mode} label={aiStatus.mode_label} />
              <p className="mt-1 text-right text-[11px] tabular-nums text-slate-500">
                Model: <code className="font-mono">{aiStatus.model}</code> • Daily AI usage:{' '}
                {String(aiStatus.requests_today)} / {String(aiStatus.daily_limit)}
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      {errorMsg && (
        <div className="space-y-2">
          <ErrorState title="Mentor Notice" message={errorMsg} />
          {lastFailedPrompt && (
            <div className="flex justify-end">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  void handleSend(lastFailedPrompt);
                }}
              >
                <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                Retry Failed Request
              </Button>
            </div>
          )}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Saved Conversations List */}
        <Card className="lg:col-span-4">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <CardTitle className="text-base">Conversations</CardTitle>
              <Badge variant="neutral">{String(conversations.length)}</Badge>
            </div>
            <CardDescription>Persisted strictly inside your account workspace.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {conversations.length === 0 ? (
              <p className="rounded-lg border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500">
                Ask your first question on the right to start a saved Mentor thread.
              </p>
            ) : (
              conversations.map((conv) => {
                const isActive = conv.conversation_id === activeConversationId;
                return (
                  <div
                    key={conv.conversation_id}
                    className={`flex items-center justify-between gap-2 rounded-lg border p-2.5 text-xs transition-colors ${
                      isActive
                        ? 'border-royal-600 bg-royal-50/50 text-navy-900'
                        : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => {
                        void handleSelectConversation(conv.conversation_id);
                      }}
                      className="min-w-0 flex-1 text-left"
                    >
                      <p className="truncate font-semibold">{conv.title}</p>
                      <p className="mt-0.5 text-[11px] text-slate-500">
                        {new Date(conv.updated_at).toLocaleString()}
                      </p>
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete conversation ${conv.title}`}
                      onClick={() => {
                        void handleDeleteConversation(conv.conversation_id);
                      }}
                      className="rounded p-1.5 text-slate-400 transition-colors hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>

        {/* Chat Thread & Composer */}
        <Card className="flex flex-col lg:col-span-8">
          <CardHeader className="border-b border-slate-100 pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bot className="h-5 w-5 text-ai-600" aria-hidden="true" />
                <CardTitle className="text-base">Grounded Mentor Thread</CardTitle>
              </div>
              {aiStatus && <AIModeBadge mode={aiStatus.mode} label={aiStatus.mode_label} />}
            </div>
          </CardHeader>

          <CardContent className="flex flex-1 flex-col gap-4 p-4">
            {loadingThread ? (
              <LoadingState label="Loading conversation history..." />
            ) : messages.length === 0 && !streaming ? (
              <div className="space-y-4 py-4">
                <EmptyState
                  title="Ask your Career Mentor"
                  description="Select a suggested prompt below or ask about your recommended career, missing skills, roadmap changes, interview prep, or resume."
                  icon={<Sparkles className="h-5 w-5" aria-hidden="true" />}
                />
                <div className="flex flex-wrap gap-2">
                  {DEFAULT_STARTERS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => {
                        void handleSend(q);
                      }}
                      className="rounded-full border border-ai-200 bg-ai-50/50 px-3 py-1.5 text-xs font-medium text-navy-900 transition-colors hover:border-ai-400 hover:bg-ai-100/60"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="max-h-[460px] space-y-3 overflow-y-auto pr-1">
                {messages.map((msg) => (
                  <div
                    key={msg.message_id}
                    className={`rounded-xl border p-3.5 text-sm ${
                      msg.role === 'user'
                        ? 'ml-6 border-navy-200 bg-navy-900 text-white sm:ml-14'
                        : 'mr-2 border-slate-200 bg-slate-50/80 text-slate-800 sm:mr-10'
                    }`}
                  >
                    <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-wide opacity-80">
                        {msg.role === 'user' ? 'You' : 'CareerTwin Mentor'}
                      </span>
                      {msg.role === 'assistant' && (
                        <AIModeBadge
                          mode={msg.ai_mode}
                          label={msg.mode_label}
                          fallbackUsed={msg.fallback_used}
                        />
                      )}
                    </div>
                    <SafeMentorMessageContent content={msg.content} />
                    {msg.role === 'assistant' && msg.cited_evidence.length > 0 && (
                      <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-slate-200 pt-2">
                        <span className="text-[11px] font-semibold text-slate-500">
                          Grounded Evidence:
                        </span>
                        {msg.cited_evidence.map((ev) => (
                          <Badge key={ev.evidence_id} variant="royal">
                            {ev.label}
                          </Badge>
                        ))}
                      </div>
                    )}
                    {msg.role === 'assistant' && msg.limitations && (
                      <p className="mt-1.5 text-[11px] italic text-slate-500">{msg.limitations}</p>
                    )}
                  </div>
                ))}

                {streaming && (
                  <div className="mr-2 rounded-xl border border-ai-200 bg-ai-50/40 p-3.5 text-sm text-navy-900 sm:mr-10">
                    <div className="mb-1.5 flex items-center gap-2 text-[11px] font-semibold text-ai-700">
                      <Sparkles className="h-3.5 w-3.5 animate-pulse" aria-hidden="true" />
                      <span>Generating grounded guidance...</span>
                    </div>
                    {streamDraftText ? (
                      <p className="whitespace-pre-wrap text-xs leading-relaxed sm:text-sm">
                        {streamDraftText}
                      </p>
                    ) : (
                      <div className="flex items-center gap-1.5 py-1 text-xs text-slate-600">
                        <span className="inline-flex gap-1" aria-hidden="true">
                          <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ai-600 [animation-delay:0ms]" />
                          <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ai-600 [animation-delay:150ms]" />
                          <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ai-600 [animation-delay:300ms]" />
                        </span>
                        <span>Consulting your verified student profile...</span>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {followUps.length > 0 && !streaming && (
              <div className="flex flex-wrap gap-1.5 border-t border-slate-100 pt-2.5">
                {followUps.map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => {
                      void handleSend(f);
                    }}
                    className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-royal-500 hover:text-royal-700"
                  >
                    {f}
                  </button>
                ))}
              </div>
            )}

            <div className="mt-auto space-y-2 border-t border-slate-100 pt-3">
              <label htmlFor="mentor-question-input" className="sr-only">
                Ask Career Mentor
              </label>
              <textarea
                id="mentor-question-input"
                rows={3}
                maxLength={1500}
                value={draft}
                onChange={(e) => {
                  setDraft(e.target.value);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void handleSend();
                  }
                }}
                placeholder="Ask about your career match, skill gaps, study plan today, mock interview feedback, or resume..."
                className="w-full rounded-lg border border-slate-300 p-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] text-slate-500">
                  {String(draft.length)} / 1,500 characters
                </span>
                <div className="flex gap-2">
                  {streaming ? (
                    <Button variant="outline" size="sm" onClick={handleCancelGeneration}>
                      <Square className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                      Stop Generation
                    </Button>
                  ) : (
                    <Button
                      variant="ai"
                      size="sm"
                      disabled={draft.trim().length < 2}
                      onClick={() => {
                        void handleSend();
                      }}
                    >
                      <Send className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                      Ask Mentor
                    </Button>
                  )}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
