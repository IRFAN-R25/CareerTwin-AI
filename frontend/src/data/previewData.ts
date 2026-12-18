import type {
  PreviewInterviewPrompt,
  PreviewRoadmapMilestone,
} from '@/types/domain';

/**
 * Isolated UI Preview Data for Phase 4+ Modules (Roadmap, Mock Interview, Resume).
 *
 * NOTE: Phase 2 Skill Assessments and Phase 3 Career Recommendations are now
 * served live from the FastAPI backend + SQLite persistence layer.
 */

export const PREVIEW_ROADMAP_MILESTONES: PreviewRoadmapMilestone[] = [
  {
    id: 'week-1',
    weekLabel: 'Week 1 (Sample Layout)',
    title: 'Core Foundations & Diagnostic Baseline',
    focusArea: 'Assessment & Architecture',
    dailyTasks: [
      {
        id: 't-1',
        title: 'Complete student profile & career goal calibration',
        duration: '20 min',
        type: 'Concept',
        completedInPreview: false,
      },
      {
        id: 't-2',
        title: 'Baseline engineering & problem-solving diagnostic',
        duration: '30 min',
        type: 'Practice',
        completedInPreview: false,
      },
    ],
  },
  {
    id: 'week-2',
    weekLabel: 'Week 2 (Sample Layout)',
    title: 'Targeted Skill Gap Closure',
    focusArea: 'Backend & Data Modeling',
    dailyTasks: [
      {
        id: 't-3',
        title: 'Build typed schema validation exercises in Python',
        duration: '45 min',
        type: 'Practice',
        completedInPreview: false,
      },
      {
        id: 't-4',
        title: 'Mini-project: REST API health & error contract',
        duration: '60 min',
        type: 'Project',
        completedInPreview: false,
      },
    ],
  },
];

export const PREVIEW_SKILL_GAP_CHART = [
  { skill: 'TypeScript', currentTargetBaseline: 40, roleRequirement: 85 },
  { skill: 'Python / FastAPI', currentTargetBaseline: 45, roleRequirement: 80 },
  { skill: 'SQL & Modeling', currentTargetBaseline: 35, roleRequirement: 75 },
  { skill: 'System Design', currentTargetBaseline: 30, roleRequirement: 70 },
  { skill: 'Testing & QA', currentTargetBaseline: 50, roleRequirement: 80 },
];

export const PREVIEW_ROADMAP_HISTORY = [
  {
    id: 'hist-1',
    version: 'Template v0.1',
    trigger: 'Phase 4 UI Preview Placeholder',
    summary: 'Adaptive learning roadmap generation activates in Phase 4.',
  },
];

export const PREVIEW_INTERVIEW_PROMPTS: PreviewInterviewPrompt[] = [
  {
    id: 'int-tech-1',
    mode: 'Technical',
    role: 'Full Stack Developer',
    question:
      'Walk through how you structure validation and error handling between a React frontend and a FastAPI backend.',
    rubricDimensions: ['Clarity of Architecture', 'Input Validation', 'Security Awareness'],
  },
  {
    id: 'int-hr-1',
    mode: 'HR',
    role: 'AI Engineer',
    question:
      'Tell me about a time you identified a skill gap in a project and designed a structured plan to close it.',
    rubricDimensions: ['Self-Awareness', 'Execution Discipline', 'Outcome Reflection'],
  },
];
