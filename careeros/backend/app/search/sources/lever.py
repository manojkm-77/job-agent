"""Lever job board source.

Lever exposes public postings per company:
    GET https://api.lever.co/v0/postings/{company}?mode=json&limit=100&offset=N

Results are offset-paginated and returned as a flat JSON array.
"""
from __future__ import annotations

from typing import AsyncIterator, List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_iso_datetime, parse_salary
from .base import BaseSource, SearchContext
from datetime import datetime, timezone

LEVER_API = "https://api.lever.co/v0/postings"


class LeverBaseSource(BaseSource):
    companies: List[str] = []
    page_size: int = 100

    async def search(self, fetcher, ctx: SearchContext) -> AsyncIterator[NormalizedJob]:
        if not self.enabled_for(ctx):
            return
        companies = self.companies or []
        if not companies and ctx.company:
            companies = [ctx.company.lower().replace(" ", "").replace("-", "")]
        for comp in companies:
            if ctx.should_stop():
                return
            async for job in self._paginated(fetcher, ctx, comp):
                yield job

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        if not board:
            return None
        offset = (page - 1) * self.page_size
        return FetchRequest(
            url=f"{LEVER_API}/{board}",
            params={
                "mode": "json",
                "limit": self.page_size,
                "offset": offset,
                "commitment": None,
            },
        )

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json([])
        if not isinstance(data, list):
            return []
        out: List[NormalizedJob] = []
        for j in data:
            try:
                cats = j.get("categories") or {}
                loc = cats.get("location") or ""
                desc = j.get("descriptionPlain") or j.get("description") or ""
                sal_min, sal_max, sal_cur = parse_salary(
                    f"{j.get('text', '')} {desc}"
                )
                posted = None
                created = j.get("createdAt")
                if created:
                    try:
                        posted = datetime.fromtimestamp(created / 1000, tz=timezone.utc)
                    except Exception:
                        posted = None
                out.append(self.make_job(
                    source_id=j.get("id") or j.get("hostedUrl"),
                    title=j.get("text", "Untitled"),
                    company=board.replace("-", " ").title() if board else "",
                    location=loc,
                    url=j.get("hostedUrl") or j.get("applyUrl"),
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    experience=None,
                    posted_at=posted,
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        data = response.json([])
        if isinstance(data, list) and len(data) >= self.page_size:
            return page + 1
        return None


class LeverSource(LeverBaseSource):
    name = "lever"
    friendly_name = "Lever"
    companies = []

    def __init__(self, companies: Optional[List[str]] = None) -> None:
        from ...core.config import settings
        self.companies = companies or list(settings.lever_companies)
