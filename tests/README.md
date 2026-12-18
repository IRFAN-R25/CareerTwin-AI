# Monorepo Integration & Contract Tests

This directory holds cross-service verification tests checking repository structure, environment templates, and secret hygiene across `frontend/`, `backend/`, `supabase/`, and `docs/`.

Run from `backend/` using the backend virtual environment:
```powershell
.\.venv\Scripts\python.exe -m pytest ..\tests
```
