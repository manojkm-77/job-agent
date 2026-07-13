"""Database initialization and lightweight migrations.

Ensures all tables exist and that the ``jobs`` table carries the
columns added by the Search Agent (source, salary, skills, etc.).

For SQLite we cannot rely on ``CREATE TABLE IF NOT EXISTS`` to add
columns to a pre-existing table, so a small ALTER-based migration
fills any gaps. Other backends are left to Alembic in production.
"""
from __future__ import annotations

from sqlalchemy import inspect, text

from .base_class import Base
from . import models  # noqa: F401  (ensure models are registered)
from .session import engine

# (column_name, sqlite_type)
_JOBS_COLUMNS = [
    ("source", "VARCHAR"),
    ("source_id", "VARCHAR"),
    ("salary_min", "INTEGER"),
    ("salary_max", "INTEGER"),
    ("salary_currency", "VARCHAR"),
    ("experience", "VARCHAR"),
    ("skills", "TEXT"),
    ("posted_at", "TIMESTAMP"),
    ("raw_data", "TEXT"),
]


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _migrate_jobs_columns()


async def _migrate_jobs_columns() -> None:
    async with engine.begin() as conn:
        def _get_columns(sync_conn):
            return {c["name"]: c for c in inspect(sync_conn).get_columns("jobs")}

        existing = await conn.run_sync(_get_columns)
        for name, col_type in _JOBS_COLUMNS:
            if name not in existing:
                await conn.execute(text(f"ALTER TABLE jobs ADD COLUMN {name} {col_type}"))
