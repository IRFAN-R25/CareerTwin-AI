export type ConnectionState = 'checking' | 'connected' | 'disconnected';
export type AIModeKind = 'live_ai' | 'simulated_mock' | 'rule_based';

export interface CareerInsightsAIOutput {
  why_it_matches: string;
  supporting_strengths: string[];
  missing_skills_explanation: string;
  alternative_career_ids: string[];
  learning_challenges: string;
  recommended_next_steps: string[];
  reassessment_impact_note: string;
  cited_evidence_ids: string[];
  limitations: string;
}

export interface SkillGapInsightsAIOutput {
  priority_summary: string;
  dependency_explanation: string;
  recommended_sequence: string[];
  practice_ideas: string[];
  project_ideas: string[];
  estimated_effort_range: string;
  reassessment_strategy: string;
  cited_evidence_ids: string[];
}

export interface SemanticInterviewAIOutput {
  conceptual_understanding: string;
  recognized_alternative_reasoning: string | null;
  strengths: string[];
  missing_concepts: string[];
  technical_inaccuracies: string[];
  suggested_improvements: string[];
  follow_up_question: string;
  practice_activities: string[];
  cited_evidence_ids: string[];
}

export interface ResumeAIOutput {
  summary: string;
  next_step: string;
  achievement_rewrite_tips: string[];
  project_framing_tips: string[];
  interview_prep_topics: string[];
  cited_evidence_ids: string[];
}

export interface AIStatusResponse {
  provider: string;
  mode: AIModeKind;
  mode_label: string;
  is_live_ai: boolean;
  is_simulated: boolean;
  model: string;
  daily_limit: number;
  requests_today: number;
  feature_flags: Record<string, boolean>;
  limitations: string;
}

export interface AIUsageSummaryResponse {
  total_requests: number;
  requests_today: number;
  daily_limit: number;
  fallback_events: number;
  reported_input_tokens: number | null;
  reported_output_tokens: number | null;
  estimated_cost_usd: number | null;
  requests_by_feature: Record<string, number>;
}

export interface MentorEvidenceItem {
  evidence_id: string;
  label: string;
}

export interface MentorMessageView {
  message_id: string;
  role: 'user' | 'assistant';
  content: string;
  ai_mode: AIModeKind;
  mode_label: string;
  cited_evidence: MentorEvidenceItem[];
  limitations: string;
  fallback_used: boolean;
  created_at: string;
}

export interface MentorChatResponse {
  conversation_id: string;
  title: string;
  user_message: MentorMessageView;
  assistant_message: MentorMessageView;
  suggested_follow_ups: string[];
  advisory_only_notice: string;
}

export interface MentorConversationSummary {
  conversation_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface MentorConversationListResponse {
  conversations: MentorConversationSummary[];
}

export interface DeleteConversationResponsePlaceholder {
  deleted: boolean;
}

// --- Phase 9: Account-Scoped Student Analytics Contracts ---

export interface SkillMasteryPoint {
  category: string;
  category_label: string;
  proficiency_score: number | null;
  demonstrated_level: string | null;
  questions_answered: number;
  is_assessed: boolean;
}

export interface AssessmentTrendPoint {
  session_id: string;
  assessment_title: string;
  category_label: string;
  overall_score: number;
  raw_accuracy: number;
  questions_answered: number;
  completed_at: string;
  date_label: string;
}

export interface ReassessmentImprovementItem {
  category: string;
  category_label: string;
  attempts_count: number;
  first_score: number;
  latest_score: number;
  score_delta: number;
}

export interface CareerAlignmentPoint {
  career_id: string;
  title: string;
  alignment_score: number;
  evidence_coverage: number;
}

export interface InterviewTrendPoint {
  session_id: string;
  career_title: string;
  mode: string;
  rubric_score: number;
  created_at: string;
  date_label: string;
}

export interface ResumeTrendPoint {
  analysis_id: string;
  career_title: string;
  keyword_coverage: number;
  jd_overlap: number | null;
  created_at: string;
  date_label: string;
}

export interface RoadmapVersionPoint {
  version_number: number;
  career_title: string;
  trigger_source: string;
  change_summary: string;
  created_at: string;
  date_label: string;
}

export interface PreparationMilestoneItem {
  key: string;
  label: string;
  completed: boolean;
  detail: string;
}

export interface StudentAnalyticsOverviewResponse {
  user_id: string;
  target_career_id: string | null;
  target_career_title: string | null;
  assessments_completed: number;
  overall_mastery_score: number | null;
  daily_learning_minutes: number;
  roadmap_completion_percentage: number;
  roadmap_completed_tasks: number;
  roadmap_total_tasks: number;
  estimated_completed_minutes: number;
  estimated_remaining_minutes: number;
  self_reported_skills: string[];
  demonstrated_skills: string[];
  unassessed_categories: string[];
  skill_gap_distribution: Record<string, number>;
  skill_mastery_series: SkillMasteryPoint[];
  career_alignment_comparison: CareerAlignmentPoint[];
  assessment_history_series: AssessmentTrendPoint[];
  reassessment_improvements: ReassessmentImprovementItem[];
  roadmap_version_trends: RoadmapVersionPoint[];
  interview_performance_series: InterviewTrendPoint[];
  resume_history_series: ResumeTrendPoint[];
  milestones: PreparationMilestoneItem[];
  disclaimer: string;
}

export interface MentorConversationDetail {
  conversation_id: string;
  title: string;
  messages: MentorMessageView[];
  suggested_starters: string[];
  intelligence_snapshot: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface DependencyStatus {
  name: string;
  status: 'connected' | 'not_configured' | 'degraded';
  notes: string;
}

export interface BackendHealthPayload {
  status: 'healthy' | 'degraded';
  service: string;
  environment: string;
  phase: string;
  timestamp: string;
  dependencies: DependencyStatus[];
}

export interface BackendVersionPayload {
  name: string;
  version: string;
  api_prefix: string;
  environment: string;
  python_version: string;
  ai_provider: string;
  phase: string;
}

export interface BackendConnectionSnapshot {
  state: ConnectionState;
  health: BackendHealthPayload | null;
  version: BackendVersionPayload | null;
  errorMessage: string | null;
  lastCheckedAt: string | null;
}

export interface PreviewRoadmapMilestone {
  id: string;
  weekLabel: string;
  title: string;
  focusArea: string;
  dailyTasks: {
    id: string;
    title: string;
    duration: string;
    type: 'Concept' | 'Practice' | 'Project';
    completedInPreview: boolean;
  }[];
}

export interface PreviewInterviewPrompt {
  id: string;
  mode: 'Technical' | 'HR';
  role: string;
  question: string;
  rubricDimensions: string[];
}

// --- Phase 2: Intelligent Skill Assessment Engine Domain Contracts ---

export type DifficultyLevel = 'beginner' | 'intermediate' | 'advanced';

export interface AssessmentSummary {
  id: string;
  title: string;
  category: string;
  category_group: string;
  description: string;
  question_count: number;
  estimated_minutes: number;
  available_question_pool: number;
  instructions: string[];
}

export interface AssessmentCatalogResponse {
  assessments: AssessmentSummary[];
  total_curated_questions: number;
  evaluation_method: string;
}

export interface ActiveQuestionPayload {
  question_id: string;
  category: string;
  category_label: string;
  difficulty: DifficultyLevel;
  prompt: string;
  options: string[];
  skill_tags: string[];
  question_number: number;
  total_questions: number;
}

export interface StartAssessmentResponse {
  session_id: string;
  session_token: string;
  assessment_id: string;
  assessment_title: string;
  starting_level: DifficultyLevel;
  current_difficulty: DifficultyLevel;
  total_questions: number;
  instructions: string[];
  first_question: ActiveQuestionPayload;
}

export interface SubmitAnswerRequest {
  question_id: string;
  selected_index: number | null;
  skipped: boolean;
}

export interface SubmitAnswerResponse {
  session_id: string;
  question_id: string;
  accepted: boolean;
  skipped: boolean;
  previous_difficulty: DifficultyLevel;
  next_difficulty: DifficultyLevel;
  difficulty_changed: boolean;
  adjustment_reason: string;
  answered_count: number;
  total_questions: number;
  ready_to_complete: boolean;
  next_question: ActiveQuestionPayload | null;
}

export interface TopicBreakdownItem {
  category: string;
  category_label: string;
  attempted: number;
  answered: number;
  correct: number;
  skipped: number;
  accuracy: number;
  weighted_score: number;
  highest_difficulty_cleared: string;
  status: string;
}

export interface SkillEvidenceItem {
  skill: string;
  category: string;
  score: number;
  evidence: string;
}

export interface RecommendedTopicItem {
  topic: string;
  category: string;
  priority: string;
  reason: string;
}

export interface DifficultyProgressionPoint {
  step: number;
  question_id: string;
  category: string;
  difficulty: DifficultyLevel;
  outcome: 'correct' | 'incorrect' | 'skipped';
  next_difficulty: DifficultyLevel;
  reason: string;
}

export interface QuestionReviewItem {
  question_id: string;
  question_order: number;
  category: string;
  category_label: string;
  difficulty: DifficultyLevel;
  prompt: string;
  options: string[];
  selected_index: number | null;
  skipped: boolean;
  is_correct: boolean;
  correct_index: number;
  explanation: string;
  skill_tags: string[];
}

export interface AssessmentResultResponse {
  session_id: string;
  assessment_id: string;
  assessment_title: string;
  starting_level: DifficultyLevel;
  completed_at: string;
  overall_score: number;
  raw_accuracy: number;
  completion_rate: number;
  questions_planned: number;
  questions_delivered: number;
  questions_answered: number;
  questions_correct: number;
  questions_skipped: number;
  is_incomplete: boolean;
  demonstrated_level: string;
  evidence_sufficiency: 'insufficient' | 'moderate' | 'sufficient';
  evaluation_method: string;
  topic_breakdown: TopicBreakdownItem[];
  strongest_skills: SkillEvidenceItem[];
  weakest_skills: SkillEvidenceItem[];
  recommended_topics: RecommendedTopicItem[];
  evidence_and_limitations: string[];
  difficulty_progression: DifficultyProgressionPoint[];
  question_reviews: QuestionReviewItem[];
  disclaimer: string;
}

export interface AssessmentHistoryEntry {
  session_id: string;
  assessment_id: string;
  assessment_title: string;
  overall_score: number;
  raw_accuracy: number;
  demonstrated_level: string;
  evidence_sufficiency: string;
  questions_answered: number;
  questions_planned: number;
  is_incomplete: boolean;
  completed_at: string;
}

export interface AssessmentHistoryResponse {
  client_id: string;
  sessions: AssessmentHistoryEntry[];
}

export interface SkillProfileCategoryEntry {
  category: string;
  category_label: string;
  group: string;
  status: string;
  proficiency_score: number | null;
  assessments_count: number;
  questions_answered: number;
  questions_correct: number;
}

export interface StudentSkillProfileResponse {
  client_id: string;
  assessments_completed: number;
  categories_assessed: number;
  total_categories: number;
  overall_mastery_score: number | null;
  strongest_categories: string[];
  focus_categories: string[];
  skills: SkillProfileCategoryEntry[];
  evaluation_method: string;
  disclaimer: string;
}

// --- Phase 3: Student Career Profile & Recommendation Engine Contracts ---

export interface StudentCareerProfileRequest {
  department: string;
  academic_year: string;
  self_reported_skills: string[];
  career_interests: string[];
  preferred_roles: string[];
  experience_level: DifficultyLevel;
  daily_learning_minutes: number;
  short_term_goal: string;
  long_term_goal: string;
}

export interface StudentCareerProfileResponse extends StudentCareerProfileRequest {
  client_id: string;
  configured: boolean;
  assessment_verified_skills: string[];
  updated_at: string | null;
}

export interface CareerSkillWeightView {
  skill: string;
  weight: number;
  assessment_category: string | null;
}

export interface CareerSummaryView {
  id: string;
  title: string;
  domain: string;
  description: string;
  required_technical_skills: CareerSkillWeightView[];
  relevant_soft_skills: string[];
  foundational_prerequisites: string[];
  learning_objectives: string[];
  is_saved: boolean;
}

export interface CareerCatalogResponse {
  careers: CareerSummaryView[];
  total_count: number;
}

export interface ScoreBreakdownView {
  assessment_alignment: number;
  interest_alignment: number;
  preference_alignment: number;
  experience_alignment: number;
  prerequisite_alignment: number;
  weights_used: Record<string, number>;
}

export interface CareerRecommendationItem {
  rank: number;
  career_id: string;
  title: string;
  domain: string;
  description: string;
  alignment_score: number;
  evidence_coverage: number;
  evidence_status: 'insufficient' | 'partial' | 'strong';
  readiness_note: string;
  score_breakdown: ScoreBreakdownView;
  verified_matched_skills: string[];
  self_reported_matched_skills: string[];
  unassessed_skills: string[];
  missing_skills: string[];
  recommended_next_assessments: string[];
  explanation_reasons: string[];
  ai_personalized_explanation: string | null;
  ai_insights?: CareerInsightsAIOutput | null;
  is_saved: boolean;
}

export interface RecommendationListResponse {
  client_id: string;
  snapshot_id: string | null;
  generated_at: string;
  trigger_source: string;
  profile_configured: boolean;
  assessments_completed: number;
  explanation_engine: 'rule_based_deterministic' | 'hybrid_llm_enhanced';
  ai_provider_active: boolean;
  ai_provider_label: string;
  ai_mode?: AIModeKind;
  ai_mode_label?: string;
  ai_fallback_used?: boolean;
  ai_limitations?: string | null;
  recommendations: CareerRecommendationItem[];
  disclaimer: string;
}

export interface CareerDetailResponse {
  id: string;
  title: string;
  domain: string;
  description: string;
  required_technical_skills: CareerSkillWeightView[];
  relevant_soft_skills: string[];
  foundational_prerequisites: string[];
  typical_responsibilities: string[];
  beginner_projects: string[];
  learning_objectives: string[];
  is_saved: boolean;
  personalized_alignment: CareerRecommendationItem | null;
}

export interface CareerCompareResponse {
  compared_careers: CareerDetailResponse[];
  comparison_notes: string[];
}

export interface SavedCareerEntry {
  career_id: string;
  title: string;
  domain: string;
  notes: string;
  saved_at: string;
}

export interface SavedCareersResponse {
  client_id: string;
  saved_careers: SavedCareerEntry[];
}

export interface RecommendationHistoryEntry {
  snapshot_id: string;
  trigger_source: string;
  top_career_id: string;
  top_career_title: string;
  top_score: number;
  explanation_engine: string;
  created_at: string;
}

export interface RecommendationHistoryResponse {
  client_id: string;
  history: RecommendationHistoryEntry[];
}

// --- Phase 4: Intelligent Skill Gap Analysis Contracts ---

export type SkillGapClassification =
  | 'demonstrated_strength'
  | 'developing_skill'
  | 'verified_skill_gap'
  | 'self_reported_unverified'
  | 'unassessed';

export type LearningPriorityLevel = 'high' | 'medium' | 'low';

export interface SkillGapItem {
  skill: string;
  weight: number;
  tier: 'foundational' | 'core' | 'advanced';
  classification: SkillGapClassification;
  classification_label: string;
  priority: LearningPriorityLevel;
  priority_score: number;
  current_proficiency: number | null;
  target_proficiency: number;
  gap_points: number | null;
  domain_context_score: number | null;
  is_framework_specific: boolean;
  assessment_category: string | null;
  assessment_category_label: string | null;
  questions_answered: number;
  uncertainty_flag: boolean;
  prerequisite_blocked: boolean;
  prerequisites: string[];
  why_it_matters: string;
  evidence_note: string;
  recommended_action: string;
  practical_exercise: string;
  relevant_reassessment: string | null;
}

export interface MissingPrerequisiteItem {
  prerequisite: string;
  status: 'verified_gap' | 'unverified' | 'partially_met';
  impacted_skills: string[];
  reason: string;
}

export interface LearningPriorityItem {
  rank: number;
  skill: string;
  priority: LearningPriorityLevel;
  priority_score: number;
  classification: SkillGapClassification;
  target_proficiency: number;
  current_proficiency: number | null;
  recommended_action: string;
  practical_exercise: string;
  relevant_reassessment: string | null;
  rationale: string;
}

export interface RoadmapHandoffPayload {
  target_career_id: string;
  target_career_title: string;
  daily_learning_minutes: number;
  ordered_focus_categories: string[];
  foundational_first_skills: string[];
  assessments_needed_first: string[];
}

export interface SkillGapAnalysisResponse {
  client_id: string;
  snapshot_id: string | null;
  generated_at: string;
  trigger_source: string;
  career_id: string;
  career_title: string;
  domain: string;
  assessment_evidence_coverage: number;
  career_preparation_progress: number;
  evidence_sufficiency: 'insufficient' | 'partial' | 'strong';
  explanation_engine: 'rule_based_deterministic' | 'hybrid_llm_enhanced';
  ai_provider_active: boolean;
  ai_provider_label: string;
  ai_mode?: AIModeKind;
  ai_mode_label?: string;
  ai_fallback_used?: boolean;
  ai_personalized_summary: string | null;
  ai_insights?: SkillGapInsightsAIOutput | null;
  ai_limitations?: string | null;
  counts_by_classification: Record<string, number>;
  skills: SkillGapItem[];
  missing_prerequisites: MissingPrerequisiteItem[];
  learning_priorities: LearningPriorityItem[];
  recommended_next_assessments: string[];
  evidence_and_uncertainty_notes: string[];
  roadmap_handoff: RoadmapHandoffPayload;
  disclaimer: string;
}

export interface SkillGapHistoryEntry {
  snapshot_id: string;
  career_id: string;
  career_title: string;
  trigger_source: string;
  career_preparation_progress: number;
  assessment_evidence_coverage: number;
  verified_gaps_count: number;
  explanation_engine: string;
  created_at: string;
}

export interface SkillGapHistoryResponse {
  client_id: string;
  history: SkillGapHistoryEntry[];
}

// --- Phase 5: Adaptive Learning Roadmap Contracts ---

export type RoadmapTaskType = 'Assessment' | 'Concept' | 'Practice' | 'Project' | 'Revision';

export interface RoadmapTaskItem {
  task_id: string;
  week_number: number;
  day_number: number;
  title: string;
  skill: string;
  task_type: RoadmapTaskType;
  estimated_minutes: number;
  priority: LearningPriorityLevel;
  learning_objectives: string[];
  practical_exercise: string;
  resource_guidance: string[];
  reassessment_category: string | null;
  completed: boolean;
  completed_at: string | null;
  preserved_from_previous: boolean;
  adaptation_note: string | null;
  completion_criterion?: string | null;
  ai_generated?: boolean;
}

export interface RoadmapWeekPlan {
  week_number: number;
  week_label: string;
  focus_theme: string;
  total_minutes: number;
  tasks: RoadmapTaskItem[];
}

export interface RoadmapUpdateHistoryEntry {
  version_number: number;
  career_id: string;
  career_title: string;
  trigger_source: string;
  change_summary: string;
  reasons: string[];
  created_at: string;
}

export interface LearningRoadmapResponse {
  client_id: string;
  roadmap_id: string;
  version_number: number;
  career_id: string;
  career_title: string;
  domain: string;
  daily_learning_minutes: number;
  total_tasks: number;
  completed_tasks: number;
  completion_percentage: number;
  estimated_total_minutes: number;
  estimated_remaining_minutes: number;
  explanation_engine: 'rule_based_deterministic' | 'hybrid_llm_enhanced';
  ai_provider_active: boolean;
  ai_provider_label: string;
  ai_mode?: AIModeKind;
  ai_mode_label?: string;
  ai_fallback_used?: boolean;
  ai_personalized_summary: string | null;
  ai_limitations?: string | null;
  adaptation_summary: string;
  adaptation_reasons: string[];
  weeks: RoadmapWeekPlan[];
  history: RoadmapUpdateHistoryEntry[];
  disclaimer: string;
}

export interface RoadmapHistoryResponse {
  client_id: string;
  history: RoadmapUpdateHistoryEntry[];
}

// --- Phase 6: Job Preparation Suite Contracts ---

export type InterviewMode = 'technical' | 'hr';

export interface InterviewQuestionView {
  question_id: string;
  order_index: number;
  mode: InterviewMode;
  skill_focus: string;
  difficulty: DifficultyLevel;
  prompt: string;
  personalization_reason: string;
  evaluation_criteria: string[];
  answered: boolean;
}

export interface CriterionEvaluationItem {
  criterion: string;
  met: boolean;
  detail: string;
}

export interface InterviewAnswerEvaluation {
  question_id: string;
  skill_focus: string;
  prompt: string;
  answer_word_count: number;
  rubric_score: number;
  matched_concepts: string[];
  missing_concepts: string[];
  criterion_breakdown: CriterionEvaluationItem[];
  feedback_summary: string;
  suggested_improvements: string[];
  reference_answer: string;
  ai_semantic_feedback: string | null;
  semantic_feedback?: SemanticInterviewAIOutput | null;
  ai_mode?: AIModeKind;
  ai_mode_label?: string;
  ai_fallback_used?: boolean;
  evaluation_engine: 'rule_based_deterministic' | 'hybrid_llm_enhanced';
  limitation_note: string;
}

export interface InterviewSessionDetail {
  session_id: string;
  client_id: string;
  career_id: string;
  career_title: string;
  mode: InterviewMode;
  status: 'in_progress' | 'completed';
  total_questions: number;
  answered_count: number;
  overall_rubric_score: number | null;
  evaluation_engine: 'rule_based_deterministic' | 'hybrid_llm_enhanced';
  ai_provider_active: boolean;
  ai_provider_label: string;
  ai_mode?: AIModeKind;
  ai_mode_label?: string;
  ai_fallback_used?: boolean;
  ai_limitations?: string | null;
  questions: InterviewQuestionView[];
  evaluations: InterviewAnswerEvaluation[];
  improvement_recommendations: string[];
  disclaimer: string;
  created_at: string;
  completed_at: string | null;
}

export interface InterviewHistoryEntry {
  session_id: string;
  career_id: string;
  career_title: string;
  mode: InterviewMode;
  status: 'in_progress' | 'completed';
  answered_count: number;
  total_questions: number;
  overall_rubric_score: number | null;
  top_improvement: string;
  evaluation_engine: string;
  created_at: string;
  completed_at: string | null;
}

export interface InterviewHistoryResponse {
  client_id: string;
  history: InterviewHistoryEntry[];
}

export interface ResumeAnalysisResponse {
  analysis_id: string;
  client_id: string;
  career_id: string;
  career_title: string;
  source_type: 'pdf' | 'txt';
  extracted_word_count: number;
  extracted_char_count: number;
  keyword_coverage_percentage: number;
  jd_keyword_overlap_percentage: number | null;
  matched_skills: string[];
  missing_keywords: string[];
  matched_jd_keywords: string[];
  missing_jd_keywords: string[];
  present_sections: string[];
  incomplete_sections: string[];
  improvement_opportunities: string[];
  recommended_projects: string[];
  recommended_learning_actions: string[];
  analysis_engine: 'rule_based_deterministic' | 'hybrid_llm_enhanced';
  ai_provider_active: boolean;
  ai_provider_label: string;
  ai_mode?: AIModeKind;
  ai_mode_label?: string;
  ai_fallback_used?: boolean;
  ai_consent_granted?: boolean;
  ai_tailored_advice: string | null;
  ai_insights?: ResumeAIOutput | null;
  ai_limitations?: string | null;
  privacy_notice: string;
  disclaimer: string;
  created_at: string;
}

export interface ResumeHistoryEntry {
  analysis_id: string;
  career_id: string;
  career_title: string;
  source_type: 'pdf' | 'txt';
  extracted_word_count: number;
  keyword_coverage_percentage: number;
  jd_keyword_overlap_percentage: number | null;
  missing_keywords_count: number;
  top_improvement: string;
  created_at: string;
}

export interface ResumeHistoryResponse {
  client_id: string;
  history: ResumeHistoryEntry[];
}



