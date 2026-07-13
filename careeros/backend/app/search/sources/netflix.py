"""Netflix Careers source.

Netflix exposes a careers search API behind ``explore.jobs.netflix.net``.
The exact query contract is not formally documented, so this source
issues a best-effort search and parses defensively.
"""
from __future__ import annotations

from typing import List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource

NETFLIX_API = "https://explore.jobs.netflix.net/careers/api/jobs"


class NetflixCareersSource(BaseSource):
    name = "netflix"
    friendly_name = "Netflix Careers"

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        params = {"page": page}
        if query:
            params["query"] = query
        if location:
            params["location"] = location
        return FetchRequest(url=NETFLIX_API, params=params)

    @staticmethod
    def _extract(data) -> List[dict]:
        if not isinstance(data, dict):
            return []
        for key in ("results", "jobs", "data", "items"):
            val = data.get(key)
            if isinstance(val, list):
                return val
        return []

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json({})
        results = self._extract(data)
        out: List[NormalizedJob] = []
        for j in results:
            if not isinstance(j, dict):
                continue
            try:
                title = j.get("title") or j.get("name") or "Untitled"
                jid = j.get("id") or j.get("url")
                locs = j.get("location") or j.get("locations")
                if isinstance(locs, list):
                    loc = ", ".join([str(x) for x in locs if x])
                else:
                    loc = str(locs or "")
                desc = j.get("description") or j.get("summary") or ""
                sal_min, sal_max, sal_cur = parse_salary(f"{title} {desc}")
                url = j.get("url") or j.get("applyUrl")
                out.append(self.make_job(
                    source_id=jid,
                    title=title,
                    company="Netflix",
                    location=loc,
                    url=url,
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=j.get("postedDate") or j.get("createdAt"),
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        data = response.json({})
        results = self._extract(data)
        total = data.get("total") if isinstance(data, dict) else None
        if isinstance(results, list):
            if total is not None and page * 20 < int(total):
                return page + 1
            if total is None and len(results) >= 20:
                return page + 1
        return None
