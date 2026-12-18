import { useState, type FormEvent } from 'react';
import { CheckCircle2, Lock, Mail, ShieldCheck, User } from 'lucide-react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '@/app/useAuth';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import {
  validateEmail,
  validateFullName,
  validatePassword,
  type ValidationErrors,
} from '@/schemas/validation';

export function SignUpPage() {
  const { status, authMode, signUp, verifyEmail } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [pendingVerification, setPendingVerification] = useState(false);
  const [verificationToken, setVerificationToken] = useState('');
  const [emailVerifiedDone, setEmailVerifiedDone] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [verifying, setVerifying] = useState(false);

  if (status === 'authenticated') {
    return <Navigate to="/dashboard" replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorBanner(null);
    setStatusMessage(null);

    const confirmError =
      confirmPassword !== password ? 'Passwords do not match.' : undefined;

    const nextErrors: ValidationErrors = {
      fullName: validateFullName(fullName),
      email: validateEmail(email),
      password: validatePassword(password, true),
      confirmPassword: confirmError,
    };
    setErrors(nextErrors);

    if (
      nextErrors.fullName ||
      nextErrors.email ||
      nextErrors.password ||
      nextErrors.confirmPassword
    ) {
      return;
    }

    setSubmitting(true);
    try {
      const result = await signUp({
        fullName: fullName.trim(),
        email: email.trim(),
        password,
      });
      if (!result.success) {
        setErrorBanner(result.message);
        return;
      }
      if (result.session) {
        void navigate('/onboarding', { replace: true });
        return;
      }
      setStatusMessage(result.message);
      setPendingVerification(Boolean(result.requiresEmailVerification));
      if (result.verificationTokenPreview) {
        setVerificationToken(result.verificationTokenPreview);
      }
    } catch (err: unknown) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to register account.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifyEmail = async () => {
    setErrorBanner(null);
    setVerifying(true);
    try {
      const res = await verifyEmail({
        email: email.trim(),
        token: verificationToken.trim(),
      });
      if (res.success) {
        setEmailVerifiedDone(true);
        setPendingVerification(false);
        setStatusMessage(res.message);
      } else {
        setErrorBanner(res.message);
      }
    } catch (err: unknown) {
      setErrorBanner(err instanceof Error ? err.message : 'Email verification failed.');
    } finally {
      setVerifying(false);
    }
  };

  return (
    <Card className="shadow-elevated">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle>Create your student account</CardTitle>
          <Badge variant={authMode === 'supabase' ? 'success' : 'ai'}>
            <ShieldCheck className="mr-1 h-3 w-3" aria-hidden="true" />
            {authMode === 'supabase' ? 'Supabase Auth' : 'RSA-JWKS Sandbox'}
          </Badge>
        </div>
        <CardDescription>
          Register a verified student account with row-isolated career and roadmap data.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {errorBanner && (
          <div
            role="alert"
            className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800"
          >
            {errorBanner}
          </div>
        )}

        {statusMessage && (
          <div
            role="status"
            className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-xs text-emerald-900"
          >
            {statusMessage}
          </div>
        )}

        {pendingVerification && authMode === 'isolated_test' && (
          <div className="space-y-3 rounded-lg border border-ai-200 bg-ai-50/50 p-3.5 text-xs">
            <p className="font-semibold text-navy-900">
              Email Verification Required (Isolated Local Test Inbox)
            </p>
            <p className="text-slate-600">
              Verify your email token before signing in (mirrors Supabase confirmation flow).
            </p>
            <div>
              <label htmlFor="verify-email-token" className="block font-medium text-navy-900">
                Verification Token
              </label>
              <input
                id="verify-email-token"
                type="text"
                value={verificationToken}
                onChange={(e) => {
                  setVerificationToken(e.target.value);
                }}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-mono text-xs text-slate-900"
              />
            </div>
            <Button
              type="button"
              variant="ai"
              size="sm"
              className="w-full"
              isLoading={verifying}
              onClick={() => {
                void handleVerifyEmail();
              }}
            >
              Confirm Email Verification
            </Button>
          </div>
        )}

        {emailVerifiedDone ? (
          <div className="space-y-3 rounded-lg border border-emerald-200 bg-emerald-50/40 p-4 text-center">
            <CheckCircle2 className="mx-auto h-7 w-7 text-emerald-600" aria-hidden="true" />
            <p className="text-sm font-semibold text-navy-900">Email Verified</p>
            <Link to="/auth/sign-in">
              <Button variant="primary" className="w-full">
                Proceed to Sign In
              </Button>
            </Link>
          </div>
        ) : (
          <form
            onSubmit={(e) => {
              void handleSubmit(e);
            }}
            noValidate
            className="space-y-4"
          >
            <div>
              <label htmlFor="signup-name" className="block text-sm font-medium text-navy-900">
                Full name
              </label>
              <div className="relative mt-1.5">
                <User
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="signup-name"
                  type="text"
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => {
                    setFullName(e.target.value);
                  }}
                  placeholder="Aarav Sharma"
                  aria-invalid={Boolean(errors.fullName)}
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
              </div>
              {errors.fullName && <p className="mt-1 text-xs text-rose-600">{errors.fullName}</p>}
            </div>

            <div>
              <label htmlFor="signup-email" className="block text-sm font-medium text-navy-900">
                Email address
              </label>
              <div className="relative mt-1.5">
                <Mail
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="signup-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => {
                    setEmail(e.target.value);
                  }}
                  placeholder="student@university.edu"
                  aria-invalid={Boolean(errors.email)}
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
              </div>
              {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email}</p>}
            </div>

            <div>
              <label htmlFor="signup-password" className="block text-sm font-medium text-navy-900">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="signup-password"
                  type="password"
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                  }}
                  placeholder="8+ chars with letters & numbers"
                  aria-invalid={Boolean(errors.password)}
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
              </div>
              {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password}</p>}
            </div>

            <div>
              <label
                htmlFor="signup-confirm-password"
                className="block text-sm font-medium text-navy-900"
              >
                Confirm password
              </label>
              <div className="relative mt-1.5">
                <Lock
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="signup-confirm-password"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => {
                    setConfirmPassword(e.target.value);
                  }}
                  placeholder="Re-enter password"
                  aria-invalid={Boolean(errors.confirmPassword)}
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
              </div>
              {errors.confirmPassword && (
                <p className="mt-1 text-xs text-rose-600">{errors.confirmPassword}</p>
              )}
            </div>

            <Button type="submit" variant="primary" className="w-full" isLoading={submitting}>
              Create Account
            </Button>
          </form>
        )}

        <p className="text-center text-xs text-slate-600">
          Already have an account?{' '}
          <Link to="/auth/sign-in" className="font-semibold text-royal-600 hover:text-royal-700">
            Sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
