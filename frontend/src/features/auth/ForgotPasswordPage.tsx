import { useState, type FormEvent } from 'react';
import { ArrowLeft, Mail } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '@/app/useAuth';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { validateEmail } from '@/schemas/validation';

export function ForgotPasswordPage() {
  const { authMode, requestPasswordReset } = useAuth();
  const [email, setEmail] = useState('');
  const [emailError, setEmailError] = useState<string | undefined>(undefined);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [resetTokenPreview, setResetTokenPreview] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setStatusMessage(null);
    setErrorBanner(null);
    setResetTokenPreview(null);

    const nextError = validateEmail(email);
    setEmailError(nextError);
    if (nextError) {
      return;
    }

    setSubmitting(true);
    try {
      const result = await requestPasswordReset({ email: email.trim() });
      if (!result.success) {
        setErrorBanner(result.message);
        return;
      }
      setStatusMessage(result.message);
      if (result.resetTokenPreview) {
        setResetTokenPreview(result.resetTokenPreview);
      }
    } catch (err: unknown) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to send reset request.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card className="shadow-elevated">
      <CardHeader>
        <CardTitle>Forgot password</CardTitle>
        <CardDescription>
          Enter your registered email to receive a password reset link or recovery token.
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

        <form
          onSubmit={(e) => {
            void handleSubmit(e);
          }}
          noValidate
          className="space-y-4"
        >
          <div>
            <label htmlFor="reset-email" className="block text-sm font-medium text-navy-900">
              Email address
            </label>
            <div className="relative mt-1.5">
              <Mail
                className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="reset-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                }}
                placeholder="student@university.edu"
                aria-invalid={Boolean(emailError)}
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
              />
            </div>
            {emailError && <p className="mt-1 text-xs text-rose-600">{emailError}</p>}
          </div>

          {statusMessage && (
            <div
              role="status"
              className="space-y-2 rounded-lg border border-ai-200 bg-ai-50 px-3 py-2.5 text-xs text-navy-900"
            >
              <p>{statusMessage}</p>
              {resetTokenPreview && authMode === 'isolated_test' && (
                <div className="space-y-1.5 pt-1">
                  <p className="font-semibold">Isolated Test Recovery Token:</p>
                  <code className="block break-all rounded bg-white p-1.5 font-mono text-[11px]">
                    {resetTokenPreview}
                  </code>
                  <Link
                    to={`/auth/reset-password?email=${encodeURIComponent(email.trim())}&token=${encodeURIComponent(resetTokenPreview)}`}
                    className="inline-block font-semibold text-royal-600 hover:text-royal-700"
                  >
                    Open Password Reset Form →
                  </Link>
                </div>
              )}
            </div>
          )}

          <Button type="submit" variant="primary" className="w-full" isLoading={submitting}>
            Send Reset Request
          </Button>
        </form>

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
