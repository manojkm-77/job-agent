"""Data-access helpers (thin repository layer) for jobs and applications."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.logging import get_logger
from .enums import JobSource
from .models import Application, Company, Job

log = get_logger(__name__)


async def get_or_create_company(session: AsyncSession, name: str, **kwargs) -> Company:
    """Return an existing company by name or create a new one."""
    name = (name or "Unknown").strip() or "Unknown"
    res = await session.execute(select(Company).where(Company.name == name))
    company = res.scalar_one_or_none()
    if company is None:
        company = Company(name=name, **kwargs)
        session.add(company)
        await session.flush()
    return company


async def find_job(
    session: AsyncSession, source: JobSource, external_id: str
) -> Job | None:
    """Look up a job by its (source, external_id) natural key."""
    res = await session.execute(
        select(Job).where(Job.source == source, Job.external_id == external_id)
    )
    return res.scalar_one_or_none()


async def upsert_job(session: AsyncSession, job: Job) -> tuple[Job, bool]:
    """Insert the job if new; otherwise return the existing row.

    Returns (job, created). Deduplication is on (source, external_id).
    """
    existing = await find_job(session, job.source, job.external_id)
    if existing is not None:
        return existing, False
    session.add(job)
    await session.flush()
    return job, True


async def application_exists(session: AsyncSession, job_id: int) -> bool:
    """Return True if an application already exists for this job (dedup guard)."""
    res = await session.execute(
        select(Application.id).where(Application.job_id == job_id)
    )
    return res.first() is not None
