import { useEffect, useState } from 'react';
import {
  Bell,
  Download,
  RefreshCw,
  Server,
  Shield,
  Trash2,
  User,
} from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '@/app/useAuth';
import { useBackendStatus } from '@/app/useBackendStatus';
import { PageHeader } from '@/components/layout/PageHeader';
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { ErrorState, LoadingState, PhaseNotice } from '@/components/ui/StatusStates';
import { env } from '@/config/env';
import {
  deleteAccount,
  exportAccountData,
  fetchAccountProfile,
  importAnonymousWorkspace,
  updateAccountProfile,
} from '@/services/accountService';
import { fetchCareerProfile } from '@/services/careerService';
import { fetchAIStatus } from '@/services/mentorService';
import {
  getLegacyAnonymousWorkspaceId,
  getStoredLegacySessionProof,
} from '@/services/clientIdentity';
import type { AIStatusResponse, StudentCareerProfileResponse } from '@/types/domain';

export function SettingsPage() {
  const { session, authMode, signOut } = useAuth();
  const { snapshot, refresh } = useBackendStatus();
  const navigate = useNavigate();

  const [displayName, setDisplayName] = useState(session?.user.fullName ?? '');
  const [dailyGoalMinutes, setDailyGoalMinutes] = useState('60');
  const [weeklyDigest, setWeeklyDigest] = useState(true);
  const [telemetryOptIn, setTelemetryOptIn] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [legacyWorkspaceId] = useState(() => getLegacyAnonymousWorkspaceId());
  const [legacySessionProof] = useState(() => getStoredLegacySessionProof());
  const [importConsent, setImportConsent] = useState(false);
  const [importStatus, setImportStatus] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);

  const [exporting, setExporting] = useState(false);
  const [deletePhrase, setDeletePhrase] = useState('');
  const [deleting, setDeleting] = useState(false);
  const [careerProfile, setCareerProfile] = useState<StudentCareerProfileResponse | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatusResponse | null>(null);
  const [loadingSettings, setLoadingSettings] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.allSettled([
      fetchAccountProfile(controller.signal),
      fetchCareerProfile(controller.signal),
      fetchAIStatus(controller.signal),
    ])
      .then(([acctRes, cpRes, aiRes]) => {
        if (controller.signal.aborted) {
          return;
        }
        if (acctRes.status === 'fulfilled') {
          const profile = acctRes.value;
          setDisplayName(profile.display_name || session?.user.fullName || '');
          setDailyGoalMinutes(String(profile.daily_learning_minutes));
          setWeeklyDigest(profile.weekly_digest_enabled);
          setTelemetryOptIn(profile.telemetry_opt_in);
        }
        if (cpRes.status === 'fulfilled') {
          setCareerProfile(cpRes.value);
        }
        if (aiRes.status === 'fulfilled') {
          setAiStatus(aiRes.value);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoadingSettings(false);
        }
      });
    return () => {
      controller.abort();
    };
  }, [session?.user.fullName]);

  const handleSaveProfile = async () => {
    setErrorMsg(null);
    setSaveMessage(null);
    setSaving(true);
    try {
      const updated = await updateAccountProfile({
        display_name: displayName.trim() || 'Student',
        daily_learning_minutes: Number(dailyGoalMinutes) || 60,
        weekly_digest_enabled: weeklyDigest,
        telemetry_opt_in: telemetryOptIn,
      });
      setDisplayName(updated.display_name);
      setSaveMessage('Account profile and privacy preferences saved securely.');
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleExportData = async () => {
    setErrorMsg(null);
    setExporting(true);
    try {
      const data = await exportAccountData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `careertwin-export-${session?.user.userId.slice(0, 8) ?? 'account'}.json`;
      anchor.click();
      URL.revokeObjectURL(url);
      setSaveMessage('Exported your account records as a JSON bundle.');
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Data export failed.');
    } finally {
      setExporting(false);
    }
  };

  const handleImportWorkspace = async () => {
    if (!legacyWorkspaceId || !legacySessionProof) {
      setErrorMsg(
        'Verifiable assessment session proof is required; anonymous workspace ID alone cannot authorize import.',
      );
      return;
    }
    setErrorMsg(null);
    setImportStatus(null);
    setImporting(true);
    try {
      const res = await importAnonymousWorkspace({
        source_client_id: legacyWorkspaceId,
        proof_session_id: legacySessionProof.sessionId,
        proof_session_token: legacySessionProof.sessionToken,
        consent_confirmed: importConsent,
      });
      setImportStatus(
        `Imported verified workspace (${JSON.stringify(res.imported_counts)}). Original local data preserved.`,
      );
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Workspace import rejected.');
    } finally {
      setImporting(false);
    }
  };

  const handleDeleteAccount = async () => {
    setErrorMsg(null);
    setDeleting(true);
    try {
      await deleteAccount(deletePhrase);
      await signOut();
      void navigate('/auth/sign-in', { replace: true });
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Account deletion failed.');
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Account & Privacy Settings"
        description="Manage your authenticated profile, data export, workspace migration, privacy controls, and account deletion."
        badgeText={authMode === 'supabase' ? 'Supabase Auth Active' : 'RSA-JWKS Sandbox'}
        badgeVariant="ai"
      />

      {errorMsg && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
        >
          {errorMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          {/* Profile Settings */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <User className="h-4 w-4 text-royal-600" aria-hidden="true" />
                Authenticated Student Profile
              </CardTitle>
              <CardDescription>
                Signed in as <strong>{session?.user.email}</strong> (UID:{' '}
                <code className="font-mono text-[11px]">{session?.user.userId}</code>).
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label htmlFor="settings-display-name" className="block text-sm font-medium text-navy-900">
                  Display Name
                </label>
                <input
                  id="settings-display-name"
                  type="text"
                  value={displayName}
                  onChange={(e) => {
                    setDisplayName(e.target.value);
                  }}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-royal-600 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="settings-daily-goal" className="block text-sm font-medium text-navy-900">
                  Daily Learning Target (minutes)
                </label>
                <select
                  id="settings-daily-goal"
                  value={dailyGoalMinutes}
                  onChange={(e) => {
                    setDailyGoalMinutes(e.target.value);
                  }}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-royal-600 focus:outline-none"
                >
                  <option value="30">30 minutes / day</option>
                  <option value="60">60 minutes / day</option>
                  <option value="90">90 minutes / day</option>
                  <option value="120">120 minutes / day</option>
                </select>
              </div>
            </CardContent>
          </Card>

          {/* Preferences & Privacy */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Bell className="h-4 w-4 text-royal-600" aria-hidden="true" />
                Learning &amp; Privacy Controls
              </CardTitle>
              <CardDescription>
                All user data is strictly scoped to verified authentication claims and Row-Level Security policies.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <label className="flex items-center justify-between gap-4 rounded-lg border border-slate-200 p-3.5">
                <div>
                  <span className="block text-sm font-medium text-navy-900">
                    Weekly Roadmap Reminder
                  </span>
                  <span className="text-xs text-slate-500">
                    Receive weekly study progress digests when notification delivery is enabled.
                  </span>
                </div>
                <input
                  type="checkbox"
                  checked={weeklyDigest}
                  onChange={(e) => {
                    setWeeklyDigest(e.target.checked);
                  }}
                  className="h-4 w-4 rounded border-slate-300 text-royal-600 focus:ring-royal-600"
                />
              </label>

              <label className="flex items-center justify-between gap-4 rounded-lg border border-slate-200 p-3.5">
                <div>
                  <span className="block text-sm font-medium text-navy-900">
                    Share anonymized learning metrics for calibration
                  </span>
                  <span className="text-xs text-slate-500">
                    Disabled by default. Raw resume files, text, and PII are never stored or shared.
                  </span>
                </div>
                <input
                  type="checkbox"
                  checked={telemetryOptIn}
                  onChange={(e) => {
                    setTelemetryOptIn(e.target.checked);
                  }}
                  className="h-4 w-4 rounded border-slate-300 text-royal-600 focus:ring-royal-600"
                />
              </label>

              {saveMessage && <PhaseNotice message={saveMessage} />}

              <div className="flex flex-wrap justify-between gap-2">
                <Button
                  variant="outline"
                  isLoading={exporting}
                  onClick={() => {
                    void handleExportData();
                  }}
                >
                  <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />
                  Export My Data (JSON)
                </Button>
                <Button
                  variant="primary"
                  isLoading={saving}
                  onClick={() => {
                    void handleSaveProfile();
                  }}
                >
                  Save Profile &amp; Preferences
                </Button>
              </div>
            </CardContent>
          </Card>

          {/* Optional Anonymous Workspace Import */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <RefreshCw className="h-4 w-4 text-royal-600" aria-hidden="true" />
                Optional Anonymous Workspace Migration
              </CardTitle>
              <CardDescription>
                Safely import pre-auth local SQLite progress only with explicit consent and verified session proof.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {legacyWorkspaceId ? (
                <>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="text-slate-500">Detected Local Workspace ID</p>
                    <code className="mt-1 block break-all font-mono text-[11px] text-navy-900">
                      {legacyWorkspaceId}
                    </code>
                    <p className="mt-1.5 text-slate-600">
                      Ownership proof:{' '}
                      {legacySessionProof
                        ? `Assessment session token present (${legacySessionProof.sessionId.slice(0, 8)}...)`
                        : 'Unavailable — X-Client-ID alone cannot verify ownership.'}
                    </p>
                  </div>
                  <label className="flex items-center gap-2.5 text-slate-700">
                    <input
                      type="checkbox"
                      checked={importConsent}
                      onChange={(e) => {
                        setImportConsent(e.target.checked);
                      }}
                      className="h-4 w-4 rounded border-slate-300 text-royal-600"
                    />
                    <span>
                      I consent to copy verified local progress into my account (original local data remains intact).
                    </span>
                  </label>
                  {importStatus && <PhaseNotice message={importStatus} />}
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!importConsent || !legacySessionProof}
                    isLoading={importing}
                    onClick={() => {
                      void handleImportWorkspace();
                    }}
                  >
                    Import Verified Workspace
                  </Button>
                </>
              ) : (
                <p className="text-slate-600">
                  No legacy anonymous workspace detected in this browser.
                </p>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Career Preferences, Account Deletion & Dev-Only System Status */}
        <div className="space-y-6 lg:col-span-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Career Preferences &amp; AI Provider</CardTitle>
              <CardDescription>
                Active study profile and server-side AI orchestration telemetry.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {loadingSettings ? (
                <p className="text-slate-500">Loading saved career preferences...</p>
              ) : careerProfile?.configured ? (
                <div className="space-y-1.5 rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                  <p className="font-semibold text-navy-900">
                    {careerProfile.department} ({careerProfile.academic_year})
                  </p>
                  <p className="text-slate-600">
                    Preferred Roles: {careerProfile.preferred_roles.join(', ') || 'Exploratory'}
                  </p>
                  <p className="text-slate-600">
                    Interests: {careerProfile.career_interests.join(', ') || 'None specified'}
                  </p>
                  <p className="text-slate-600">
                    Study Budget: {String(careerProfile.daily_learning_minutes)} min/day • Level:{' '}
                    {careerProfile.experience_level}
                  </p>
                </div>
              ) : (
                <p className="text-slate-600">Career onboarding profile not completed yet.</p>
              )}
              <Link to="/onboarding" className="block">
                <Button variant="outline" size="sm" className="w-full">
                  Update Career &amp; Learning Preferences
                </Button>
              </Link>
              {aiStatus && (
                <div className="space-y-1.5 border-t border-slate-100 pt-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-slate-600">Active AI Engine</span>
                    <AIModeBadge mode={aiStatus.mode} label={aiStatus.mode_label} />
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Model: <code className="font-mono">{aiStatus.model}</code> • Daily Usage:{' '}
                    {String(aiStatus.requests_today)}/{String(aiStatus.daily_limit)}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>

          {(import.meta.env.DEV || authMode !== 'supabase') && (
            <Card className="border-slate-200/90 bg-slate-50/40">
              <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Server className="h-4 w-4 text-royal-600" aria-hidden="true" />
                    System Status (Development)
                  </CardTitle>
                  <CardDescription>
                    API health, adapter states, and local environment diagnostics for verification.
                  </CardDescription>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    void refresh();
                  }}
                >
                  Re-check API
                </Button>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-3">
                  <span className="text-slate-600">Configured API URL</span>
                  <code className="font-mono text-navy-900">{env.apiBaseUrl}</code>
                </div>
                <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-3">
                  <span className="text-slate-600">Auth Adapter</span>
                  <Badge variant={env.supabaseConfigured ? 'success' : 'ai'}>
                    {env.supabaseConfigured ? 'Supabase JWKS' : 'Local RSA-JWKS Sandbox'}
                  </Badge>
                </div>
                {snapshot.state === 'checking' && (
                  <LoadingState label="Checking FastAPI backend connectivity..." />
                )}
                {snapshot.state === 'disconnected' && (
                  <ErrorState
                    title="Backend service unreachable"
                    message={snapshot.errorMessage ?? 'Unable to connect to the FastAPI backend.'}
                    onRetry={() => {
                      void refresh();
                    }}
                  />
                )}
                {snapshot.state === 'connected' && snapshot.health && (
                  <div className="space-y-2 pt-1">
                    <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 p-3">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-navy-900">
                          {snapshot.health.service}
                        </span>
                        <Badge variant="success">
                          API v{snapshot.version?.version ?? '0.10.1'} ({snapshot.health.status})
                        </Badge>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-600">
                        Environment: {snapshot.health.environment}
                      </p>
                    </div>
                    {snapshot.health.dependencies.map((dep) => (
                      <div
                        key={dep.name}
                        className="rounded-lg border border-slate-200 bg-white p-2.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <code className="truncate font-mono text-[11px] font-semibold text-navy-900">
                            {dep.name}
                          </code>
                          <Badge variant={dep.status === 'connected' ? 'success' : 'neutral'}>
                            {dep.status}
                          </Badge>
                        </div>
                        <p className="mt-1 text-[11px] text-slate-600">{dep.notes}</p>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          <Card className="border-rose-200 bg-rose-50/30">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-rose-900">
                <Shield className="h-4 w-4 text-rose-600" aria-hidden="true" />
                Delete Account &amp; Data
              </CardTitle>
              <CardDescription className="text-rose-800">
                Permanently delete your account and all user-owned assessments, roadmaps, interviews, and summaries.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div>
                <label htmlFor="delete-confirm-phrase" className="block font-semibold text-rose-900">
                  Type <code>DELETE MY ACCOUNT</code> to confirm
                </label>
                <input
                  id="delete-confirm-phrase"
                  type="text"
                  value={deletePhrase}
                  onChange={(e) => {
                    setDeletePhrase(e.target.value);
                  }}
                  placeholder="DELETE MY ACCOUNT"
                  className="mt-1.5 w-full rounded-lg border border-rose-300 bg-white px-3 py-2 text-xs text-slate-900"
                />
              </div>
              <Button
                variant="outline"
                size="sm"
                className="w-full border-rose-300 text-rose-700 hover:bg-rose-100"
                disabled={deletePhrase.trim() !== 'DELETE MY ACCOUNT'}
                isLoading={deleting}
                onClick={() => {
                  void handleDeleteAccount();
                }}
              >
                <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                Permanently Delete Account
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
