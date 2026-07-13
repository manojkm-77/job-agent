"""Base class and shared context for Search Agent sources.

A *source* knows how to talk to one job board / careers site, paginate
through results, and turn the raw payloads into NormalizedJob objects.

The agent drives each source via :meth:`BaseSource.search`, which is an
async generator. Common single-endpoint pagination is implemented in
:meth:`BaseSource._paginated`; sources with multiple boards/endpoints
override :meth:`BaseSource.search`.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import AsyncIterator, Awaitable, Callable, List, Optional

from ..fetcher import FetchRequest, FetchResponse, Fetcher, RetryExhausted
from ..models import NormalizedJob
from ..normalize import (
    clean_description,
    extract_skills,
    normalize_company,
    normalize_location,
    parse_experience,
    parse_iso_datetime,
    parse_salary,
)


@dataclass
class SearchContext:
    query: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    max_pages: int = 5
    max_jobs: int = 200
    should_stop: Callable[[], bool] = lambda: False
    log: Callable[[str, str], Awaitable[None]] = lambda level, msg: asyncio.sleep(0)
    report_page: Callable[[str, int], Awaitable[None]] = lambda src, page: asyncio.sleep(0)


class BaseSource:
    name: str = "base"
    friendly_name: str = "Base Source"
    # Whether this source can operate for the given filters.
    requires_company: bool = False

    # ----- interface to override -----
    def enabled_for(self, ctx: SearchContext) -> bool:
        if self.requires_company and not ctx.company:
            return False
        return True

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        raise NotImplementedError

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        raise NotImplementedError

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        return None

    # ----- helpers -----
    def make_job(self, source_id: str, title: str, company: str, **kwargs) -> NormalizedJob:
        text_blob = " ".join(
            str(kwargs.get(k) or "")
            for k in ("description", "experience", "skills_text", "raw_blob")
        )
        skills = kwargs.get("skills")
        if not skills:
            skills = extract_skills(text_blob)
        return NormalizedJob(
            source=self.name,
            source_id=str(source_id),
            title=(title or "").strip(),
            company=normalize_company(company) or company,
            company_raw=company,
            location=normalize_location(kwargs.get("location")),
            url=kwargs.get("url"),
            description=clean_description(kwargs.get("description")),
            salary_min=kwargs.get("salary_min"),
            salary_max=kwargs.get("salary_max"),
            salary_currency=kwargs.get("salary_currency", "USD"),
            experience=kwargs.get("experience") or parse_experience(text_blob),
            skills=skills or [],
            posted_at=parse_iso_datetime(kwargs.get("posted_at")),
            raw=kwargs.get("raw") or {},
        )

    def _matches(self, job: NormalizedJob, ctx: SearchContext) -> bool:
        if ctx.query:
            q = ctx.query.lower()
            hay = f"{job.title} {job.description or ''} {job.company}".lower()
            if q not in hay:
                return False
        if ctx.company:
            if ctx.company.lower() not in (job.company or "").lower():
                return False
        if ctx.location:
            loc = (job.location or "").lower()
            if ctx.location.lower() not in loc:
                return False
        return True

    # ----- driver -----
    async def search(self, fetcher: Fetcher, ctx: SearchContext) -> AsyncIterator[NormalizedJob]:
        if not self.enabled_for(ctx):
            return
        async for job in self._paginated(fetcher, ctx, None):
            yield job

    async def _paginated(
        self, fetcher: Fetcher, ctx: SearchContext, board: Optional[str]
    ) -> AsyncIterator[NormalizedJob]:
        page = 1
        stored_in_page = 0
        while page <= ctx.max_pages:
            if ctx.should_stop():
                return
            req = self.build_request(ctx.query, ctx.company, ctx.location, page, board)
            if req is None:
                return
            try:
                resp = await fetcher.fetch(req)
            except RetryExhausted as exc:
                await ctx.log("warning", f"{self.friendly_name}: request failed: {exc}")
                return
            except Exception as exc:  # noqa: BLE001
                await ctx.log("error", f"{self.friendly_name}: unexpected error: {exc}")
                return

            if not resp.ok:
                await ctx.log(
                    "warning",
                    f"{self.friendly_name}: got HTTP {resp.status_code} for {req.url}",
                )
                return

            await ctx.report_page(self.name, page)
            try:
                jobs = self.parse(resp, ctx.query, ctx.company, ctx.location, board) or []
            except Exception as exc:  # noqa: BLE001
                await ctx.log("error", f"{self.friendly_name}: parse error: {exc}")
                return

            emitted = 0
            for job in jobs:
                if not self._matches(job, ctx):
                    continue
                yield job
                emitted += 1
                stored_in_page += 1
                if ctx.max_jobs and stored_in_page >= ctx.max_jobs:
                    return

            nxt = self.next_page(resp, page)
            if nxt is None:
                return
            page = nxt
