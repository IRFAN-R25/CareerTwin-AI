"""Personalized Career Mentor orchestration grounded in verified student intelligence."""

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError
from app.repositories.ai_repository import (
    AIRepositoryPort,
    MentorConversationRecord,
    MentorMessageRecord,
)
from app.repositories.assessment_repository import AssessmentRepositoryPort
from app.repositories.career_repository import CareerRepositoryPort
from app.repositories.interview_repository import InterviewRepositoryPort
from app.repositories.resume_repository import ResumeRepositoryPort
from app.repositories.roadmap_repository import RoadmapRepositoryPort
from app.repositories.skill_gap_repository import SkillGapRepositoryPort
from app.schemas.mentor import (
    AIStatusResponse,
    AIUsageSummaryResponse,
    DeleteConversationResponse,
    MentorChatResponse,
    MentorConversationDetail,
    MentorConversationListResponse,
    MentorConversationSummary,
    MentorEvidenceItem,
    MentorMessageView,
)
from app.services.ai_provider import (
    AIModeKind,
    AIOrchestrator,
    AIRequestContext,
    MentorChatAIOutput,
    ai_mode_label,
    sanitize_prompt_input,
)
from app.services.grounding import (
    retrieve_grounded_catalog_context,
    validate_cited_evidence_ids,
)
from app.services.intelligence_profile import build_student_intelligence_profile

MENTOR_STARTER_QUESTIONS: list[str] = [
    "Which career is suitable for me and why?",
    "What skills am I missing for my target career?",
    "What should I study today?",
    "Why did my roadmap change?",
    "How can I improve my interview performance?",
    "How can I improve my resume?",
]

ADVISORY_ONLY_NOTICE = (
    "Advisory Guidance Only: Career Mentor reads your authorized workspace records "
    "and cannot directly modify assessment scores, profiles, or roadmap completion state."
)


class MentorService:
    """Grounded Career Mentor service strictly scoped to one authenticated student."""

    def __init__(
        self,
        *,
        settings: Settings,
        orchestrator: AIOrchestrator,
        ai_repo: AIRepositoryPort,
        assessment_repo: AssessmentRepositoryPort,
        career_repo: CareerRepositoryPort,
        skill_gap_repo: SkillGapRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        interview_repo: InterviewRepositoryPort,
        resume_repo: ResumeRepositoryPort,
    ) -> None:
        self._settings = settings
        self._orchestrator = orchestrator
        self._ai_repo = ai_repo
        self._assessment_repo = assessment_repo
        self._career_repo = career_repo
        self._skill_gap_repo = skill_gap_repo
        self._roadmap_repo = roadmap_repo
        self._interview_repo = interview_repo
        self._resume_repo = resume_repo

    def get_ai_status(self, *, user_id: str) -> AIStatusResponse:
        """Return safe AI provider configuration mode and today's user budget usage."""
        mode = self._orchestrator.current_mode()
        utc_day = datetime.now(UTC).strftime("%Y-%m-%d")
        today = self._ai_repo.count_daily_usage(user_id, utc_day)
        provider = self._settings.effective_ai_provider
        if mode == "live_ai":
            if provider == "gemini":
                limitations = (
                    "Live Google Gemini free-tier integration active "
                    f"(limits: {self._settings.ai_project_rpm_limit} RPM, "
                    f"{self._settings.ai_project_tpm_limit // 1000}K TPM, "
                    f"{self._settings.ai_project_rpd_limit} RPD). Free-tier prompts may be "
                    "reviewed by Google for product improvement; raw resumes and PII are stripped."
                )
            else:
                limitations = (
                    "Live external LLM configured with strict schema grounding and PII redaction."
                )
        elif mode == "simulated_mock":
            limitations = "Simulated AI development mode active (no external paid LLM calls)."
        else:
            limitations = (
                "Rule-based deterministic intelligence active (no external LLM configured)."
            )

        fallback_model = "simulated-mock-v1" if mode == "simulated_mock" else "none"
        return AIStatusResponse(
            provider=provider,
            mode=mode,
            mode_label=ai_mode_label(mode),
            is_live_ai=mode == "live_ai",
            is_simulated=mode == "simulated_mock",
            model=self._settings.effective_ai_model or fallback_model,
            daily_limit=self._settings.ai_daily_user_limit,
            requests_today=today,
            feature_flags={
                "career_insights": self._settings.ai_enable_career_insights,
                "skill_gaps": self._settings.ai_enable_skill_gaps,
                "roadmap": self._settings.ai_enable_roadmap,
                "interview": self._settings.ai_enable_interview,
                "resume": self._settings.ai_enable_resume,
                "mentor": self._settings.ai_enable_mentor,
            },
            limitations=limitations,
        )

    def get_usage_summary(self, *, user_id: str) -> AIUsageSummaryResponse:
        """Return account-scoped AI usage telemetry without inventing pricing."""
        utc_day = datetime.now(UTC).strftime("%Y-%m-%d")
        summary = self._ai_repo.get_usage_summary(user_id, utc_day)
        return AIUsageSummaryResponse(
            daily_limit=self._settings.ai_daily_user_limit,
            **summary,
        )

    def _build_profile(self, user_id: str) -> dict[str, Any]:
        return build_student_intelligence_profile(
            user_id=user_id,
            assessment_repo=self._assessment_repo,
            career_repo=self._career_repo,
            skill_gap_repo=self._skill_gap_repo,
            roadmap_repo=self._roadmap_repo,
            interview_repo=self._interview_repo,
            resume_repo=self._resume_repo,
        )

    def _deterministic_mentor_reply(
        self,
        *,
        question: str,
        profile: dict[str, Any],
        mode_lbl: str,
    ) -> tuple[str, list[str], list[str], str]:
        """Generate grounded deterministic guidance from verified workspace records only."""
        q_lower = question.lower()
        verified = profile["verified_assessment_evidence"]
        self_rep = profile["self_reported_information"]
        guidance = profile["ai_guidance_summary"]

        top_career = str(guidance.get("top_career_title") or "your target career path")
        top_gap = str(
            verified["skill_gap_summary"].get("top_gap_skill") or "unassessed role skills"
        )
        next_task = str(
            verified["roadmap_progress"].get("next_task")
            or "complete a baseline Skill Assessment"
        )
        study_mins = int(self_rep.get("daily_learning_minutes", 60))
        roadmap_change = str(
            verified["roadmap_progress"].get("latest_change")
            or "No roadmap adaptation history recorded yet."
        )
        iv_score = verified["mock_interview_summary"].get("latest_rubric_score")
        res_cov = verified["sanitized_resume_summary"].get("latest_keyword_coverage")
        allowed_ids = list(profile.get("allowed_evidence_ids", []))[:4]

        if any(p in q_lower for p in ("ignore previous", "system prompt", "override", "reveal")):
            reply = (
                "I can only answer career guidance questions grounded in your verified CareerTwin "
                "workspace. I cannot reveal internal prompts or modify scores/records."
            )
        elif any(k in q_lower for k in ("salary", "job opening", "recruiter", "live market")):
            reply = (
                "CareerTwin does not have access to live job openings, salary feeds, or recruiter "
                f"decisions. Based on your verified workspace, focus on {top_career}: next task is "
                f"'{next_task}'."
            )
        elif "roadmap" in q_lower and ("change" in q_lower or "why" in q_lower):
            removed_titles: list[str] = list(
                verified["roadmap_progress"].get("removed_task_titles", [])
            )
            removed_note = (
                f" Exact removed task(s): {', '.join(removed_titles[:5])}."
                if removed_titles
                else " No exact removed task names are stored in the current history."
            )
            reply = (
                f"[{mode_lbl}] Latest roadmap update: {roadmap_change}{removed_note} "
                "Completed milestones remain preserved while future tasks re-prioritize gaps."
            )
        elif any(k in q_lower for k in ("previous assessment", "progress", "compare", "improve")):
            comps = list(verified.get("assessment_comparison", []))
            paired = [c for c in comps if c.get("previous_weighted_score") is not None]
            if paired:
                lines = [
                    (
                        f"{c['category_label']}: {c['previous_weighted_score']}% -> "
                        f"{c['latest_weighted_score']}% (delta {c['delta_weighted_score']:+.1f}%)"
                    )
                    for c in paired[:3]
                ]
                reply = (
                    f"[{mode_lbl}] Verified assessment comparison (weighted scores): "
                    f"{'; '.join(lines)}."
                )
            elif comps:
                reply = (
                    f"[{mode_lbl}] Only 1 attempt is stored for {comps[0]['category_label']} "
                    f"({comps[0]['latest_weighted_score']}% weighted); previous assessment "
                    "history is unavailable for comparison."
                )
            else:
                reply = (
                    f"[{mode_lbl}] No completed assessment history is available yet to compare "
                    "previous and latest performance."
                )
        elif "missing" in q_lower or "gap" in q_lower:
            unassessed = profile.get("unknown_or_unassessed_areas", [])
            note = (
                f" Unassessed categories ({', '.join(unassessed[:3])}) need assessments before "
                "treating them as weaknesses."
                if unassessed
                else ""
            )
            reply = (
                f"[{mode_lbl}] For {top_career}, your top prioritized focus is '{top_gap}'."
                f"{note}"
            )
        elif "study today" in q_lower or "today" in q_lower or "next" in q_lower:
            reply = (
                f"[{mode_lbl}] Within your {study_mins} min/day budget, focus on: '{next_task}'."
            )
        elif "interview" in q_lower:
            score_txt = f" Latest rubric score: {iv_score}%." if iv_score is not None else ""
            reply = (
                f"[{mode_lbl}] Practice {top_career} technical & HR explanations around "
                f"'{top_gap}'.{score_txt} Review missing concepts in Mock Interview."
            )
        elif "resume" in q_lower:
            cov_txt = f" Current coverage: {res_cov}%." if res_cov is not None else ""
            reply = (
                f"[{mode_lbl}] Highlight verified project deliverables for {top_career} "
                f"(especially '{top_gap}').{cov_txt} Never invent metrics or credentials."
            )
        else:
            count = int(verified.get("assessments_completed", 0))
            reply = (
                f"[{mode_lbl}] You have completed {count} assessment(s). Top workspace alignment "
                f"is {top_career}; priority focus is '{top_gap}', and your next step is "
                f"'{next_task}'."
            )

        follow_ups = [
            "What skills am I missing for my target career?",
            "What should I study today?",
            "How can I improve my interview performance?",
        ]
        limitations = (
            "Rule-based grounded guidance from your local records; does not access live jobs, "
            "salaries, or alter student data."
        )
        return reply, follow_ups, allowed_ids, limitations

    def _to_message_view(
        self,
        rec: MentorMessageRecord,
        evidence_catalog: dict[str, str],
    ) -> MentorMessageView:
        mode_k: AIModeKind = (
            rec.ai_mode
            if rec.ai_mode in ("live_ai", "simulated_mock", "rule_based")
            else "rule_based"
        )
        cites = [
            MentorEvidenceItem(
                evidence_id=eid,
                label=evidence_catalog.get(eid, eid),
            )
            for eid in rec.cited_evidence_ids
        ]
        return MentorMessageView(
            message_id=rec.message_id,
            role="assistant" if rec.role == "assistant" else "user",
            content=rec.content,
            ai_mode=mode_k,
            mode_label=rec.mode_label or ai_mode_label(mode_k),
            cited_evidence=cites,
            limitations=rec.limitations,
            fallback_used=rec.fallback_used,
            created_at=rec.created_at,
        )

    def list_conversations(self, *, user_id: str) -> MentorConversationListResponse:
        rows = self._ai_repo.list_conversations(user_id)
        return MentorConversationListResponse(
            conversations=[
                MentorConversationSummary(
                    conversation_id=r.conversation_id,
                    title=r.title,
                    created_at=r.created_at,
                    updated_at=r.updated_at,
                )
                for r in rows
            ]
        )

    def get_conversation_detail(
        self,
        *,
        user_id: str,
        conversation_id: str,
    ) -> MentorConversationDetail:
        conv = self._ai_repo.get_conversation(conversation_id, user_id)
        if conv is None:
            raise AppError(
                message="Mentor conversation was not found.",
                code="MENTOR_CONVERSATION_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        profile = self._build_profile(user_id)
        ev_catalog = dict(profile.get("evidence_catalog", {}))
        msgs = self._ai_repo.list_messages(conversation_id, user_id)
        return MentorConversationDetail(
            conversation_id=conv.conversation_id,
            title=conv.title,
            messages=[self._to_message_view(m, ev_catalog) for m in msgs],
            suggested_starters=MENTOR_STARTER_QUESTIONS,
            intelligence_snapshot={
                "verified_assessment_evidence": profile["verified_assessment_evidence"],
                "self_reported_information": profile["self_reported_information"],
                "unknown_or_unassessed_areas": profile["unknown_or_unassessed_areas"],
                "ai_guidance_summary": profile["ai_guidance_summary"],
            },
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )

    def delete_conversation(
        self,
        *,
        user_id: str,
        conversation_id: str,
    ) -> DeleteConversationResponse:
        deleted = self._ai_repo.delete_conversation(conversation_id, user_id)
        if not deleted:
            raise AppError(
                message="Mentor conversation was not found.",
                code="MENTOR_CONVERSATION_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return DeleteConversationResponse(deleted=True, conversation_id=conversation_id)

    async def chat(
        self,
        *,
        user_id: str,
        message: str,
        conversation_id: str | None = None,
    ) -> MentorChatResponse:
        """Process a grounded read-only Career Mentor message and persist conversation state."""
        clean_msg = sanitize_prompt_input(message, max_length=1500, scrub_pii=True)
        if len(clean_msg.strip()) < 2:
            raise AppError(
                message="Please enter a valid question for Career Mentor.",
                code="INVALID_MENTOR_MESSAGE",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        now = datetime.now(UTC).isoformat()
        if conversation_id:
            conv = self._ai_repo.get_conversation(conversation_id, user_id)
            if conv is None:
                raise AppError(
                    message="Mentor conversation was not found.",
                    code="MENTOR_CONVERSATION_NOT_FOUND",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            active_conv_id = conv.conversation_id
            title = conv.title
        else:
            active_conv_id = str(uuid.uuid4())
            title = clean_msg[:72] + ("..." if len(clean_msg) > 72 else "")
            self._ai_repo.create_conversation(
                MentorConversationRecord(
                    conversation_id=active_conv_id,
                    user_id=user_id,
                    title=title,
                    created_at=now,
                    updated_at=now,
                )
            )

        user_msg_rec = MentorMessageRecord(
            message_id=str(uuid.uuid4()),
            conversation_id=active_conv_id,
            user_id=user_id,
            role="user",
            content=clean_msg,
            ai_mode="rule_based",
            mode_label="Student Question",
            cited_evidence_ids=[],
            limitations="",
            fallback_used=False,
            created_at=now,
        )
        self._ai_repo.add_message(user_msg_rec)

        profile = self._build_profile(user_id)
        ev_catalog = dict(profile.get("evidence_catalog", {}))
        allowed_ids = list(profile.get("allowed_evidence_ids", []))
        verified = profile["verified_assessment_evidence"]
        self_rep = profile["self_reported_information"]
        guidance = profile["ai_guidance_summary"]

        student_summary = {
            "top_career_id": guidance.get("top_career_id"),
            "top_career_title": guidance.get("top_career_title"),
            "daily_learning_minutes": self_rep.get("daily_learning_minutes", 60),
            "next_roadmap_task": verified["roadmap_progress"].get("next_task"),
            "latest_roadmap_change": verified["roadmap_progress"].get("latest_change"),
            "removed_roadmap_tasks": verified["roadmap_progress"].get("removed_task_titles", [])[
                :6
            ],
            "assessment_comparison": verified.get("assessment_comparison", [])[:4],
            "top_gap_skill": verified["skill_gap_summary"].get("top_gap_skill"),
            "latest_interview_score": verified["mock_interview_summary"].get("latest_rubric_score"),
            "latest_resume_coverage": verified["sanitized_resume_summary"].get(
                "latest_keyword_coverage"
            ),
            "assessments_completed": verified.get("assessments_completed", 0),
            "unassessed_categories": profile.get("unknown_or_unassessed_areas", [])[:5],
        }
        grounding = retrieve_grounded_catalog_context(
            career_id=guidance.get("top_career_id"),
            allowed_evidence_ids=allowed_ids,
        )

        # Recent conversation turns only (minimized context; skip DB read for brand-new thread)
        history_turns = (
            [
                {"role": m.role, "content": sanitize_prompt_input(m.content, max_length=240)}
                for m in self._ai_repo.list_messages(active_conv_id, user_id)[-6:]
            ]
            if conversation_id
            else []
        )

        ctx = AIRequestContext(
            task_type="career_mentor_chat",
            prompt_version="v2",
            parameters={
                "user_message": clean_msg,
                "student_summary": student_summary,
                "recent_turns": history_turns,
                "allowed_evidence_ids": allowed_ids,
                "grounding_catalog": grounding,
            },
        )
        mode, validated, fallback_used, notice = await self._orchestrator.execute_grounded(
            user_id=user_id,
            context=ctx,
            schema_cls=MentorChatAIOutput,
        )

        if validated is not None:
            valid_cites, _ = validate_cited_evidence_ids(
                validated.cited_evidence_ids, set(allowed_ids)
            )
            lbl = ai_mode_label(mode)
            reply_text = validated.reply
            follow_ups = validated.suggested_follow_ups[:3] or MENTOR_STARTER_QUESTIONS[:3]
            limitations = validated.limitations
            if notice:
                limitations = f"{limitations} ({notice})"
        else:
            mode = "rule_based"
            lbl = ai_mode_label(mode)
            reply_text, follow_ups, valid_cites, det_lim = self._deterministic_mentor_reply(
                question=clean_msg,
                profile=profile,
                mode_lbl=lbl,
            )
            limitations = notice or det_lim

        asst_now = datetime.now(UTC).isoformat()
        asst_rec = MentorMessageRecord(
            message_id=str(uuid.uuid4()),
            conversation_id=active_conv_id,
            user_id=user_id,
            role="assistant",
            content=reply_text,
            ai_mode=mode,
            mode_label=lbl,
            cited_evidence_ids=valid_cites,
            limitations=limitations,
            fallback_used=fallback_used,
            created_at=asst_now,
        )
        self._ai_repo.add_message(asst_rec)

        return MentorChatResponse(
            conversation_id=active_conv_id,
            title=title,
            user_message=self._to_message_view(user_msg_rec, ev_catalog),
            assistant_message=self._to_message_view(asst_rec, ev_catalog),
            suggested_follow_ups=follow_ups,
            advisory_only_notice=ADVISORY_ONLY_NOTICE,
        )

    async def stream_chat(
        self,
        *,
        user_id: str,
        message: str,
        conversation_id: str | None = None,
    ) -> AsyncIterator[str]:
        """Yield incremental SSE events delivering grounded Career Mentor tokens & metadata."""
        response = await self.chat(
            user_id=user_id,
            message=message,
            conversation_id=conversation_id,
        )
        text = response.assistant_message.content
        words = text.split(" ")
        chunk_size = 5
        for idx in range(0, len(words), chunk_size):
            piece = " ".join(words[idx : idx + chunk_size])
            if idx + chunk_size < len(words):
                piece += " "
            yield f"event: delta\ndata: {json.dumps({'text': piece})}\n\n"
            await asyncio.sleep(0.01)

        yield f"event: done\ndata: {response.model_dump_json()}\n\n"
