import { useEffect, useState, type ChangeEvent, type DragEvent } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileText,
  History,
  ShieldCheck,
  UploadCloud,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { PageHeader } from '@/components/layout/PageHeader';
import { AIModeBadge } from '@/components/ui/AIModeBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { EmptyState, ErrorState, PageSkeleton } from '@/components/ui/StatusStates';
import { fetchCareerCatalog, fetchRecommendations } from '@/services/careerService';
import { analyzeResumeFile, fetchResumeHistory } from '@/services/resumeService';
import type {
  CareerSummaryView,
  ResumeAnalysisResponse,
  ResumeHistoryEntry,
} from '@/types/domain';

const MAX_RESUME_BYTES = 5 * 1024 * 1024;

export function ResumeAnalyzerPage() {
  const [careers, setCareers] = useState<CareerSummaryView[]>([]);
  const [selectedCareerId, setSelectedCareerId] = useState<string>('');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [jobDescription, setJobDescription] = useState('');
  const [aiConsent, setAiConsent] = useState(false);
  const [analysis, setAnalysis] = useState<ResumeAnalysisResponse | null>(null);
  const [history, setHistory] = useState<ResumeHistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    Promise.all([
      fetchCareerCatalog(undefined, controller.signal),
      fetchRecommendations(controller.signal),
      fetchResumeHistory(controller.signal),
    ])
      .then(([catalog, recs, hist]) => {
        setCareers(catalog.careers);
        setHistory(hist.history);
        const defaultCareer =
          recs.recommendations[0]?.career_id ?? catalog.careers[0]?.id ?? '';
        setSelectedCareerId(defaultCareer);
      })
      .catch((err: unknown) => {
        if (err instanceof Error && err.name === 'AbortError') return;
        setErrorMsg(err instanceof Error ? err.message : 'Failed to load Resume Analyzer.');
      })
      .finally(() => {
        setLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, []);

  const validateAndSelectFile = (file: File | undefined) => {
    if (!file) {
      setSelectedFile(null);
      setFileError(null);
      return;
    }

    const lowerName = file.name.toLowerCase();
    const isAllowed =
      file.type === 'application/pdf' ||
      file.type === 'text/plain' ||
      lowerName.endsWith('.pdf') ||
      lowerName.endsWith('.txt');

    if (!isAllowed) {
      setSelectedFile(null);
      setFileError('Please select a valid PDF (.pdf) or plain-text (.txt) resume file.');
      return;
    }

    if (file.size > MAX_RESUME_BYTES) {
      setSelectedFile(null);
      setFileError('File size must be 5 MB or less.');
      return;
    }

    setFileError(null);
    setSelectedFile(file);
  };

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    validateAndSelectFile(event.target.files?.[0]);
  };

  const handleDrop = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault();
    setIsDragging(false);
    validateAndSelectFile(event.dataTransfer.files[0]);
  };

  const handleAnalyze = async () => {
    if (!selectedFile) {
      setFileError('Select a PDF or plain-text resume file to analyze.');
      return;
    }
    if (!selectedCareerId) return;

    setSubmitting(true);
    setErrorMsg(null);
    try {
      const result = await analyzeResumeFile({
        file: selectedFile,
        careerId: selectedCareerId,
        jobDescription: jobDescription.trim(),
        aiResumeConsent: aiConsent,
      });
      setAnalysis(result);
      const hist = await fetchResumeHistory();
      setHistory(hist.history);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Resume analysis failed.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <PageSkeleton label="Initializing Resume Analyzer..." />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Resume Analyzer"
        description="Upload a PDF or plain-text resume to compare skills, sections, and optional job description keywords against career requirements."
        badgeText={analysis ? analysis.career_title : 'Resume Intelligence'}
        badgeVariant="ai"
      />

      <Card className="border-emerald-200 bg-emerald-50/40">
        <CardContent className="flex items-start gap-2.5 p-3.5 text-xs text-emerald-900">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
          <span>
            Privacy &amp; Safety: Uploaded documents are parsed strictly in memory as untrusted text. Original files, emails, phone numbers, and raw resume text are never stored or logged.
          </span>
        </CardContent>
      </Card>

      {errorMsg && <ErrorState title="Resume analysis error" message={errorMsg} />}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Upload & Job Description Inputs */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle>Upload Resume &amp; Target Role</CardTitle>
            <CardDescription>
              Supports unencrypted <code>.pdf</code> and <code>.txt</code> files up to 5 MB.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <label htmlFor="resume-career-select" className="block text-xs font-semibold text-navy-900">
                Target Career Path
              </label>
              <select
                id="resume-career-select"
                value={selectedCareerId}
                onChange={(e) => {
                  setSelectedCareerId(e.target.value);
                }}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-navy-900 focus:border-royal-600 focus:outline-none"
              >
                {careers.map((career) => (
                  <option key={career.id} value={career.id}>
                    {career.title} ({career.domain})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="resume-file-upload" className="block text-xs font-semibold text-navy-900">
                Resume File (.pdf or .txt, max 5 MB)
              </label>
              <label
                htmlFor="resume-file-upload"
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => {
                  setIsDragging(false);
                }}
                onDrop={handleDrop}
                className={`mt-1.5 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-4 py-6 text-center transition-colors ${
                  isDragging
                    ? 'border-royal-600 bg-royal-50/70'
                    : 'border-slate-300 bg-slate-50/70 hover:border-royal-500 hover:bg-royal-50/30'
                }`}
              >
                <UploadCloud className="h-7 w-7 text-royal-600" aria-hidden="true" />
                <span className="mt-2 text-sm font-medium text-navy-900">
                  {selectedFile ? selectedFile.name : 'Drag & drop or choose a PDF or TXT resume'}
                </span>
                <span className="mt-1 text-xs text-slate-500">
                  {selectedFile
                    ? `${String(Math.max(1, Math.round(selectedFile.size / 1024)))} KB ready`
                    : 'Only .pdf or .txt up to 5 MB'}
                </span>
                <input
                  id="resume-file-upload"
                  type="file"
                  accept="application/pdf,.pdf,text/plain,.txt"
                  onChange={handleFileChange}
                  className="sr-only"
                />
              </label>
              {fileError && <p className="mt-1.5 text-xs text-rose-600">{fileError}</p>}
            </div>

            <div>
              <label htmlFor="job-description-input" className="block text-xs font-semibold text-navy-900">
                Optional Job Description (max 4,000 chars)
              </label>
              <textarea
                id="job-description-input"
                rows={4}
                maxLength={4000}
                value={jobDescription}
                onChange={(e) => {
                  setJobDescription(e.target.value);
                }}
                placeholder="Optionally paste target job description keywords for side-by-side lexical overlap comparison..."
                className="mt-1.5 w-full rounded-lg border border-slate-300 p-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
              />
            </div>

            <label className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={aiConsent}
                onChange={(e) => {
                  setAiConsent(e.target.checked);
                }}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-royal-600 focus:ring-royal-600"
              />
              <span>
                Opt in to PII-redacted AI resume tips (shares only matched/missing skill tokens, never raw resume files or contact details).
              </span>
            </label>

            <Button
              variant="primary"
              className="w-full"
              disabled={!selectedCareerId || submitting}
              onClick={() => {
                void handleAnalyze();
              }}
            >
              {submitting ? 'Extracting & Analyzing...' : 'Analyze Resume'}
            </Button>
          </CardContent>
        </Card>

        {/* Results Panel */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>Keyword &amp; Section Analysis Results</CardTitle>
              {analysis && (
                <AIModeBadge
                  mode={analysis.ai_mode}
                  label={analysis.ai_mode_label}
                  fallbackUsed={analysis.ai_fallback_used}
                />
              )}
            </div>
            <CardDescription>
              {analysis
                ? analysis.ai_provider_label
                : 'Upload a resume to inspect matched career skills, missing keywords, and structural feedback.'}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!analysis ? (
              <EmptyState
                title="No resume analyzed yet"
                description="Select your target career, upload a .pdf or .txt resume, and click Analyze Resume."
                icon={<FileText className="h-6 w-6" aria-hidden="true" />}
              />
            ) : (
              <div className="space-y-5">
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="rounded-lg border border-royal-200 bg-royal-50/30 p-3.5">
                    <p className="text-xs font-medium text-slate-600">Role Keyword Coverage</p>
                    <p className="mt-1 text-2xl font-bold tabular-nums text-navy-900">
                      {String(analysis.keyword_coverage_percentage)}%
                    </p>
                    <p className="text-xs text-slate-500">
                      {String(analysis.matched_skills.length)} matched skills
                    </p>
                  </div>
                  <div className="rounded-lg border border-ai-200 bg-ai-50/30 p-3.5">
                    <p className="text-xs font-medium text-slate-600">JD Keyword Overlap</p>
                    <p className="mt-1 text-2xl font-bold tabular-nums text-navy-900">
                      {analysis.jd_keyword_overlap_percentage !== null
                        ? `${String(analysis.jd_keyword_overlap_percentage)}%`
                        : 'N/A'}
                    </p>
                    <p className="text-xs text-slate-500">
                      {analysis.jd_keyword_overlap_percentage !== null
                        ? `${String(analysis.matched_jd_keywords.length)} JD terms matched`
                        : 'No JD provided'}
                    </p>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                    <p className="text-xs font-medium text-slate-600">Extracted Scope</p>
                    <p className="mt-1 text-2xl font-bold tabular-nums text-navy-900">
                      {String(analysis.extracted_word_count)} words
                    </p>
                    <p className="text-xs uppercase text-slate-500">
                      Source: .{analysis.source_type}
                    </p>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Matched Career Skills ({String(analysis.matched_skills.length)})
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {analysis.matched_skills.length === 0 ? (
                        <span className="text-xs text-slate-500">No role keywords matched yet.</span>
                      ) : (
                        analysis.matched_skills.map((skill) => (
                          <Badge key={skill} variant="success">
                            {skill}
                          </Badge>
                        ))
                      )}
                    </div>
                  </div>
                  <div>
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-amber-700">
                      <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                      Missing Role Keywords ({String(analysis.missing_keywords.length)})
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {analysis.missing_keywords.length === 0 ? (
                        <span className="text-xs text-slate-500">All core role areas represented.</span>
                      ) : (
                        analysis.missing_keywords.map((kw) => (
                          <Badge key={kw} variant="warning">
                            {kw}
                          </Badge>
                        ))
                      )}
                    </div>
                  </div>
                </div>

                {(analysis.matched_jd_keywords.length > 0 ||
                  analysis.missing_jd_keywords.length > 0) && (
                  <div className="rounded-lg border border-slate-200 p-3 text-xs">
                    <p className="font-semibold text-navy-900">
                      Job Description Keyword Breakdown (
                      {String(analysis.matched_jd_keywords.length)} of{' '}
                      {String(
                        analysis.matched_jd_keywords.length + analysis.missing_jd_keywords.length,
                      )}{' '}
                      recognized technical terms matched)
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Lexical match only — keyword presence does not verify technical competency.
                    </p>
                    <p className="mt-1 text-emerald-700">
                      Matched JD terms:{' '}
                      {analysis.matched_jd_keywords.length > 0
                        ? analysis.matched_jd_keywords.join(', ')
                        : 'None'}
                    </p>
                    <p className="mt-1 text-amber-700">
                      Missing JD terms (add only if truthful):{' '}
                      {analysis.missing_jd_keywords.length > 0
                        ? analysis.missing_jd_keywords.join(', ')
                        : 'None'}
                    </p>
                  </div>
                )}

                <div className="grid gap-4 text-xs sm:grid-cols-2">
                  <div>
                    <p className="font-semibold text-navy-900">Detected Sections</p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {analysis.present_sections.map((sec) => (
                        <Badge key={sec} variant="royal">
                          {sec}
                        </Badge>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="font-semibold text-navy-900">Incomplete or Missing Sections</p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {analysis.incomplete_sections.length === 0 ? (
                        <Badge variant="success">All standard sections detected</Badge>
                      ) : (
                        analysis.incomplete_sections.map((sec) => (
                          <Badge key={sec} variant="warning">
                            {sec}
                          </Badge>
                        ))
                      )}
                    </div>
                  </div>
                </div>

                <div className="space-y-2 text-xs">
                  <p className="font-semibold text-navy-900">Improvement Opportunities</p>
                  <ul className="list-disc space-y-1 pl-4 text-slate-700">
                    {analysis.improvement_opportunities.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>

                {(analysis.ai_tailored_advice || analysis.ai_insights) && (
                  <div className="space-y-2 rounded-lg border border-ai-200 bg-ai-50/40 p-3 text-xs text-navy-900">
                    <p className="font-semibold">AI Resume Framing Suggestions</p>
                    {analysis.ai_insights ? (
                      <>
                        <p>{analysis.ai_insights.summary}</p>
                        <p className="font-medium text-royal-700">
                          Priority edit: {analysis.ai_insights.next_step}
                        </p>
                      </>
                    ) : (
                      analysis.ai_tailored_advice && <p>{analysis.ai_tailored_advice}</p>
                    )}
                    {analysis.ai_insights?.achievement_rewrite_tips.map((tip) => (
                      <p key={tip} className="text-slate-700">
                        • {tip}
                      </p>
                    ))}
                  </div>
                )}

                <div className="grid gap-4 text-xs sm:grid-cols-2">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="font-semibold text-navy-900">Recommended Portfolio Projects</p>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-700">
                      {analysis.recommended_projects.map((proj) => (
                        <li key={proj}>{proj}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="font-semibold text-navy-900">Recommended Next Actions</p>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-700">
                      {analysis.recommended_learning_actions.map((act) => (
                        <li key={act}>{act}</li>
                      ))}
                    </ul>
                    <div className="mt-2.5 flex flex-wrap gap-3">
                      <Link
                        to="/roadmap"
                        className="inline-flex items-center gap-1 font-semibold text-royal-600 hover:text-royal-700"
                      >
                        Open Roadmap
                        <ArrowRight className="h-3 w-3" aria-hidden="true" />
                      </Link>
                      <Link
                        to="/assessments"
                        className="inline-flex items-center gap-1 font-semibold text-ai-600 hover:text-ai-700"
                      >
                        Verify Skills
                        <ArrowRight className="h-3 w-3" aria-hidden="true" />
                      </Link>
                    </div>
                  </div>
                </div>

                <p className="text-xs text-slate-500">{analysis.disclaimer}</p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Sanitized Resume Analysis History */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <History className="h-4 w-4 text-royal-600" aria-hidden="true" />
            Sanitized Analysis History
          </CardTitle>
          <CardDescription>
            Non-PII keyword coverage metrics saved locally across reloads.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {history.length === 0 ? (
            <p className="text-xs text-slate-600">No resume analyses recorded yet.</p>
          ) : (
            history.map((entry) => (
              <div
                key={entry.analysis_id}
                className="flex flex-col gap-2 rounded-lg border border-slate-200 p-3.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-navy-900">{entry.career_title}</span>
                    <Badge variant="neutral" className="uppercase">
                      .{entry.source_type}
                    </Badge>
                    <Badge variant="royal">{String(entry.keyword_coverage_percentage)}% match</Badge>
                    {entry.jd_keyword_overlap_percentage !== null && (
                      <Badge variant="ai">
                        JD {String(entry.jd_keyword_overlap_percentage)}%
                      </Badge>
                    )}
                  </div>
                  <p className="text-xs text-slate-600">{entry.top_improvement}</p>
                </div>
                <span className="text-xs text-slate-500">
                  {String(entry.extracted_word_count)} words • {String(entry.missing_keywords_count)} missing skills
                </span>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
