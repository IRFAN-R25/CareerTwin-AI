import { lazy, Suspense, type ReactNode } from 'react';
import { createBrowserRouter } from 'react-router-dom';
import { ProtectedRoute } from '@/components/auth/ProtectedRoute';
import { AppShell } from '@/components/layout/AppShell';
import { AuthLayout } from '@/components/layout/AuthLayout';
import { PublicLayout } from '@/components/layout/PublicLayout';
import { PageSkeleton } from '@/components/ui/StatusStates';

const LandingPage = lazy(() =>
  import('@/features/landing/LandingPage').then((m) => ({ default: m.LandingPage })),
);
const NotFoundPage = lazy(() =>
  import('@/features/not-found/NotFoundPage').then((m) => ({ default: m.NotFoundPage })),
);
const SignInPage = lazy(() =>
  import('@/features/auth/SignInPage').then((m) => ({ default: m.SignInPage })),
);
const SignUpPage = lazy(() =>
  import('@/features/auth/SignUpPage').then((m) => ({ default: m.SignUpPage })),
);
const ForgotPasswordPage = lazy(() =>
  import('@/features/auth/ForgotPasswordPage').then((m) => ({ default: m.ForgotPasswordPage })),
);
const ResetPasswordPage = lazy(() =>
  import('@/features/auth/ResetPasswordPage').then((m) => ({ default: m.ResetPasswordPage })),
);
const OnboardingPage = lazy(() =>
  import('@/features/onboarding/OnboardingPage').then((m) => ({ default: m.OnboardingPage })),
);
const DashboardPage = lazy(() =>
  import('@/features/dashboard/DashboardPage').then((m) => ({ default: m.DashboardPage })),
);
const StudentAnalyticsPage = lazy(() =>
  import('@/features/analytics/StudentAnalyticsPage').then((m) => ({
    default: m.StudentAnalyticsPage,
  })),
);
const CareerExplorerPage = lazy(() =>
  import('@/features/career-explorer/CareerExplorerPage').then((m) => ({
    default: m.CareerExplorerPage,
  })),
);
const CareerDetailPage = lazy(() =>
  import('@/features/career-explorer/CareerDetailPage').then((m) => ({
    default: m.CareerDetailPage,
  })),
);
const SkillAssessmentPage = lazy(() =>
  import('@/features/skill-assessment/SkillAssessmentPage').then((m) => ({
    default: m.SkillAssessmentPage,
  })),
);
const LearningRoadmapPage = lazy(() =>
  import('@/features/learning-roadmap/LearningRoadmapPage').then((m) => ({
    default: m.LearningRoadmapPage,
  })),
);
const MockInterviewPage = lazy(() =>
  import('@/features/mock-interview/MockInterviewPage').then((m) => ({
    default: m.MockInterviewPage,
  })),
);
const ResumeAnalyzerPage = lazy(() =>
  import('@/features/resume-analyzer/ResumeAnalyzerPage').then((m) => ({
    default: m.ResumeAnalyzerPage,
  })),
);
const CareerMentorPage = lazy(() =>
  import('@/features/career-mentor/CareerMentorPage').then((m) => ({
    default: m.CareerMentorPage,
  })),
);
const SettingsPage = lazy(() =>
  import('@/features/settings/SettingsPage').then((m) => ({ default: m.SettingsPage })),
);

function withSkeleton(node: ReactNode, label: string) {
  return <Suspense fallback={<PageSkeleton label={label} />}>{node}</Suspense>;
}

export const routerConfig = [
  {
    element: <PublicLayout />,
    children: [
      { path: '/', element: withSkeleton(<LandingPage />, 'Loading CareerTwin AI...') },
      { path: '*', element: withSkeleton(<NotFoundPage />, 'Loading page...') },
    ],
  },
  {
    path: '/auth',
    element: <AuthLayout />,
    children: [
      { path: 'sign-in', element: withSkeleton(<SignInPage />, 'Loading Sign In...') },
      { path: 'sign-up', element: withSkeleton(<SignUpPage />, 'Loading Sign Up...') },
      {
        path: 'forgot-password',
        element: withSkeleton(<ForgotPasswordPage />, 'Loading Password Recovery...'),
      },
      {
        path: 'reset-password',
        element: withSkeleton(<ResetPasswordPage />, 'Loading Password Reset...'),
      },
    ],
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/onboarding', element: withSkeleton(<OnboardingPage />, 'Loading Onboarding...') },
          { path: '/dashboard', element: withSkeleton(<DashboardPage />, 'Loading Dashboard...') },
          {
            path: '/analytics',
            element: withSkeleton(<StudentAnalyticsPage />, 'Loading Analytics...'),
          },
          { path: '/careers', element: withSkeleton(<CareerExplorerPage />, 'Loading Careers...') },
          {
            path: '/careers/:careerId',
            element: withSkeleton(<CareerDetailPage />, 'Loading Career Blueprint...'),
          },
          {
            path: '/assessments',
            element: withSkeleton(<SkillAssessmentPage />, 'Loading Skill Assessments...'),
          },
          { path: '/roadmap', element: withSkeleton(<LearningRoadmapPage />, 'Loading Roadmap...') },
          {
            path: '/interview',
            element: withSkeleton(<MockInterviewPage />, 'Loading Mock Interview...'),
          },
          {
            path: '/resume',
            element: withSkeleton(<ResumeAnalyzerPage />, 'Loading Resume Analyzer...'),
          },
          { path: '/mentor', element: withSkeleton(<CareerMentorPage />, 'Loading AI Mentor...') },
          { path: '/settings', element: withSkeleton(<SettingsPage />, 'Loading Settings...') },
        ],
      },
    ],
  },
];

export const router = createBrowserRouter(routerConfig);
