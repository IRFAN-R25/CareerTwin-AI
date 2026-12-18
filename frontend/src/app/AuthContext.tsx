import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { AuthContext, type AuthContextValue } from '@/app/authContextDef';
import { getSupabaseClient } from '@/lib/supabaseClient';
import { SESSION_EXPIRED_EVENT } from '@/services/apiClient';
import {
  authService,
  setActiveAccessToken,
  type AuthSession,
  type CompletePasswordResetPayload,
  type PasswordResetRequest,
  type SignInCredentials,
  type SignUpPayload,
  type VerifyEmailPayload,
} from '@/services/authService';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<'loading' | 'authenticated' | 'unauthenticated'>('loading');
  const [session, setSession] = useState<AuthSession | null>(null);
  const [sessionExpiredNotice, setSessionExpiredNotice] = useState<string | null>(null);
  const authMode = authService.getMode();

  const restore = useCallback(async () => {
    setStatus('loading');
    const restored = await authService.restoreSession();
    if (restored) {
      setSession(restored);
      setStatus('authenticated');
    } else {
      setSession(null);
      setStatus('unauthenticated');
    }
  }, []);

  useEffect(() => {
    void restore();

    const supabase = getSupabaseClient();
    const subscription = supabase?.auth.onAuthStateChange((_event, sbSession) => {
      if (sbSession?.user) {
        const nextSession: AuthSession = {
          accessToken: sbSession.access_token,
          expiresAtMs:
            (sbSession.expires_at ?? Math.floor(Date.now() / 1000) + 3600) * 1000,
          user: {
            userId: sbSession.user.id,
            email: sbSession.user.email ?? '',
            fullName:
              (typeof (sbSession.user.user_metadata as Record<string, unknown> | undefined)
                ?.full_name === 'string'
                ? (sbSession.user.user_metadata as Record<string, string>).full_name
                : '') ||
              sbSession.user.email ||
              'Student',
            emailVerified: Boolean(sbSession.user.email_confirmed_at),
            authMode: 'supabase',
          },
        };
        setActiveAccessToken(nextSession.accessToken);
        setSession(nextSession);
        setStatus('authenticated');
      } else {
        setActiveAccessToken(null);
        setSession(null);
        setStatus('unauthenticated');
      }
    }).data.subscription;

    const handleExpired = () => {
      void authService.signOut().finally(() => {
        setSession(null);
        setStatus('unauthenticated');
        setSessionExpiredNotice('Your session has expired or was signed out. Please sign in again.');
      });
    };

    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired);
    return () => {
      subscription?.unsubscribe();
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired);
    };
  }, [restore]);

  const signIn = useCallback(async (credentials: SignInCredentials) => {
    const result = await authService.signIn(credentials);
    if (result.success && result.session) {
      setSession(result.session);
      setStatus('authenticated');
      setSessionExpiredNotice(null);
    }
    return result;
  }, []);

  const signUp = useCallback(async (payload: SignUpPayload) => {
    const result = await authService.signUp(payload);
    if (result.success && result.session) {
      setSession(result.session);
      setStatus('authenticated');
      setSessionExpiredNotice(null);
    }
    return result;
  }, []);

  const verifyEmail = useCallback(async (payload: VerifyEmailPayload) => {
    return authService.verifyEmail(payload);
  }, []);

  const requestPasswordReset = useCallback(async (payload: PasswordResetRequest) => {
    return authService.requestPasswordReset(payload);
  }, []);

  const resetPassword = useCallback(async (payload: CompletePasswordResetPayload) => {
    return authService.resetPassword(payload);
  }, []);

  const signOut = useCallback(async () => {
    await authService.signOut();
    setSession(null);
    setStatus('unauthenticated');
  }, []);

  const clearSessionExpiredNotice = useCallback(() => {
    setSessionExpiredNotice(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      session,
      authMode,
      sessionExpiredNotice,
      clearSessionExpiredNotice,
      signIn,
      signUp,
      verifyEmail,
      requestPasswordReset,
      resetPassword,
      signOut,
      refreshSession: restore,
    }),
    [
      status,
      session,
      authMode,
      sessionExpiredNotice,
      clearSessionExpiredNotice,
      signIn,
      signUp,
      verifyEmail,
      requestPasswordReset,
      resetPassword,
      signOut,
      restore,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
