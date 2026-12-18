import { createContext } from 'react';
import type {
  AuthOperationResult,
  AuthSession,
  CompletePasswordResetPayload,
  PasswordResetRequest,
  SignInCredentials,
  SignUpPayload,
  VerifyEmailPayload,
} from '@/services/authService';

export interface AuthContextValue {
  status: 'loading' | 'authenticated' | 'unauthenticated';
  session: AuthSession | null;
  authMode: 'supabase' | 'isolated_test';
  sessionExpiredNotice: string | null;
  clearSessionExpiredNotice: () => void;
  signIn: (credentials: SignInCredentials) => Promise<AuthOperationResult>;
  signUp: (payload: SignUpPayload) => Promise<AuthOperationResult>;
  verifyEmail: (payload: VerifyEmailPayload) => Promise<AuthOperationResult>;
  requestPasswordReset: (payload: PasswordResetRequest) => Promise<AuthOperationResult>;
  resetPassword: (payload: CompletePasswordResetPayload) => Promise<AuthOperationResult>;
  signOut: () => Promise<void>;
  refreshSession: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
