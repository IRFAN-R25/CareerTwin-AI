export type FrontendAuthMode = 'supabase' | 'isolated_test';

export interface AppEnvConfig {
  appName: string;
  apiBaseUrl: string;
  supabaseUrl: string;
  supabasePublicKey: string;
  supabaseConfigured: boolean;
  authMode: FrontendAuthMode;
}

function normalizeUrl(raw: string | undefined, fallback: string): string {
  const trimmed = (raw ?? '').trim();
  if (!trimmed) {
    return fallback;
  }
  return trimmed.replace(/\/+$/, '');
}

const supabaseUrl = normalizeUrl(import.meta.env.VITE_SUPABASE_URL, '');
const supabasePublicKey = (
  import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ??
  import.meta.env.VITE_SUPABASE_ANON_KEY ??
  ''
).trim();
const supabaseConfigured = Boolean(supabaseUrl && supabasePublicKey);
const rawMode = (import.meta.env.VITE_AUTH_MODE ?? 'auto').trim();
const resolvedAuthMode: FrontendAuthMode =
  rawMode === 'supabase' || (rawMode === 'auto' && supabaseConfigured)
    ? 'supabase'
    : 'isolated_test';

export const env: AppEnvConfig = {
  appName: (import.meta.env.VITE_APP_NAME ?? '').trim() || 'CareerTwin AI',
  apiBaseUrl: normalizeUrl(import.meta.env.VITE_API_BASE_URL, 'http://127.0.0.1:8000'),
  supabaseUrl,
  supabasePublicKey,
  supabaseConfigured,
  authMode: resolvedAuthMode,
};
