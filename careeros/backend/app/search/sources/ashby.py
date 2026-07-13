"""Ashby job board source.

Ashby publishes a read-only job board per organization:
    GET https://api.ashbyhq.com/posting-api/job-board/{organizationId}

All listed postings are returned in a single response.
"""
from __future__ import annotations

from typing import AsyncIterator, List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource, SearchContext

ASHBY_API = "https://api.ashbyhq.com/posting-api/job-board"


class AshbyBaseSource(BaseSource):
    orgs: List[str] = []

    async def search(self, fetcher, ctx: SearchContext) -> AsyncIterator[NormalizedJob]:
        if not self.enabled_for(ctx):
            return
        orgs = self.orgs or []
        if not orgs and ctx.company:
            orgs = [ctx.company.lower().replace(" ", "").replace("-", "")]
        for org in orgs:
            if ctx.should_stop():
                return
            async for job in self._paginated(fetcher, ctx, org):
                yield job

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        if not board:
            return None
        return FetchRequest(url=f"{ASHBY_API}/{board}")

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json({})
        jobs = None
        if isinstance(data, dict):
            jobs = data.get("jobs") or data.get("results") or data.get("postings")
        if not isinstance(jobs, list):
            return []
        out: List[NormalizedJob] = []
        for j in jobs:
            try:
                desc = j.get("description") or j.get("content") or ""
                sal_min, sal_max, sal_cur = parse_salary(
                    f"{j.get('title', '')} {desc}"
                )
                out.append(self.make_job(
                    source_id=j.get("id"),
                    title=j.get("title", "Untitled"),
                    company=board.replace("-", " ").title() if board else "",
                    location=j.get("locationName") or j.get("location"),
                    url=j.get("applyUrl") or j.get("jobUrl"),
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=j.get("updatedAt") or j.get("postedAt"),
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        return None


class AshbySource(AshbyBaseSource):
    name = "ashby"
    friendly_name = "Ashby"
    orgs = []

    def __init__(self, orgs: Optional[List[str]] = None) -> None:
        from ...core.config import settings
        self.orgs = orgs or list(settings.ashby_orgs)
