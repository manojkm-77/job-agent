"""NVIDIA Careers source (Workday).

NVIDIA exposes its openings through the Workday CXS search API:
    GET https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs?limit=20&offset=N

Results are returned under ``jobPostings`` with a top-level ``total``.
"""
from __future__ import annotations

from typing import List, Optional

from ..fetcher import FetchRequest, FetchResponse
from ..models import NormalizedJob
from ..normalize import parse_salary
from .base import BaseSource

NVIDIA_SEARCH = (
    "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs"
)
NVIDIA_DETAIL_HOST = "https://nvidia.wd5.myworkdayjobs.com"


class NVIDIACareersSource(BaseSource):
    name = "nvidia"
    friendly_name = "NVIDIA Careers"
    page_size: int = 20

    def build_request(self, query, company, location, page, board=None) -> Optional[FetchRequest]:
        offset = (page - 1) * self.page_size
        params = {"limit": self.page_size, "offset": offset}
        if query:
            params["keyword"] = query
        if location:
            params["location"] = location
        return FetchRequest(url=NVIDIA_SEARCH, params=params)

    @staticmethod
    def _loc_name(loc) -> str:
        if isinstance(loc, dict):
            return loc.get("name") or loc.get("city") or ""
        if isinstance(loc, list):
            return ", ".join([NVIDIACareersSource._loc_name(x) for x in loc if x])
        return str(loc or "")

    def parse(self, response: FetchResponse, query, company, location, board=None) -> List[NormalizedJob]:
        data = response.json({})
        postings = data.get("jobPostings") if isinstance(data, dict) else None
        if not isinstance(postings, list):
            return []
        out: List[NormalizedJob] = []
        for j in postings:
            try:
                jid = j.get("jobPostingId") or j.get("id")
                title = j.get("postingTitle") or j.get("title") or "Untitled"
                loc = self._loc_name(j.get("locations"))
                desc = j.get("jobDescription") or j.get("description") or ""
                sal_min, sal_max, sal_cur = parse_salary(f"{title} {desc}")
                path = j.get("externalPath") or j.get("externalUrl") or ""
                url = path if str(path).startswith("http") else f"{NVIDIA_DETAIL_HOST}{path}"
                out.append(self.make_job(
                    source_id=jid,
                    title=title,
                    company="NVIDIA",
                    location=loc,
                    url=url,
                    description=desc,
                    salary_min=sal_min,
                    salary_max=sal_max,
                    salary_currency=sal_cur,
                    posted_at=j.get("postedOn") or j.get("posted"),
                    raw=j,
                ))
            except Exception:  # noqa: BLE001
                continue
        return out

    def next_page(self, response: FetchResponse, page: int) -> Optional[int]:
        data = response.json({})
        if not isinstance(data, dict):
            return None
        total = data.get("total")
        postings = data.get("jobPostings")
        fetched = page * self.page_size
        if total is not None and fetched < int(total):
            return page + 1
        if isinstance(postings, list) and len(postings) >= self.page_size and total is None:
            return page + 1
        return None
