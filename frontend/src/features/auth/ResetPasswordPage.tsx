import { useState, type FormEvent } from 'react';
import { ArrowLeft, CheckCircle2, Lock } from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/app/useAuth';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { validateEmail, validatePassword, type ValidationErrors } from '@/schemas/validation';

export function ResetPasswordPage() {
  const { authMode, resetPassword } = useAuth();
  const [searchParams] = useSearchParams();

  const [email, setEmail] = useState(searchParams.get('email') ?? '');
  const [token, setToken] = useState(searchParams.get('token') ?? '');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setErrorBanner(null);
    setSuccessMessage(null);

    const nextErrors: ValidationErrors = {
      email: authMode === 'isolated_test' ? validateEmail(email) : undefined,
      password: validatePassword(newPassword, true),
      confirmPassword: confirmPassword !== newPassword ? 'Passwords do not match.' : undefined,
    };
    setErrors(nextErrors);
    if (nextErrors.email || nextErrors.password || nextErrors.confirmPassword) {
      return;
    }

    setSubmitting(true);
    try {
      const res = await resetPassword({
        email: email.trim(),
        token: token.trim(),
        newPassword,
      });
      if (res.success) {
        setSuccessMessage(res.message);
      } else {
        setErrorBanner(res.message);
      }
    } catch (err: unknown) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to reset password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card className="shadow-elevated">
      <CardHeader>
        <CardTitle>Set a new password</CardTitle>
        <CardDescription>
          Choose a strong password with at least 8 characters including letters and numbers.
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

        {successMessage ? (
          <div className="space-y-3 rounded-lg border border-emerald-200 bg-emerald-50/40 p-4 text-center">
            <CheckCircle2 className="mx-auto h-7 w-7 text-emerald-600" aria-hidden="true" />
            <p className="text-sm font-semibold text-navy-900">{successMessage}</p>
            <Link to="/auth/sign-in">
              <Button variant="primary" className="w-full">
                Sign In with New Password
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
            {authMode === 'isolated_test' && (
              <>
                <div>
                  <label htmlFor="reset-acct-email" className="block text-sm font-medium text-navy-900">
                    Email address
                  </label>
                  <input
                    id="reset-acct-email"
                    type="email"
                    value={email}
                    onChange={(e) => {
                      setEmail(e.target.value);
                    }}
                    className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
                  />
                  {errors.email && <p className="mt-1 text-xs text-rose-600">{errors.email}</p>}
                </div>

                <div>
                  <label htmlFor="reset-token-input" className="block text-sm font-medium text-navy-900">
                    Recovery Token
                  </label>
                  <input
                    id="reset-token-input"
                    type="text"
                    value={token}
                    onChange={(e) => {
                      setToken(e.target.value);
                    }}
                    className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs text-slate-900"
                  />
                </div>
              </>
            )}

            <div>
              <label htmlFor="new-password-input" className="block text-sm font-medium text-navy-900">
                New Password
              </label>
              <div className="relative mt-1.5">
                <Lock
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="new-password-input"
                  type="password"
                  value={newPassword}
                  onChange={(e) => {
                    setNewPassword(e.target.value);
                  }}
                  placeholder="8+ chars with letters & numbers"
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
              </div>
              {errors.password && <p className="mt-1 text-xs text-rose-600">{errors.password}</p>}
            </div>

            <div>
              <label
                htmlFor="confirm-new-password-input"
                className="block text-sm font-medium text-navy-900"
              >
                Confirm New Password
              </label>
              <div className="relative mt-1.5">
                <Lock
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="confirm-new-password-input"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => {
                    setConfirmPassword(e.target.value);
                  }}
                  placeholder="Re-enter new password"
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                />
              </div>
              {errors.confirmPassword && (
                <p className="mt-1 text-xs text-rose-600">{errors.confirmPassword}</p>
              )}
            </div>

            <Button type="submit" variant="primary" className="w-full" isLoading={submitting}>
              Update Password
            </Button>
          </form>
        )}

        <Link
          to="/auth/sign-in"
          className="inline-flex w-full items-center justify-center gap-1.5 text-xs font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to Sign In
        </Link>
      </CardContent>
    </Card>
  );
}
