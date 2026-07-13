"""Tests for database models, session, and repository helpers."""
from __future__ import annotations

from jobagent.database import (
    Application,
    ApplicationStatus,
    Job,
    JobSource,
    JobStatus,
    ResumeProfile,
    application_exists,
    find_job,
    get_or_create_company,
    upsert_job,
)


async def test_init_creates_schema_and_insert(db):
    async with db.session_scope() as session:
        profile = ResumeProfile(full_name="Ada Lovelace", skills=["python", "sql"])
        session.add(profile)
    async with db.session_scope() as session:
        from sqlalchemy import select

        res = await session.execute(select(ResumeProfile))
        got = res.scalar_one()
        assert got.full_name == "Ada Lovelace"
        assert got.skills == ["python", "sql"]
        assert got.is_active is True
        assert got.created_at is not None


async def test_get_or_create_company_is_idempotent(db):
    async with db.session_scope() as session:
        c1 = await get_or_create_company(session, "Acme", website="https://acme.test")
        id1 = c1.id
    async with db.session_scope() as session:
        c2 = await get_or_create_company(session, "Acme")
        assert c2.id == id1


async def test_upsert_job_dedup(db):
    def make_job():
        return Job(
            source=JobSource.GREENHOUSE,
            external_id="abc-123",
            title="Backend Engineer",
            url="https://boards.greenhouse.io/acme/jobs/abc-123",
            description="Build APIs",
            requirements=["python"],
            keywords=["python", "fastapi"],
        )

    async with db.session_scope() as session:
        job, created = await upsert_job(session, make_job())
        assert created is True
        first_id = job.id

    async with db.session_scope() as session:
        job2, created2 = await upsert_job(session, make_job())
        assert created2 is False
        assert job2.id == first_id

    async with db.session_scope() as session:
        found = await find_job(session, JobSource.GREENHOUSE, "abc-123")
        assert found is not None
        assert found.status == JobStatus.DISCOVERED


async def test_application_exists_guard(db):
    async with db.session_scope() as session:
        job, _ = await upsert_job(
            session,
            Job(
                source=JobSource.LEVER,
                external_id="x1",
                title="SWE",
                url="https://jobs.lever.co/acme/x1",
            ),
        )
        job_id = job.id
        assert await application_exists(session, job_id) is False
        session.add(
            Application(job_id=job_id, status=ApplicationStatus.PREPARED)
        )
    async with db.session_scope() as session:
        assert await application_exists(session, job_id) is True


async def test_rollback_on_error(db):
    try:
        async with db.session_scope() as session:
            session.add(ResumeProfile(full_name="Temp"))
            raise RuntimeError("force rollback")
    except RuntimeError:
        pass
    async with db.session_scope() as session:
        from sqlalchemy import func, select

        count = await session.scalar(select(func.count()).select_from(ResumeProfile))
        assert count == 0
