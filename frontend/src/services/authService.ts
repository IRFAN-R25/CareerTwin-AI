import { env } from '@/config/env';
import { getSupabaseClient } from '@/lib/supabaseClient';
import {
  apiGet,
  apiPost,
  setAuthAccessTokenProvider,
} from '@/services/apiClient';

const ISOLATED_AUTH_STORAGE_KEY = 'careertwin_isolated_auth_session';

export interface SignInCredentials {
  email: string;
  password: string;
}

export interface SignUpPayload {
  fullName: string;
  email: string;
  password: string;
}

export interface VerifyEmailPayload {
  email: string;
  token: string;
}

export interface PasswordResetRequest {
  email: string;
}

export interface CompletePasswordResetPayload {
  email?: string;
  token?: string;
  newPassword: string;
}

export interface AuthenticatedSessionUser {
  userId: string;
  email: string;
  fullName: string;
  emailVerified: boolean;
  authMode: 'supabase' | 'isolated_test';
}

export interface AuthSession {
  accessToken: string;
  expiresAtMs: number;
  user: AuthenticatedSessionUser;
}

export interface AuthOperationResult {
  success: boolean;
  requiresEmailVerification?: boolean;
  verificationTokenPreview?: string;
  resetTokenPreview?: string;
  session?: AuthSession;
  message: string;
}

function readStoredIsolatedSession(): AuthSession | null {
  try {
    const raw = window.localStorage.getItem(ISOLATED_AUTH_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AuthSession;
    if (!parsed.accessToken || parsed.expiresAtMs <= Date.now()) {
      window.localStorage.removeItem(ISOLATED_AUTH_STORAGE_KEY);
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

function writeStoredIsolatedSession(session: AuthSession | null): void {
  try {
    if (session === null) {
      window.localStorage.removeItem(ISOLATED_AUTH_STORAGE_KEY);
    } else {
      window.localStorage.setItem(ISOLATED_AUTH_STORAGE_KEY, JSON.stringify(session));
    }
  } catch {
    // Ignore restricted browser storage environments.
  }
}

let inMemoryAccessToken: string | null = null;

setAuthAccessTokenProvider(() => {
  if (inMemoryAccessToken) {
    return inMemoryAccessToken;
  }
  const stored = readStoredIsolatedSession();
  return stored?.accessToken ?? null;
});

export function setActiveAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
}

interface BackendAuthLoginResponse {
  access_token: string;
  expires_in: number;
  user: {
    user_id: string;
    email: string;
    full_name: string;
    email_verified: boolean;
  };
}

interface BackendRegisterResponse {
  email: string;
  requires_email_verification: boolean;
  verification_token_preview?: string;
  message: string;
}

interface BackendForgotPasswordResponse {
  requested: boolean;
  reset_token_preview?: string;
  message: string;
}

interface BackendSessionVerifyResponse {
  user_id: string;
  email: string | null;
  full_name: string;
  email_verified: boolean;
  auth_mode: 'supabase' | 'isolated_test';
}

export const authService = {
  getMode(): 'supabase' | 'isolated_test' {
    return env.supabaseConfigured ? 'supabase' : 'isolated_test';
  },

  async restoreSession(): Promise<AuthSession | null> {
    const supabase = getSupabaseClient();
    if (supabase) {
      const { data, error } = await supabase.auth.getSession();
      if (error || !data.session?.user) {
        setActiveAccessToken(null);
        return null;
      }
      const s = data.session;
      const session: AuthSession = {
        accessToken: s.access_token,
        expiresAtMs: (s.expires_at ?? Math.floor(Date.now() / 1000) + 3600) * 1000,
        user: {
          userId: s.user.id,
          email: s.user.email ?? '',
          fullName:
            (typeof (s.user.user_metadata as Record<string, unknown> | undefined)?.full_name ===
            'string'
              ? (s.user.user_metadata as Record<string, string>).full_name
              : '') ||
            s.user.email ||
            'Student',
          emailVerified: Boolean(s.user.email_confirmed_at),
          authMode: 'supabase',
        },
      };
      setActiveAccessToken(session.accessToken);
      return session;
    }

    const stored = readStoredIsolatedSession();
    if (!stored) {
      setActiveAccessToken(null);
      return null;
    }

    setActiveAccessToken(stored.accessToken);
    try {
      const verified = await apiGet<BackendSessionVerifyResponse>('/api/v1/auth/session');
      const refreshed: AuthSession = {
        ...stored,
        user: {
          userId: verified.user_id,
          email: verified.email ?? stored.user.email,
          fullName: verified.full_name || stored.user.fullName,
          emailVerified: verified.email_verified,
          authMode: 'isolated_test',
        },
      };
      writeStoredIsolatedSession(refreshed);
      return refreshed;
    } catch {
      writeStoredIsolatedSession(null);
      setActiveAccessToken(null);
      return null;
    }
  },

  async signUp(payload: SignUpPayload): Promise<AuthOperationResult> {
    const supabase = getSupabaseClient();
    if (supabase) {
      const redirectUrl =
        typeof window !== 'undefined' ? `${window.location.origin}/auth/sign-in` : undefined;
      const { data, error } = await supabase.auth.signUp({
        email: payload.email.trim(),
        password: payload.password,
        options: {
          data: { full_name: payload.fullName.trim() },
          emailRedirectTo: redirectUrl,
        },
      });
      if (error) {
        return { success: false, message: error.message };
      }
      if (data.session && data.user) {
        const session: AuthSession = {
          accessToken: data.session.access_token,
          expiresAtMs:
            (data.session.expires_at ?? Math.floor(Date.now() / 1000) + 3600) * 1000,
          user: {
            userId: data.user.id,
            email: data.user.email ?? payload.email.trim(),
            fullName: payload.fullName.trim(),
            emailVerified: Boolean(data.user.email_confirmed_at),
            authMode: 'supabase',
          },
        };
        setActiveAccessToken(session.accessToken);
        return {
          success: true,
          session,
          message: 'Account created and signed in via Supabase Auth.',
        };
      }
      return {
        success: true,
        requiresEmailVerification: true,
        message: 'Check your email inbox to confirm your Supabase account before signing in.',
      };
    }

    const res = await apiPost<BackendRegisterResponse>(
      '/api/v1/auth/register',
      {
        full_name: payload.fullName.trim(),
        email: payload.email.trim(),
        password: payload.password,
      },
      { skipAuthHeader: true },
    );
    return {
      success: true,
      requiresEmailVerification: res.requires_email_verification,
      verificationTokenPreview: res.verification_token_preview,
      message: res.message,
    };
  },

  async verifyEmail(payload: VerifyEmailPayload): Promise<AuthOperationResult> {
    if (getSupabaseClient()) {
      return {
        success: true,
        message: 'Click the confirmation link sent to your email address.',
      };
    }
    const res = await apiPost<{ verified: boolean; message: string }>(
      '/api/v1/auth/verify-email',
      { email: payload.email.trim(), token: payload.token.trim() },
      { skipAuthHeader: true },
    );
    return { success: res.verified, message: res.message };
  },

  async signIn(credentials: SignInCredentials): Promise<AuthOperationResult> {
    const supabase = getSupabaseClient();
    if (supabase) {
      const { data, error } = await supabase.auth.signInWithPassword({
        email: credentials.email.trim(),
        password: credentials.password,
      });
      if (error) {
        return {
          success: false,
          message: error.message,
        };
      }
      const sbUser = data.user;
      const sbSession = data.session;
      const session: AuthSession = {
        accessToken: sbSession.access_token,
        expiresAtMs: (sbSession.expires_at ?? Math.floor(Date.now() / 1000) + 3600) * 1000,
        user: {
          userId: sbUser.id,
          email: sbUser.email ?? credentials.email.trim(),
          fullName:
            (typeof (sbUser.user_metadata as Record<string, unknown> | undefined)?.full_name ===
            'string'
              ? (sbUser.user_metadata as Record<string, string>).full_name
              : '') ||
            sbUser.email ||
            'Student',
          emailVerified: Boolean(sbUser.email_confirmed_at),
          authMode: 'supabase',
        },
      };
      setActiveAccessToken(session.accessToken);
      return { success: true, session, message: 'Signed in via Supabase Auth.' };
    }

    const res = await apiPost<BackendAuthLoginResponse>(
      '/api/v1/auth/login',
      {
        email: credentials.email.trim(),
        password: credentials.password,
      },
      { skipAuthHeader: true },
    );
    const session: AuthSession = {
      accessToken: res.access_token,
      expiresAtMs: Date.now() + res.expires_in * 1000,
      user: {
        userId: res.user.user_id,
        email: res.user.email,
        fullName: res.user.full_name,
        emailVerified: res.user.email_verified,
        authMode: 'isolated_test',
      },
    };
    setActiveAccessToken(session.accessToken);
    writeStoredIsolatedSession(session);
    return {
      success: true,
      session,
      message: 'Signed in via isolated RSA-JWKS authentication.',
    };
  },

  async requestPasswordReset(payload: PasswordResetRequest): Promise<AuthOperationResult> {
    const supabase = getSupabaseClient();
    if (supabase) {
      const redirectTo =
        typeof window !== 'undefined'
          ? `${window.location.origin}/auth/reset-password`
          : undefined;
      const { error } = await supabase.auth.resetPasswordForEmail(payload.email.trim(), {
        redirectTo,
      });
      if (error) {
        return { success: false, message: error.message };
      }
      return {
        success: true,
        message: 'If that email exists, a Supabase password reset link has been dispatched.',
      };
    }

    const res = await apiPost<BackendForgotPasswordResponse>(
      '/api/v1/auth/forgot-password',
      { email: payload.email.trim() },
      { skipAuthHeader: true },
    );
    return {
      success: true,
      resetTokenPreview: res.reset_token_preview,
      message: res.message,
    };
  },

  async resetPassword(payload: CompletePasswordResetPayload): Promise<AuthOperationResult> {
    const supabase = getSupabaseClient();
    if (supabase) {
      const { error } = await supabase.auth.updateUser({ password: payload.newPassword });
      if (error) {
        return { success: false, message: error.message };
      }
      return { success: true, message: 'Password updated cleanly. You can sign in now.' };
    }

    const res = await apiPost<{ reset: boolean; message: string }>(
      '/api/v1/auth/reset-password',
      {
        email: (payload.email ?? '').trim(),
        token: (payload.token ?? '').trim(),
        new_password: payload.newPassword,
      },
      { skipAuthHeader: true },
    );
    return { success: res.reset, message: res.message };
  },

  async signOut(): Promise<void> {
    const supabase = getSupabaseClient();
    if (supabase) {
      await supabase.auth.signOut();
      setActiveAccessToken(null);
      return;
    }

    try {
      if (inMemoryAccessToken || readStoredIsolatedSession()) {
        await apiPost('/api/v1/auth/logout');
      }
    } catch {
      // Ignore network/401 errors during cleanup logout.
    } finally {
      writeStoredIsolatedSession(null);
      setActiveAccessToken(null);
    }
  },
};
