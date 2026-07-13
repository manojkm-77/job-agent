"""Google Careers source.

Google publishes job feeds in JSON form:
    GET https://careers.google.com/jobs/feeds/?q=...&location=...&result_format=json&start=N

The feed returns a ``jobs`` array; each entry carries title, a list of
locations, a detail ``link`` and an HTML ``content`` blob.
"""
from __future__ import annotations

from typing import List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource


class GoogleCareersSource(BaseSource):
    name = "google"
    friendly_name = "Google Careers"

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        start = (page - 1) * 20
        params = {
            "result_format": "json",
            "start": start,
        }
        if query:
            params["q"] = query
        if location:
            params["location"] = location
        return FetchRequest(
            url="https://careers.google.com/jobs/feeds/",
            params=params,
        )

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json({})
        jobs = data.get("jobs") if isinstance(data, dict) else None
        if not isinstance(jobs, list):
            return []
        out: List[NormalizedJob] = []
        for j in jobs:
            try:
                title = j.get("title") or "Untitled"
                locs = j.get("locations") or []
                loc = ", ".join([str(x) for x in locs if x]) if isinstance(locs, list) else str(locs)
                desc = j.get("content") or j.get("summary") or ""
                sal_min, sal_max, sal_cur = parse_salary(f"{title} {desc}")
                posted = j.get("updated") or j.get("published")
                out.append(self.make_job(
                    source_id=j.get("id") or j.get("link"),
                    title=title,
                    company="Google",
                    location=loc,
                    url=j.get("link"),
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=posted,
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        data = response.json({})
        jobs = data.get("jobs") if isinstance(data, dict) else None
        if isinstance(jobs, list) and len(jobs) >= 20:
            return page + 1
        return None
