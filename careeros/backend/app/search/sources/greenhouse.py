"""Greenhouse job board source.

Greenhouse exposes a public read API per company "board":
    GET https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true

There is no global search; each board returns all of its openings in a
single (potentially large) response. The generic Greenhouse source scans
a configured list of boards, while the company-specific sources
(Cloudflare, Stripe, Databricks) pin a single board token.
"""
from __future__ import annotations

from typing import AsyncIterator, List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import clean_description, parse_salary
from .base import BaseSource, SearchContext

GREENHOUSE_API = "https://boards-api.greenhouse.io/v1/boards"


class GreenhouseBaseSource(BaseSource):
    # Subclasses set this to a single board or a list of boards.
    boards: List[str] = []

    async def search(self, fetcher, ctx: SearchContext) -> AsyncIterator[NormalizedJob]:
        if not self.enabled_for(ctx):
            return
        boards = self.boards or []
        if not boards and ctx.company:
            boards = [ctx.company.lower().replace(" ", "").replace("-", "")]
        for board in boards:
            if ctx.should_stop():
                return
            async for job in self._paginated(fetcher, ctx, board):
                yield job

    def _board_url(self, board: str, page: int) -> str:
        return f"{GREENHOUSE_API}/{board}/jobs?content=true"

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        if not board:
            return None
        return FetchRequest(url=self._board_url(board, page))

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json({})
        jobs = data.get("jobs") if isinstance(data, dict) else None
        if not jobs:
            return []
        out: List[NormalizedJob] = []
        for j in jobs:
            try:
                loc = j.get("location") or {}
                loc_name = loc.get("name") if isinstance(loc, dict) else str(loc)
                company_name = ""
                comp = j.get("company")
                if isinstance(comp, dict):
                    company_name = comp.get("name") or ""
                if not company_name and board:
                    company_name = board.replace("-", " ").title()
                content = j.get("content") or ""
                sal_min, sal_max, sal_cur = parse_salary(
                    f"{j.get('title', '')} {content}"
                )
                out.append(self.make_job(
                    source_id=j.get("id"),
                    title=j.get("title", "Untitled"),
                    company=company_name,
                    location=loc_name,
                    url=j.get("absolute_url"),
                    description=content,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=j.get("updated_at"),
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        # Greenhouse returns everything on the first request.
        return None


class GreenhouseSource(GreenhouseBaseSource):
    name = "greenhouse"
    friendly_name = "Greenhouse"
    boards = []

    def __init__(self, boards: Optional[List[str]] = None) -> None:
        from ...core.config import settings  # local import to avoid cycle
        self.boards = boards or list(settings.greenhouse_boards)


class CloudflareSource(GreenhouseBaseSource):
    name = "cloudflare"
    friendly_name = "Cloudflare"
    boards = ["cloudflare"]


class StripeSource(GreenhouseBaseSource):
    name = "stripe"
    friendly_name = "Stripe"
    boards = ["stripe"]


class DatabricksSource(GreenhouseBaseSource):
    name = "databricks"
    friendly_name = "Databricks"
    boards = ["databricks"]
