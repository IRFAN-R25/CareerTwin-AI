import { createBrowserRouter } from 'react-router-dom';
import { ProtectedRoute } from '@/components/auth/ProtectedRoute';
import { AppShell } from '@/components/layout/AppShell';
import { AuthLayout } from '@/components/layout/AuthLayout';
import { PublicLayout } from '@/components/layout/PublicLayout';
import { ForgotPasswordPage } from '@/features/auth/ForgotPasswordPage';
import { ResetPasswordPage } from '@/features/auth/ResetPasswordPage';
import { SignInPage } from '@/features/auth/SignInPage';
import { SignUpPage } from '@/features/auth/SignUpPage';
import { CareerDetailPage } from '@/features/career-explorer/CareerDetailPage';
import { CareerExplorerPage } from '@/features/career-explorer/CareerExplorerPage';
import { CareerMentorPage } from '@/features/career-mentor/CareerMentorPage';
import { DashboardPage } from '@/features/dashboard/DashboardPage';
import { LandingPage } from '@/features/landing/LandingPage';
import { LearningRoadmapPage } from '@/features/learning-roadmap/LearningRoadmapPage';
import { MockInterviewPage } from '@/features/mock-interview/MockInterviewPage';
import { NotFoundPage } from '@/features/not-found/NotFoundPage';
import { OnboardingPage } from '@/features/onboarding/OnboardingPage';
import { ResumeAnalyzerPage } from '@/features/resume-analyzer/ResumeAnalyzerPage';
import { SettingsPage } from '@/features/settings/SettingsPage';
import { SkillAssessmentPage } from '@/features/skill-assessment/SkillAssessmentPage';

export const routerConfig = [
  {
    element: <PublicLayout />,
    children: [
      { path: '/', element: <LandingPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
  {
    path: '/auth',
    element: <AuthLayout />,
    children: [
      { path: 'sign-in', element: <SignInPage /> },
      { path: 'sign-up', element: <SignUpPage /> },
      { path: 'forgot-password', element: <ForgotPasswordPage /> },
      { path: 'reset-password', element: <ResetPasswordPage /> },
    ],
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/onboarding', element: <OnboardingPage /> },
          { path: '/dashboard', element: <DashboardPage /> },
          { path: '/careers', element: <CareerExplorerPage /> },
          { path: '/careers/:careerId', element: <CareerDetailPage /> },
          { path: '/assessments', element: <SkillAssessmentPage /> },
          { path: '/roadmap', element: <LearningRoadmapPage /> },
          { path: '/interview', element: <MockInterviewPage /> },
          { path: '/resume', element: <ResumeAnalyzerPage /> },
          { path: '/mentor', element: <CareerMentorPage /> },
          { path: '/settings', element: <SettingsPage /> },
        ],
      },
    ],
  },
];

export const router = createBrowserRouter(routerConfig);
