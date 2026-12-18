const CLIENT_ID_STORAGE_KEY = 'careertwin_dev_client_id';
const SESSION_TOKEN_MAP_KEY = 'careertwin_session_tokens';

/**
 * Legacy local anonymous workspace utilities used ONLY for optional consent-based
 * migration of pre-Phase-7 SQLite workspaces. Never sent for authenticated identity.
 */
export function getLegacyAnonymousWorkspaceId(): string | null {
  try {
    const existing = window.localStorage.getItem(CLIENT_ID_STORAGE_KEY);
    if (existing && /^[a-fA-F0-9-]{8,64}$/.test(existing)) {
      return existing;
    }
    return null;
  } catch {
    return null;
  }
}

export function getStoredLegacySessionProof(): {
  sessionId: string;
  sessionToken: string;
} | null {
  try {
    const raw = window.sessionStorage.getItem(SESSION_TOKEN_MAP_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Record<string, string>;
    const entries = Object.entries(parsed);
    if (entries.length === 0) return null;
    const [sessionId, sessionToken] = entries[0] ?? [];
    if (sessionId && sessionToken) {
      return { sessionId, sessionToken };
    }
    return null;
  } catch {
    return null;
  }
}

export function saveSessionToken(sessionId: string, token: string): void {
  try {
    const raw = window.sessionStorage.getItem(SESSION_TOKEN_MAP_KEY);
    const parsed = raw ? (JSON.parse(raw) as Record<string, string>) : {};
    parsed[sessionId] = token;
    window.sessionStorage.setItem(SESSION_TOKEN_MAP_KEY, JSON.stringify(parsed));
  } catch {
    // Ignore storage unavailability in restricted environments.
  }
}

export function getSessionToken(sessionId: string): string | null {
  try {
    const raw = window.sessionStorage.getItem(SESSION_TOKEN_MAP_KEY);
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw) as Record<string, string>;
    return parsed[sessionId] ?? null;
  } catch {
    return null;
  }
}
