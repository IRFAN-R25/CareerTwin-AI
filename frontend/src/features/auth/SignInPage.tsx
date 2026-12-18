import { useState, type FormEvent } from 'react';
import { Lock, Mail, ShieldCheck } from 'lucide-react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '@/app/useAuth';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { validateEmail, validatePassword, type ValidationErrors } from '@/schemas/validation';

interface LocationState {
  from?: string;
}

export function SignInPage() {
  const { status, authMode, sessionExpiredNotice, clearSessionExpiredNotice, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTarget = (location.state as LocationState | null)?.from ?? '/dashboard';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (status === 'authenticated') {
    return <Navigate to={redirectTarget} replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorBanner(null);
    clearSessionExpiredNotice();

    const nextErrors: ValidationErrors = {
      email: validateEmail(email),
      password: validatePassword(password),
    };
    setErrors(nextErrors);

    if (nextErrors.email || nextErrors.password) {
      return;
    }

    setSubmitting(true);
    try {
      const result = await signIn({ email: email.trim(), password });
      if (result.success && result.session) {
        void navigate(redirectTarget, { replace: true });
      } else {
        setErrorBanner(result.message);
      }
    } catch (err: unknown) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to sign in cleanly.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card className="shadow-elevated">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle>Sign in to CareerTwin AI</CardTitle>
          <Badge variant={authMode === 'supabase' ? 'success' : 'ai'}>
            <ShieldCheck className="mr-1 h-3 w-3" aria-hidden="true" />
            {authMode === 'supabase' ? 'Supabase Auth' : 'RSA-JWKS Sandbox'}
          </Badge>
        </div>
        <CardDescription>
          Access your protected student workspace, assessments, and career roadmap.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {sessionExpiredNotice && (
          <div
            role="alert"
            className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-xs text-amber-900"
          >
            {sessionExpiredNotice}
          </div>
        )}

        {errorBanner && (
          <div
            role="alert"
            className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800"
          >
            {errorBanner}
          </div>
        )}

        <form
          onSubmit={(e) => {
            void handleSubmit(e);
          }}
          noValidate
          className="space-y-4"
        >
          <div>
            <label htmlFor="signin-email" className="block text-sm font-medium text-navy-900">
              Email address
            </label>
            <div className="relative mt-1.5">
              <Mail
                className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="signin-email"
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
            <div className="flex items-center justify-between">
              <label htmlFor="signin-password" className="block text-sm font-medium text-navy-900">
                Password
              </label>
              <Link
                to="/auth/forgot-password"
                className="text-xs font-medium text-royal-600 hover:text-royal-700"
              >
                Forgot password?
              </Link>
            </div>
            <div className="relative mt-1.5">
              <Lock
                className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="signin-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                }}
                placeholder="Minimum 8 characters"
                aria-invalid={Boolean(errors.password)}
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
              />
            </div>
            {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password}</p>}
          </div>

          <Button type="submit" variant="primary" className="w-full" isLoading={submitting}>
            Sign In
          </Button>
        </form>

        <p className="text-center text-xs text-slate-600">
          New to CareerTwin AI?{' '}
          <Link to="/auth/sign-up" className="font-semibold text-royal-600 hover:text-royal-700">
            Create an account
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
