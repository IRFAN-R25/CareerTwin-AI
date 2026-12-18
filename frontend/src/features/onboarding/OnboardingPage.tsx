import { useEffect, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, CheckCircle2, Plus, X } from 'lucide-react';
import { Link } from 'react-router-dom';
import { PageHeader } from '@/components/layout/PageHeader';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { ErrorState, LoadingState, PhaseNotice } from '@/components/ui/StatusStates';
import { fetchCareerProfile, saveCareerProfile } from '@/services/careerService';
import type { DifficultyLevel, StudentCareerProfileRequest } from '@/types/domain';

const ACADEMIC_YEARS = [
  'Undergraduate (1st Year)',
  'Undergraduate (2nd Year)',
  'Undergraduate (3rd Year)',
  'Undergraduate (4th Year)',
  'Postgraduate / Masters',
  'Recent Graduate',
];

const SUGGESTED_SKILLS = [
  'Python',
  'TypeScript',
  'React',
  'HTML & CSS',
  'SQL',
  'Data Structures',
  'Machine Learning',
  'REST APIs',
  'Cybersecurity',
  'Cloud & DevOps',
  'UI/UX Design',
  'Testing & QA',
];

const SUGGESTED_INTERESTS = [
  'Frontend & UI Engineering',
  'Backend & API Systems',
  'Full-Stack Web Development',
  'Applied AI & LLMs',
  'Machine Learning & Modeling',
  'Data Science & Analytics',
  'Data Engineering & ETL',
  'Cybersecurity & AppSec',
  'Cloud & DevOps',
  'UI/UX & Product Design',
  'Quality Assurance & Testing',
];

const PREFERRED_ROLE_OPTIONS = [
  'Frontend Developer',
  'Backend Developer',
  'Full Stack Developer',
  'Mobile App Developer',
  'Software Engineer',
  'AI Engineer',
  'Machine Learning Engineer',
  'Data Scientist',
  'Data Analyst',
  'Data Engineer',
  'Cybersecurity Analyst',
  'Cloud Engineer',
  'DevOps Engineer',
  'UI/UX Designer',
  'Software QA Engineer',
];

const EXPERIENCE_LEVELS: { value: DifficultyLevel; label: string; note: string }[] = [
  { value: 'beginner', label: 'Beginner', note: 'Building core foundations' },
  { value: 'intermediate', label: 'Intermediate', note: 'Built projects / coursework' },
  { value: 'advanced', label: 'Advanced', note: 'Production or research experience' },
];

const DAILY_TIME_OPTIONS = [
  { minutes: 30, label: '30 min / day', note: 'Steady habit' },
  { minutes: 60, label: '60 min / day', note: 'Balanced pace' },
  { minutes: 90, label: '90 min / day', note: 'Accelerated prep' },
  { minutes: 120, label: '120 min / day', note: 'Intensive sprint' },
];

const STEP_LABELS = [
  'Academic Background',
  'Skills & Interests',
  'Roles, Goals & Schedule',
  'Review & Save Profile',
];

export function OnboardingPage() {
  const [step, setStep] = useState(0);
  const [customSkill, setCustomSkill] = useState('');
  const [stepError, setStepError] = useState<string | null>(null);
  const [loadingProfile, setLoadingProfile] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [verifiedSkills, setVerifiedSkills] = useState<string[]>([]);

  const [form, setForm] = useState<StudentCareerProfileRequest>({
    department: '',
    academic_year: '',
    self_reported_skills: [],
    career_interests: [],
    preferred_roles: [],
    experience_level: 'beginner',
    daily_learning_minutes: 60,
    short_term_goal: '',
    long_term_goal: '',
  });

  useEffect(() => {
    const controller = new AbortController();
    setLoadingProfile(true);
    fetchCareerProfile(controller.signal)
      .then((profile) => {
        setVerifiedSkills(profile.assessment_verified_skills);
        if (profile.configured) {
          setForm({
            department: profile.department,
            academic_year: profile.academic_year,
            self_reported_skills: profile.self_reported_skills,
            career_interests: profile.career_interests,
            preferred_roles: profile.preferred_roles,
            experience_level: profile.experience_level,
            daily_learning_minutes: profile.daily_learning_minutes,
            short_term_goal: profile.short_term_goal,
            long_term_goal: profile.long_term_goal,
          });
        }
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') {
          return;
        }
        setLoadError(error instanceof Error ? error.message : 'Unable to load saved profile.');
      })
      .finally(() => {
        setLoadingProfile(false);
      });

    return () => {
      controller.abort();
    };
  }, []);

  const toggleSelection = (
    key: 'self_reported_skills' | 'career_interests' | 'preferred_roles',
    value: string,
  ) => {
    setForm((prev) => {
      const exists = prev[key].includes(value);
      return {
        ...prev,
        [key]: exists ? prev[key].filter((item) => item !== value) : [...prev[key], value],
      };
    });
  };

  const addCustomSkill = () => {
    const cleaned = customSkill.trim();
    if (!cleaned) {
      return;
    }
    if (!form.self_reported_skills.some((s) => s.toLowerCase() === cleaned.toLowerCase())) {
      setForm((prev) => ({
        ...prev,
        self_reported_skills: [...prev.self_reported_skills, cleaned],
      }));
    }
    setCustomSkill('');
  };

  const validateCurrentStep = (): boolean => {
    if (step === 0) {
      if (!form.academic_year || form.department.trim().length < 2) {
        setStepError('Select your academic year and enter your department or field of study.');
        return false;
      }
    } else if (step === 1) {
      if (form.career_interests.length === 0) {
        setStepError('Select at least one career interest.');
        return false;
      }
    } else if (step === 2) {
      if (form.short_term_goal.trim().length < 5) {
        setStepError('Enter a short-term learning or career goal (at least 5 characters).');
        return false;
      }
    }
    setStepError(null);
    return true;
  };

  const handleNext = () => {
    if (!validateCurrentStep()) {
      return;
    }
    setStep((prev) => Math.min(prev + 1, STEP_LABELS.length - 1));
  };

  const handleBack = () => {
    setStepError(null);
    setStep((prev) => Math.max(prev - 1, 0));
  };

  const handleSaveProfile = async () => {
    setSaving(true);
    setStepError(null);
    setSavedNotice(null);
    try {
      const saved = await saveCareerProfile(form);
      setVerifiedSkills(saved.assessment_verified_skills);
      setSavedNotice(
        'Career profile saved locally to SQLite and hybrid career recommendations were recalculated.',
      );
    } catch (error) {
      setStepError(error instanceof Error ? error.message : 'Unable to save profile.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Student Onboarding & Career Profile"
        description="Configure your academic background, self-reported skills, career interests, and goals."
        badgeText="Phase 3 Live Persistence"
        badgeVariant="ai"
      />

      {loadingProfile && <LoadingState label="Loading saved student career profile..." />}
      {loadError && <ErrorState title="Profile Load Notice" message={loadError} />}

      {!loadingProfile && (
        <>
          {/* Stepper */}
          <nav aria-label="Onboarding progress" className="grid gap-2 sm:grid-cols-4">
            {STEP_LABELS.map((label, index) => {
              const isCompleted = index < step;
              const isCurrent = index === step;
              return (
                <div
                  key={label}
                  className={`flex items-center gap-2.5 rounded-lg border px-3 py-2.5 text-xs font-medium ${
                    isCurrent
                      ? 'border-royal-600 bg-royal-50 text-navy-900'
                      : isCompleted
                        ? 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
                        : 'border-slate-200 bg-white text-slate-500'
                  }`}
                >
                  <span
                    className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold ${
                      isCurrent
                        ? 'bg-royal-600 text-white'
                        : isCompleted
                          ? 'bg-emerald-600 text-white'
                          : 'bg-slate-200 text-slate-700'
                    }`}
                  >
                    {isCompleted ? <Check className="h-3 w-3" aria-hidden="true" /> : index + 1}
                  </span>
                  <span className="truncate">{label}</span>
                </div>
              );
            })}
          </nav>

          <Card>
            <CardHeader>
              <CardTitle>{STEP_LABELS[step]}</CardTitle>
              <CardDescription>
                Step {step + 1} of {STEP_LABELS.length}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              {step === 0 && (
                <div className="space-y-5">
                  <div>
                    <span className="block text-sm font-medium text-navy-900">Academic Year</span>
                    <div className="mt-2 grid gap-2 sm:grid-cols-2">
                      {ACADEMIC_YEARS.map((level) => {
                        const selected = form.academic_year === level;
                        return (
                          <button
                            key={level}
                            type="button"
                            onClick={() => {
                              setForm((prev) => ({ ...prev, academic_year: level }));
                            }}
                            className={`rounded-lg border px-3.5 py-2.5 text-left text-sm transition-colors ${
                              selected
                                ? 'border-royal-600 bg-royal-50 font-medium text-navy-900'
                                : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
                            }`}
                          >
                            {level}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="field-of-study"
                      className="block text-sm font-medium text-navy-900"
                    >
                      Department or Field of Study
                    </label>
                    <input
                      id="field-of-study"
                      type="text"
                      value={form.department}
                      onChange={(e) => {
                        setForm((prev) => ({ ...prev, department: e.target.value }));
                      }}
                      placeholder="e.g., Computer Science & Engineering, Data Science, Information Technology"
                      className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                    />
                  </div>
                </div>
              )}

              {step === 1 && (
                <div className="space-y-6">
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="block text-sm font-medium text-navy-900">
                        Existing Technical Skills (Self-Reported)
                      </span>
                      <Badge variant="neutral">Self-Reported</Badge>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Self-reported skills are kept distinct from assessment-verified scores.
                    </p>
                    <div className="mt-2.5 flex flex-wrap gap-2">
                      {SUGGESTED_SKILLS.map((skill) => {
                        const active = form.self_reported_skills.includes(skill);
                        return (
                          <button
                            key={skill}
                            type="button"
                            onClick={() => {
                              toggleSelection('self_reported_skills', skill);
                            }}
                            className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                              active
                                ? 'border-royal-600 bg-royal-600 text-white'
                                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                            }`}
                          >
                            {skill}
                          </button>
                        );
                      })}
                    </div>

                    <div className="mt-3 flex gap-2">
                      <input
                        type="text"
                        aria-label="Add custom skill"
                        value={customSkill}
                        onChange={(e) => {
                          setCustomSkill(e.target.value);
                        }}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') {
                            e.preventDefault();
                            addCustomSkill();
                          }
                        }}
                        placeholder="Add another skill (e.g., Docker, Figma, PyTorch)"
                        className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-royal-600 focus:outline-none"
                      />
                      <Button type="button" variant="outline" size="sm" onClick={addCustomSkill}>
                        <Plus className="h-4 w-4" aria-hidden="true" />
                        Add
                      </Button>
                    </div>

                    {form.self_reported_skills.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {form.self_reported_skills.map((skill) => (
                          <Badge key={skill} variant="navy" className="gap-1">
                            {skill}
                            <button
                              type="button"
                              aria-label={`Remove ${skill}`}
                              onClick={() => {
                                toggleSelection('self_reported_skills', skill);
                              }}
                              className="rounded-full hover:text-rose-600"
                            >
                              <X className="h-3 w-3" aria-hidden="true" />
                            </button>
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>

                  {verifiedSkills.length > 0 && (
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-emerald-900">
                          Assessment-Verified Skills (Read-Only from Phase 2)
                        </span>
                        <Badge variant="success">Verified</Badge>
                      </div>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {verifiedSkills.map((item) => (
                          <Badge key={item} variant="success">
                            {item}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}

                  <div>
                    <span className="block text-sm font-medium text-navy-900">
                      Career Interests
                    </span>
                    <div className="mt-2.5 flex flex-wrap gap-2">
                      {SUGGESTED_INTERESTS.map((interest) => {
                        const active = form.career_interests.includes(interest);
                        return (
                          <button
                            key={interest}
                            type="button"
                            onClick={() => {
                              toggleSelection('career_interests', interest);
                            }}
                            className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                              active
                                ? 'border-ai-600 bg-ai-50 text-ai-700'
                                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                            }`}
                          >
                            {interest}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              )}

              {step === 2 && (
                <div className="space-y-6">
                  <div>
                    <span className="block text-sm font-medium text-navy-900">
                      Preferred Job Roles (Optional)
                    </span>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {PREFERRED_ROLE_OPTIONS.map((role) => {
                        const active = form.preferred_roles.includes(role);
                        return (
                          <button
                            key={role}
                            type="button"
                            onClick={() => {
                              toggleSelection('preferred_roles', role);
                            }}
                            className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                              active
                                ? 'border-navy-900 bg-navy-900 text-white'
                                : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                            }`}
                          >
                            {role}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <span className="block text-sm font-medium text-navy-900">
                      Learning Experience Level
                    </span>
                    <div className="mt-2 grid gap-2.5 sm:grid-cols-3">
                      {EXPERIENCE_LEVELS.map((lvl) => (
                        <button
                          key={lvl.value}
                          type="button"
                          onClick={() => {
                            setForm((prev) => ({ ...prev, experience_level: lvl.value }));
                          }}
                          className={`rounded-lg border p-3 text-left transition-colors ${
                            form.experience_level === lvl.value
                              ? 'border-royal-600 bg-royal-50'
                              : 'border-slate-200 bg-white hover:border-slate-300'
                          }`}
                        >
                          <p className="text-sm font-semibold text-navy-900">{lvl.label}</p>
                          <p className="mt-0.5 text-xs text-slate-500">{lvl.note}</p>
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label
                        htmlFor="short-term-goal"
                        className="block text-sm font-medium text-navy-900"
                      >
                        Short-Term Goal (3–6 months)
                      </label>
                      <textarea
                        id="short-term-goal"
                        rows={3}
                        value={form.short_term_goal}
                        onChange={(e) => {
                          setForm((prev) => ({ ...prev, short_term_goal: e.target.value }));
                        }}
                        placeholder="e.g., Build backend API mastery and complete an applied internship project."
                        className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                      />
                    </div>

                    <div>
                      <label
                        htmlFor="long-term-goal"
                        className="block text-sm font-medium text-navy-900"
                      >
                        Long-Term Goal (1–3 years, Optional)
                      </label>
                      <textarea
                        id="long-term-goal"
                        rows={3}
                        value={form.long_term_goal}
                        onChange={(e) => {
                          setForm((prev) => ({ ...prev, long_term_goal: e.target.value }));
                        }}
                        placeholder="e.g., Specialize as an AI Engineer building reliable production ML systems."
                        className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-royal-600 focus:outline-none focus:ring-2 focus:ring-royal-100"
                      />
                    </div>
                  </div>

                  <div>
                    <span className="block text-sm font-medium text-navy-900">
                      Available Daily Learning Time
                    </span>
                    <div className="mt-2.5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                      {DAILY_TIME_OPTIONS.map((option) => {
                        const selected = form.daily_learning_minutes === option.minutes;
                        return (
                          <button
                            key={option.minutes}
                            type="button"
                            onClick={() => {
                              setForm((prev) => ({
                                ...prev,
                                daily_learning_minutes: option.minutes,
                              }));
                            }}
                            className={`rounded-lg border p-3 text-left transition-colors ${
                              selected
                                ? 'border-royal-600 bg-royal-50'
                                : 'border-slate-200 bg-white hover:border-slate-300'
                            }`}
                          >
                            <p className="text-sm font-semibold text-navy-900">{option.label}</p>
                            <p className="mt-0.5 text-xs text-slate-500">{option.note}</p>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              )}

              {step === 3 && (
                <div className="space-y-4">
                  <PhaseNotice message="Saving persists your profile to local SQLite and updates personalized career recommendations automatically." />

                  <dl className="grid gap-4 rounded-xl border border-slate-200 bg-slate-50/60 p-4 sm:grid-cols-2">
                    <div>
                      <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                        Academic Year &amp; Department
                      </dt>
                      <dd className="mt-1 text-sm font-medium text-navy-900">
                        {form.academic_year} • {form.department}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                        Experience &amp; Daily Time
                      </dt>
                      <dd className="mt-1 text-sm font-medium text-navy-900">
                        {form.experience_level} • {form.daily_learning_minutes} min/day
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                        Self-Reported Skills
                      </dt>
                      <dd className="mt-1 flex flex-wrap gap-1">
                        {form.self_reported_skills.length === 0 ? (
                          <span className="text-xs text-slate-500">None entered</span>
                        ) : (
                          form.self_reported_skills.map((item) => (
                            <Badge key={item} variant="royal">
                              {item}
                            </Badge>
                          ))
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                        Assessment-Verified Skills
                      </dt>
                      <dd className="mt-1 flex flex-wrap gap-1">
                        {verifiedSkills.length === 0 ? (
                          <span className="text-xs text-slate-500">
                            No completed assessments yet
                          </span>
                        ) : (
                          verifiedSkills.map((item) => (
                            <Badge key={item} variant="success">
                              {item}
                            </Badge>
                          ))
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                        Career Interests
                      </dt>
                      <dd className="mt-1 flex flex-wrap gap-1">
                        {form.career_interests.map((item) => (
                          <Badge key={item} variant="ai">
                            {item}
                          </Badge>
                        ))}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                        Preferred Roles
                      </dt>
                      <dd className="mt-1 flex flex-wrap gap-1">
                        {form.preferred_roles.length === 0 ? (
                          <span className="text-xs text-slate-500">Open to all roles</span>
                        ) : (
                          form.preferred_roles.map((item) => (
                            <Badge key={item} variant="navy">
                              {item}
                            </Badge>
                          ))
                        )}
                      </dd>
                    </div>
                    <div className="sm:col-span-2">
                      <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                        Goals
                      </dt>
                      <dd className="mt-1 text-sm text-slate-800">
                        <strong>Short-term:</strong> {form.short_term_goal}
                        {form.long_term_goal && (
                          <>
                            <br />
                            <strong>Long-term:</strong> {form.long_term_goal}
                          </>
                        )}
                      </dd>
                    </div>
                  </dl>

                  {savedNotice && (
                    <div
                      role="status"
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-950"
                    >
                      <div className="flex items-center gap-2">
                        <CheckCircle2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                        <span>{savedNotice}</span>
                      </div>
                      <div className="flex gap-2">
                        <Link to="/careers" className="font-semibold underline">
                          View Career Recommendations
                        </Link>
                        <Link to="/assessments" className="font-semibold underline">
                          Take Skill Assessment
                        </Link>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {stepError && (
                <p role="alert" className="text-xs font-medium text-rose-600">
                  {stepError}
                </p>
              )}

              <div className="flex items-center justify-between border-t border-slate-100 pt-4">
                <Button type="button" variant="outline" onClick={handleBack} disabled={step === 0}>
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  Back
                </Button>

                {step < STEP_LABELS.length - 1 ? (
                  <Button type="button" variant="primary" onClick={handleNext}>
                    Continue
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                ) : (
                  <Button
                    type="button"
                    variant="secondary"
                    isLoading={saving}
                    onClick={() => {
                      void handleSaveProfile();
                    }}
                  >
                    Save Profile &amp; Update Recommendations
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
