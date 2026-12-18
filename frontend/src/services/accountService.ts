import { apiDelete, apiGet, apiPost, apiPut } from '@/services/apiClient';

export interface AccountProfileResponse {
  user_id: string;
  email: string | null;
  email_verified: boolean;
  display_name: string;
  daily_learning_minutes: number;
  weekly_digest_enabled: boolean;
  telemetry_opt_in: boolean;
  auth_mode: string;
  updated_at: string;
}

export interface UpdateAccountProfilePayload {
  display_name: string;
  daily_learning_minutes: number;
  weekly_digest_enabled: boolean;
  telemetry_opt_in: boolean;
}

export interface ImportWorkspacePayload {
  source_client_id: string;
  proof_session_id: string;
  proof_session_token: string;
  consent_confirmed: boolean;
}

export interface ImportWorkspaceResponse {
  imported: boolean;
  source_client_id: string;
  target_user_id: string;
  imported_counts: Record<string, number>;
  source_preserved: boolean;
  imported_at: string;
}

export async function fetchAccountProfile(
  signal?: AbortSignal,
): Promise<AccountProfileResponse> {
  return apiGet<AccountProfileResponse>('/api/v1/account/profile', { signal });
}

export async function updateAccountProfile(
  payload: UpdateAccountProfilePayload,
): Promise<AccountProfileResponse> {
  return apiPut<AccountProfileResponse>('/api/v1/account/profile', payload);
}

export async function exportAccountData(): Promise<Record<string, unknown>> {
  return apiGet<Record<string, unknown>>('/api/v1/account/export');
}

export async function importAnonymousWorkspace(
  payload: ImportWorkspacePayload,
): Promise<ImportWorkspaceResponse> {
  return apiPost<ImportWorkspaceResponse>('/api/v1/account/import-workspace', payload);
}

export async function deleteAccount(confirmationPhrase: string): Promise<{ deleted: boolean }> {
  return apiDelete<{ deleted: boolean }>('/api/v1/account', {
    confirmation_phrase: confirmationPhrase,
  });
}
