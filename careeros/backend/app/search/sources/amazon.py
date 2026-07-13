"""Amazon Careers source.

Amazon exposes a public search JSON API:
    GET https://www.amazon.jobs/api/s?query=...&location=...&page=N&size=20&locales=en-US

Responses include a ``jobs`` array and a ``meta`` block with ``total``.
"""
from __future__ import annotations

from typing import List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource

AMAZON_BASE = "https://www.amazon.jobs/api/s"
AMAZON_HOST = "https://www.amazon.jobs"


class AmazonCareersSource(BaseSource):
    name = "amazon"
    friendly_name = "Amazon Careers"
    page_size: int = 20

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        params = {
            "locales": "en-US",
            "page": page,
            "size": self.page_size,
            "sort": "recent",
        }
        if query:
            params["query"] = query
        if location:
            params["location"] = location
        return FetchRequest(url=AMAZON_BASE, params=params)

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json({})
        jobs = data.get("jobs") if isinstance(data, dict) else None
        if not isinstance(jobs, list):
            return []
        out: List[NormalizedJob] = []
        for j in jobs:
            try:
                title = j.get("title") or "Untitled"
                loc = j.get("locations") or j.get("location") or ""
                if isinstance(loc, list):
                    loc = ", ".join([str(x) for x in loc if x])
                desc = j.get("description") or ""
                sal_min, sal_max, sal_cur = parse_salary(f"{title} {desc}")
                raw_url = j.get("url") or j.get("id")
                url = raw_url
                if raw_url and str(raw_url).startswith("/"):
                    url = AMAZON_HOST + str(raw_url)
                out.append(self.make_job(
                    source_id=j.get("id"),
                    title=title,
                    company="Amazon",
                    location=loc,
                    url=url,
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=j.get("updated_time") or j.get("posted_date"),
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        data = response.json({})
        meta = data.get("meta") if isinstance(data, dict) else None
        if isinstance(meta, dict):
            total = meta.get("total")
            if total is not None:
                fetched = page * self.page_size
                if fetched < int(total):
                    return page + 1
        jobs = data.get("jobs") if isinstance(data, dict) else None
        if isinstance(jobs, list) and len(jobs) >= self.page_size:
            return page + 1
        return None
