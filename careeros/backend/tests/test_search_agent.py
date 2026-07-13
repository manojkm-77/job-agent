import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import datetime, timezone

import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.db.base_class import Base
from app.db.models import Job, Company
from app.db.session import SessionLocal, get_db
from app.search.agent import SearchAgent
from app.search.dedupe import Deduplicator
from app.search.fetcher import FetchRequest, FetchResponse
from app.search.models import NormalizedJob
from app.search.normalize import (
    clean_description,
    extract_skills,
    normalize_company,
    normalize_location,
    parse_experience,
    parse_iso_datetime,
    parse_salary,
)
from app.search.sources.base import BaseSource, SearchContext
from app.search.sources.greenhouse import GreenhouseBaseSource, CloudflareSource
from app.search.sources.lever import LeverSource
from app.search.sources.ashby import AshbyBaseSource
from app.search.sources.amazon import AmazonCareersSource
from app.search.sources.apple import AppleCareersSource
from app.search.sources.nvidia import NVIDIACareersSource
from app.search.sources.google import GoogleCareersSource
from app.search.store import SearchStore


# ---------------------------------------------------------------------------
# Normalize
# ---------------------------------------------------------------------------
def test_normalize_company():
    assert normalize_company("  stripe  ") == "Stripe"
    assert normalize_company("GOOGLE") == "GOOGLE"
    assert normalize_company("") is None


def test_normalize_location():
    assert normalize_location("Remote - US") == "Remote (US)"
    assert normalize_location("  San Francisco, CA ") == "San Francisco, CA"
    assert normalize_location("remote") == "Remote"
    assert normalize_location("") is None


def test_parse_salary():
    lo, hi, cur = parse_salary("Salary: $120,000 - $160,000 per year")
    assert lo == 120000
    assert hi == 160000
    assert cur == "USD"


def test_parse_salary_k():
    lo, hi, cur = parse_salary("Compensation $90k-130k")
    assert lo == 90000
    assert hi == 130000


def test_parse_salary_eur():
    lo, hi, cur = parse_salary("Salaire 60k EUR")
    assert lo == 60000
    assert cur == "EUR"


def test_parse_salary_none():
    lo, hi, cur = parse_salary("No salary info here")
    assert lo is None and hi is None


def test_parse_experience():
    assert parse_experience("We require 3-5 years of experience") == "3-5 years"
    assert parse_experience("At least 2 years") == "2+ years"
    assert parse_experience("No experience required") is None


def test_extract_skills():
    skills = extract_skills("We use Python, React and AWS daily")
    assert "Python" in skills
    assert "React" in skills
    assert "AWS" in skills


def test_clean_description():
    cleaned = clean_description("<p>Hello <b>world</b> &amp; co</p>")
    assert "<" not in cleaned
    assert "Hello" in cleaned
    assert "world" in cleaned
    assert "&amp;" not in cleaned  # entity was decoded


def test_parse_iso_datetime():
    dt = parse_iso_datetime("2024-01-02T03:04:05Z")
    assert dt is not None
    assert dt.year == 2024


# ---------------------------------------------------------------------------
# Dedupe
# ---------------------------------------------------------------------------
def test_dedupe_exact_and_fuzzy():
    d = Deduplicator()
    assert d.mark("greenhouse", "123", "Engineer", "Stripe") is True
    # same source+id -> duplicate
    assert d.mark("greenhouse", "123", "Engineer", "Stripe") is False
    # different id but same title+company -> fuzzy duplicate
    assert d.mark("lever", "999", "Engineer", "Stripe") is False
    # different title -> not duplicate
    assert d.mark("lever", "888", "Designer", "Stripe") is True
    assert d.duplicates == 2


# ---------------------------------------------------------------------------
# Source parsing (mocked responses)
# ---------------------------------------------------------------------------
def _resp(obj) -> FetchResponse:
    return FetchResponse(url="http://x", status_code=200, text="", ok=True, _json=obj)


def test_greenhouse_parse():
    src = CloudflareSource()
    payload = {
        "jobs": [
            {
                "id": 55,
                "title": "Senior Backend Engineer",
                "location": {"name": "Remote - US"},
                "absolute_url": "https://boards.greenhouse.io/x/55",
                "company": {"name": "Cloudflare"},
                "updated_at": "2024-03-01T10:00:00Z",
                "content": "We need 5+ years of Python experience. Salary $150k-$200k.",
            }
        ]
    }
    jobs = src.parse(_resp(payload), None, None, None, "cloudflare")
    assert len(jobs) == 1
    j = jobs[0]
    assert j.source == "cloudflare"
    assert j.source_id == "55"
    assert j.title == "Senior Backend Engineer"
    assert j.company == "Cloudflare"
    assert j.location == "Remote (US)"
    assert j.salary_min == 150000
    assert j.salary_max == 200000
    assert "Python" in j.skills
    assert j.experience == "5+ years"


def test_lever_parse():
    src = LeverSource()
    src.companies = ["acme"]
    payload = [
        {
            "id": "abc123",
            "text": "Frontend Engineer",
            "hostedUrl": "https://jobs.lever.co/acme/abc123",
            "categories": {"location": "Berlin, Germany"},
            "descriptionPlain": "3 years React required",
            "createdAt": 1700000000000,
        }
    ]
    jobs = src.parse(_resp(payload), None, None, None, "acme")
    assert len(jobs) == 1
    j = jobs[0]
    assert j.source == "lever"
    assert j.title == "Frontend Engineer"
    assert j.location == "Berlin, Germany"
    assert j.posted_at is not None


def test_ashby_parse():
    src = AshbyBaseSource()
    src.orgs = ["acme"]
    payload = {
        "jobs": [
            {
                "id": "job-1",
                "title": "Data Scientist",
                "locationName": "Remote",
                "applyUrl": "https://jobs.ashbyhq.com/acme/job-1",
                "description": "Python and SQL required",
                "updatedAt": "2024-02-01T00:00:00Z",
            }
        ]
    }
    jobs = src.parse(_resp(payload), None, None, None, "acme")
    assert len(jobs) == 1
    assert jobs[0].company == "Acme"
    assert "Python" in jobs[0].skills


def test_amazon_parse():
    src = AmazonCareersSource()
    payload = {
        "jobs": [
            {
                "id": "R-100",
                "title": "SDE II",
                "locations": "Seattle, WA",
                "url": "/jobs/R-100",
                "updated_time": "2024-01-15T00:00:00Z",
            }
        ],
        "meta": {"total": 1},
    }
    jobs = src.parse(_resp(payload), None, None, None)
    assert len(jobs) == 1
    assert jobs[0].url == "https://www.amazon.jobs/jobs/R-100"
    assert jobs[0].company == "Amazon"


def test_apple_parse():
    src = AppleCareersSource()
    payload = {
        "total": 1,
        "searchResults": [
            {
                "id": "200", "name": "ML Engineer",
                "locations": ["Cupertino, CA"],
                "postDate": "2024-05-01T00:00:00Z",
            }
        ],
    }
    jobs = src.parse(_resp(payload), None, None, None)
    assert len(jobs) == 1
    assert jobs[0].url == "https://jobs.apple.com/en-us/details/200"
    assert jobs[0].company == "Apple"


def test_nvidia_parse():
    src = NVIDIACareersSource()
    payload = {
        "total": 1,
        "jobPostings": [
            {
                "jobPostingId": "nv-9",
                "postingTitle": "GPU Architect",
                "locations": [{"name": "Santa Clara, CA"}],
                "externalPath": "/NVIDIAExternalCareerSite/job/nv-9",
                "postedOn": "2024-06-01T00:00:00Z",
            }
        ],
    }
    jobs = src.parse(_resp(payload), None, None, None)
    assert len(jobs) == 1
    assert jobs[0].source_id == "nv-9"
    assert jobs[0].location == "Santa Clara, CA"
    assert "nvidia.wd5.myworkdayjobs.com" in jobs[0].url


def test_google_parse():
    src = GoogleCareersSource()
    payload = {
        "jobs": [
            {
                "id": "g-1", "title": "Software Engineer",
                "locations": ["Mountain View, CA"],
                "link": "https://careers.google.com/jobs/g-1",
                "content": "Go and Python experience preferred.",
                "updated": "2024-04-04T00:00:00Z",
            }
        ]
    }
    jobs = src.parse(_resp(payload), None, None, None)
    assert len(jobs) == 1
    assert jobs[0].company == "Google"
    assert "Go" in jobs[0].skills


# ---------------------------------------------------------------------------
# Fake source for end-to-end storage + dedup tests
# ---------------------------------------------------------------------------
class FakeSource(BaseSource):
    name = "fake"
    friendly_name = "Fake"

    def __init__(self, jobs):
        self._jobs = jobs

    def enabled_for(self, ctx):
        return True

    def build_request(self, *a, **k):
        return None

    def parse(self, *a, **k):
        return []

    async def search(self, fetcher, ctx):
        for j in self._jobs:
            if ctx.should_stop():
                return
            yield j


def _nj(source_id, title, company, **kw):
    return NormalizedJob(
        source="fake", source_id=str(source_id), title=title, company=company, **kw
    )


@pytest.fixture
async def mem_db():
    url = "sqlite+aiosqlite:///./test_search_agent.db"
    engine = create_async_engine(url, connect_args={"check_same_thread": False} if "sqlite" in url else {})
    sm = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # Point the agent's session factory at our test DB.
    original = SessionLocal
    import app.search.agent as agent_mod
    agent_mod.SessionLocal = sm
    yield sm
    agent_mod.SessionLocal = original
    await engine.dispose()
    try:
        os.remove("./test_search_agent.db")
    except OSError:
        pass


@pytest.mark.asyncio
async def test_agent_stores_and_dedupes(mem_db):
    store = SearchStore()
    agent = SearchAgent(store)
    jobs = [
        _nj(1, "Backend Engineer", "Stripe"),
        _nj(1, "Backend Engineer", "Stripe"),  # exact dup
        _nj(2, "Backend Engineer", "Stripe"),  # fuzzy dup (same title+company)
        _nj(3, "Frontend Engineer", "Stripe"),
    ]
    src = FakeSource(jobs)
    stop = asyncio.Event()
    run_id = "run-mem-1"
    store.create_run(run_id, None, None, None, ["fake"])

    await agent.run(run_id, None, None, None, [src], stop, max_pages=1, max_jobs_per_source=100)

    status = store.get_status(run_id)
    assert status.status == "completed"
    assert status.jobs_stored == 2  # only the two unique titles
    assert status.jobs_duplicates == 2

    async with mem_db() as db:
        res = await db.execute(__import__("sqlalchemy").select(Job))
        rows = res.scalars().all()
        assert len(rows) == 2
        # Company should have been created.
        cres = await db.execute(__import__("sqlalchemy").select(Company))
        assert len(cres.scalars().all()) == 1


@pytest.mark.asyncio
async def test_agent_respects_stop(mem_db):
    store = SearchStore()
    agent = SearchAgent(store)
    jobs = [_nj(i, f"Role {i}", "Acme") for i in range(20)]
    src = FakeSource(jobs)
    stop = asyncio.Event()
    stop.set()  # stop immediately
    run_id = "run-mem-2"
    store.create_run(run_id, None, None, None, ["fake"])

    await agent.run(run_id, None, None, None, [src], stop, max_pages=1, max_jobs_per_source=100)
    status = store.get_status(run_id)
    assert status.status == "stopped"
