"""Wellfound (AngelList Talent) jobs source.

Wellfound serves its job board through a GraphQL API. The query shape
is not formally documented, so this source issues a best-effort
``jobSearch`` query and parses defensively. Network or schema failures
simply yield no results rather than raising.
"""
from __future__ import annotations

from typing import AsyncIterator, List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource, SearchContext

WELLFOUND_GRAPHQL = "https://wellfound.com/api/graphql"

_WF_QUERY = """
query JobSearch($query: String, $location: String, $page: Int) {
  jobSearch(query: $query, location: $location, page: $page) {
    total
    jobs {
      id
      title
      companyName
      location
      remote
      salaryRange
      url
      applyUrl
      createdAt
      description
    }
  }
}
"""


class WellfoundSource(BaseSource):
    name = "wellfound"
    friendly_name = "Wellfound"

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        return FetchRequest(
            url=WELLFOUND_GRAPHQL,
            method="POST",
            json_body={
                "query": _WF_QUERY,
                "variables": {
                    "query": query or "",
                    "location": location or "",
                    "page": page,
                },
            },
            headers={"Content-Type": "application/json"},
        )

    @staticmethod
    def _extract(data) -> List[dict]:
        if not isinstance(data, dict):
            return []
        node = data.get("jobSearch") or data.get("jobs")
        if isinstance(node, dict):
            for k in ("jobs", "results"):
                if isinstance(node.get(k), list):
                    return node[k]
        if isinstance(data.get("results"), list):
            return data["results"]
        return []

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        payload = response.json({})
        data = payload.get("data") if isinstance(payload, dict) else None
        results = self._extract(data or {})
        out: List[NormalizedJob] = []
        for j in results:
            if not isinstance(j, dict):
                continue
            try:
                title = j.get("title") or "Untitled"
                company_name = j.get("companyName") or j.get("company") or ""
                loc = j.get("location") or ("Remote" if j.get("remote") else "")
                desc = j.get("description") or ""
                sal_text = j.get("salaryRange") or f"{title} {desc}"
                sal_min, sal_max, sal_cur = parse_salary(sal_text)
                out.append(self.make_job(
                    source_id=j.get("id") or j.get("url"),
                    title=title,
                    company=company_name,
                    location=loc,
                    url=j.get("applyUrl") or j.get("url"),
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
        results = self._extract(data or {})
        node = None
        if isinstance(data, dict):
            node = data.get("jobSearch") or data.get("jobs")
        total = node.get("total") if isinstance(node, dict) else None
        page_size = 25
        if total is not None and isinstance(results, list):
            if page * page_size < int(total):
                return page + 1
        if isinstance(results, list) and len(results) >= page_size:
            return page + 1
        return None
