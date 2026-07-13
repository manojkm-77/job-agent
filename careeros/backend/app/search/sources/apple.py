"""Apple Careers source.

Apple publishes a JSON search endpoint:
    GET https://jobs.apple.com/api/role/search?query=...&page=N

Results live under ``searchResults``; each carries an ``id`` used to
build the public detail URL.
"""
from __future__ import annotations

from typing import List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource

APPLE_SEARCH = "https://jobs.apple.com/api/role/search"
APPLE_DETAIL = "https://jobs.apple.com/en-us/details/"


class AppleCareersSource(BaseSource):
    name = "apple"
    friendly_name = "Apple Careers"

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        params = {"page": page}
        if query:
            params["query"] = query
        if location:
            params["location"] = location
        return FetchRequest(url=APPLE_SEARCH, params=params)

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json({})
        results = None
        if isinstance(data, dict):
            results = data.get("searchResults") or data.get("results") or data.get("jobs")
        if not isinstance(results, list):
            return []
        out: List[NormalizedJob] = []
        for j in results:
            try:
                jid = j.get("id")
                title = j.get("name") or j.get("title") or "Untitled"
                locs = j.get("locations") or []
                loc = ", ".join([str(x) for x in locs if x]) if isinstance(locs, list) else str(locs)
                desc = j.get("description") or j.get("summary") or ""
                sal_min, sal_max, sal_cur = parse_salary(f"{title} {desc}")
                out.append(self.make_job(
                    source_id=jid,
                    title=title,
                    company="Apple",
                    location=loc,
                    url=f"{APPLE_DETAIL}{jid}",
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=j.get("postDate") or j.get("updatedAt"),
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        data = response.json({})
        total = data.get("total") if isinstance(data, dict) else None
        results = data.get("searchResults") if isinstance(data, dict) else None
        page_size = 20
        if isinstance(results, list) and len(results) >= page_size:
            if total is not None and page * page_size < int(total):
                return page + 1
            if total is None:
                return page + 1
        return None
