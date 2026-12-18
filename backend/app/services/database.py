"""Database port and persistence adapters (SQLite local + PostgreSQL RLS)."""

from typing import Protocol, runtime_checkable

from app.repositories.assessment_repository import AssessmentRepositoryPort


@runtime_checkable
class DatabasePort(Protocol):
    """Abstract persistence port to isolate domain logic from database clients."""

    async def health_check(self) -> bool:
        """Verify database connectivity."""
        ...


class SQLiteDatabaseAdapter:
    """Local SQLite persistence health adapter."""

    def __init__(self, repository: AssessmentRepositoryPort) -> None:
        self._repository = repository

    async def health_check(self) -> bool:
        return self._repository.health_check()


class PostgresDatabaseAdapter:
    """PostgreSQL persistence health adapter for Supabase / Postgres connections."""

    def __init__(self, repository: AssessmentRepositoryPort) -> None:
        self._repository = repository

    async def health_check(self) -> bool:
        return self._repository.health_check()


class UnconfiguredDatabaseAdapter:
    """Placeholder indicating cloud Supabase PostgreSQL is not yet connected."""

    async def health_check(self) -> bool:
        return False
