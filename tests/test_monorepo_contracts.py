"""Cross-repository contract and security hygiene checks for Phase 1."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_required_monorepo_directories_and_files_exist() -> None:
    """Verify the expected Phase 1 monorepo layout exists."""
    expected_paths = [
        REPO_ROOT / "frontend" / "package.json",
        REPO_ROOT / "frontend" / ".env.example",
        REPO_ROOT / "backend" / "pyproject.toml",
        REPO_ROOT / "backend" / ".env.example",
        REPO_ROOT / "docs" / "ARCHITECTURE.md",
        REPO_ROOT / "docs" / "SECURITY.md",
        REPO_ROOT / "supabase" / "README.md",
        REPO_ROOT / "supabase" / "migrations" / "0001_phase2_planned_schema.sql",
        REPO_ROOT / "supabase" / "migrations" / "0002_phase7_schema_and_rls.sql",
        REPO_ROOT / "supabase" / "migrations" / "0002_phase7_rollback.sql",
        REPO_ROOT / "supabase" / "migrations" / "0003_phase8_ai_and_mentor.sql",
        REPO_ROOT / "supabase" / "migrations" / "0003_phase8_rollback.sql",
        REPO_ROOT / "README.md",
        REPO_ROOT / ".gitignore",
    ]
    missing = [str(path.relative_to(REPO_ROOT)) for path in expected_paths if not path.exists()]
    assert missing == [], f"Missing required monorepo files: {missing}"


def test_no_hardcoded_secrets_in_source() -> None:
    """Scan backend, frontend, and SQL files for accidental API keys or private keys."""
    import re

    secret_patterns = [
        re.compile(r"sb_secret_[A-Za-z0-9_-]{12,}"),
        re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
        re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"),
        re.compile(r"eyJhbGciOi[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\."),
    ]
    scan_roots = [
        REPO_ROOT / "backend" / "app",
        REPO_ROOT / "frontend" / "src",
        REPO_ROOT / "supabase",
        REPO_ROOT / ".env.example",
        REPO_ROOT / "backend" / ".env.example",
        REPO_ROOT / "frontend" / ".env.example",
    ]
    hits: list[str] = []
    for root in scan_roots:
        files = [root] if root.is_file() else [p for p in root.rglob("*") if p.is_file()]
        for file_path in files:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            for pattern in secret_patterns:
                if pattern.search(content):
                    hits.append(f"{file_path.relative_to(REPO_ROOT)} matched {pattern.pattern}")
    assert hits == [], f"Potential hardcoded secret(s) detected: {hits}"


def test_no_real_env_files_committed() -> None:
    """Ensure local .env files are not created inside repo templates unexpectedly."""
    for folder in [REPO_ROOT, REPO_ROOT / "frontend", REPO_ROOT / "backend"]:
        assert not (folder / ".env").exists(), f"Unexpected .env file present in {folder}"


def test_gitignore_excludes_env_and_dependencies() -> None:
    """Verify .gitignore protects environment files and build artifacts."""
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in [".env", "node_modules/", ".venv/", "dist/"]:
        assert pattern in gitignore
