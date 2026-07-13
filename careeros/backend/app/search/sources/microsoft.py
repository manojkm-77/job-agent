"""Microsoft Careers source.

Microsoft serves openings through a JSON search service behind the
careers site. The exact contract is not formally published; this source
issues a best-effort keyword search and parses defensively so that
schema or network changes degrade to zero results instead of errors.
"""
from __future__ import annotations

from typing import List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource

MICROSOFT_API = "https://gcsservices.microsoft.com/JobPostingService/RetrieveJobPostings"


class MicrosoftCareersSource(BaseSource):
    name = "microsoft"
    friendly_name = "Microsoft Careers"

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        body = {
            "operationName": "RetrieveJobPostings",
            "variables": {
                "keywords": query or "",
                "location": location or "",
                "page": page,
                "pageSize": 25,
            },
        }
        return FetchRequest(
            url=MICROSOFT_API,
            method="POST",
            json_body=body,
            headers={"Content-Type": "application/json"},
        )

    @staticmethod
    def _extract(data) -> List[dict]:
        if not isinstance(data, dict):
            return []
        # Common shapes observed across Microsoft's JSON services.
        for key in ("operationResult", "result", "data", "value"):
            node = data.get(key)
            if isinstance(node, dict):
                for rk in ("result", "results", "jobPostings", "jobs"):
                    val = node.get(rk)
                    if isinstance(val, list):
                        return val
            if isinstance(node, list):
                return node
        return []

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json({})
        results = self._extract(data)
        out: List[NormalizedJob] = []
        for j in results:
            if not isinstance(j, dict):
                continue
            try:
                title = j.get("JobTitle") or j.get("title") or "Untitled"
                jid = j.get("JobId") or j.get("id") or j.get("reqId")
                loc = j.get("Location") or j.get("location") or ""
                if isinstance(loc, list):
                    loc = ", ".join([str(x) for x in loc if x])
                desc = j.get("JobDescription") or j.get("description") or ""
                sal_min, sal_max, sal_cur = parse_salary(f"{title} {desc}")
                url = j.get("URL") or j.get("url") or j.get("applyUrl")
                out.append(self.make_job(
                    source_id=jid,
                    title=title,
                    company="Microsoft",
                    location=loc,
                    url=url,
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=j.get("PostedDate") or j.get("postedAt"),
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        data = response.json({})
        results = self._extract(data)
        if isinstance(results, list) and len(results) >= 25:
            return page + 1
        return None
