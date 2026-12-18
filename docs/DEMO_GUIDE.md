# CareerTwin AI — Hackathon & Stakeholder Demo Guide (`v0.10.0`)

**Team:** BUG SLAYERS — SNAPDRAGON 2026 (Problem Statement 03: AI-Based Education & Career Guidance)

## 1. Local Demo Startup (`Simulated AI Development Mode`)
1. **Terminal 1 (Backend on `:8000`):**
   ```powershell
   cd C:\Projects\CareerTwin_AI\backend
   $env:AI_PROVIDER='mock'
   $env:AI_MODEL='careertwin-simulated-mock-v1'
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Terminal 2 (Frontend on `:5173`):**
   ```powershell
   cd C:\Projects\CareerTwin_AI\frontend
   npm run dev -- --host 127.0.0.1 --port 5173
   ```

## 2. 5-Minute Guided Walkthrough Script
1. **Authentication & Account Isolation (`/auth/sign-up`, `/auth/sign-in`)**: Show real client/server validation, isolated RSA-JWKS verification badge, and protected route redirection.
2. **Onboarding (`/onboarding`)**: Configure department, self-reported skills, interests, daily study minutes (`60 min/day`), and career goals.
3. **Adaptive Skill Assessment (`/assessments`)**: Start a 5-question Python or Web assessment, point out adaptive difficulty progression and explainability review post-completion (answers never leaked mid-session).
4. **Explainable Career Explorer & Skill Gaps (`/careers`, `/careers/ai_engineer`)**: Show hybrid scoring (`40/25/15/10/10`), skill-based filter, `"Simulated AI — development mode"` transparency badge, and clear separation between verified strengths, gaps, self-reported skills, and unknown unassessed areas.
5. **Adaptive Learning Roadmap (`/roadmap`)**: Generate a weekly/daily plan, check off Milestone 1 task, retake/refresh an assessment, and demonstrate completed-task preservation + version comparison rationale.
6. **Job Preparation Suite (`/interview`, `/resume`)**: Submit a technical interview answer (showing separate deterministic rubric score vs qualitative semantic feedback) and drag-and-drop a synthetic `.txt`/`.pdf` resume showing explicit PII-redacted AI consent and zero stored contact info.
7. **Grounded AI Career Mentor & Analytics (`/mentor`, `/analytics`, `/settings`)**: Ask `"What should I study today?"` to demonstrate grounded citations from student data, inspect real charts on Student Analytics, and show JSON data export + explicit account deletion in Settings.
