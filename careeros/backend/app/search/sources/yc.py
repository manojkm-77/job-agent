"""Y Combinator jobs source (Work at a Startup).

YC exposes a GraphQL endpoint behind the Work at a Startup site. The
exact query shape has changed over time, so this source issues a
reasonable ``jobSearch`` query and parses defensively, tolerating
schema drift. Pagination is by ``page`` number.
"""
from __future__ import annotations

from typing import AsyncIterator, List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource, SearchContext

YC_GRAPHQL = "https://www.workatastartup.com/companies/api/graphql"

_YC_QUERY = """
query JobSearch($query: String, $page: Int, $location: String) {
  jobSearch(query: $query, page: $page, location: $location) {
    total
    results {
      id
      title
      companyName
      location
      remote
      url
      applicationUrl
      createdAt
      description
    }
  }
}
"""


class YCJobsSource(BaseSource):
    name = "yc"
    friendly_name = "YC Jobs (Work at a Startup)"

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        return FetchRequest(
            url=YC_GRAPHQL,
            method="POST",
            json_body={
                "query": _YC_QUERY,
                "variables": {
                    "query": query or "",
                    "page": page,
                    "location": location or "",
                },
            },
            headers={"Content-Type": "application/json"},
        )

    @staticmethod
    def _extract_results(data) -> List[dict]:
        if not isinstance(data, dict):
            return []
        # Walk a few known shapes defensively.
        for key in ("jobSearch", "jobs", "roles", "search"):
            node = data.get(key)
            if isinstance(node, dict):
                for res_key in ("results", "jobs", "roles"):
                    val = node.get(res_key)
                    if isinstance(val, list):
                        return val
            if isinstance(node, list):
                return node
        if isinstance(data.get("results"), list):
            return data["results"]
        return []

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        payload = response.json({})
        data = payload.get("data") if isinstance(payload, dict) else None
        results = self._extract_results(data or {})
        out: List[NormalizedJob] = []
        for j in results:
            if not isinstance(j, dict):
                continue
            try:
                title = j.get("title") or j.get("role") or "Untitled"
                company_name = j.get("companyName") or j.get("company") or ""
                loc = j.get("location") or ("Remote" if j.get("remote") else "")
                desc = j.get("description") or j.get("summary") or ""
                sal_min, sal_max, sal_cur = parse_salary(f"{title} {desc}")
                out.append(self.make_job(
                    source_id=j.get("id") or j.get("url"),
                    title=title,
                    company=company_name,
                    location=loc,
                    url=j.get("applicationUrl") or j.get("url"),
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=j.get("createdAt"),
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        payload = response.json({})
        data = payload.get("data") if isinstance(payload, dict) else None
        node = None
        if isinstance(data, dict):
            node = data.get("jobSearch") or data.get("jobs")
        total = node.get("total") if isinstance(node, dict) else None
        results = self._extract_results(data or {})
        page_size = 30
        if total is not None and isinstance(results, list):
            fetched = page * page_size
            if fetched < int(total):
                return page + 1
        if isinstance(results, list) and len(results) >= page_size:
            return page + 1
        return None
