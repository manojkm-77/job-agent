"""Search Agent orchestrator.

Coordinates the configured sources: drives each one concurrently,
normalizes + de-duplicates results, stores them in the database, and
reports live progress through the :class:`SearchStore`.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..core.config import settings
from ..db.models import Company, Job
from ..db.session import SessionLocal
from .dedupe import Deduplicator
from .fetcher import Fetcher, RateLimiter
from .models import NormalizedJob, SearchEvent
from .sources.base import BaseSource, SearchContext
from .store import SearchStore


@dataclass
class _RunCache:
    existing: Set[tuple] = field(default_factory=set)
    company_cache: Dict[str, int] = field(default_factory=dict)


class JobStorer:
    """Persists NormalizedJob rows, de-duplicating against the DB."""

    def __init__(self, cache: _RunCache) -> None:
        self.cache = cache
        self.duplicates: int = 0

    async def _get_or_create_company(self, db, name: str) -> int:
        if not name:
            name = "Unknown"
        cached = self.cache.company_cache.get(name)
        if cached:
            return cached
        result = await db.execute(select(Company).filter(Company.name == name))
        comp = result.scalars().first()
        if comp is not None:
            self.cache.company_cache[name] = comp.id
            return comp.id
        comp = Company(name=name)
        db.add(comp)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            result = await db.execute(select(Company).filter(Company.name == name))
            comp = result.scalars().first()
            cid = comp.id if comp else None
            if cid is None:
                return cid
            self.cache.company_cache[name] = cid
            return cid
        await db.commit()
        self.cache.company_cache[name] = comp.id
        return comp.id

    async def store(self, db, job: NormalizedJob) -> bool:
        key = (job.source, job.source_id)
        if job.source_id and (key in self.cache.existing):
            self.duplicates += 1
            return False
        if job.source_id:
            self.cache.existing.add(key)

        company_id = await self._get_or_create_company(db, job.company)
        db_job = Job(
            title=job.title,
            company_id=company_id,
            location=job.location,
            description=job.description,
            url=job.url,
            status="discovered",
            source=job.source,
            source_id=job.source_id,
            salary_min=job.salary_min,
            salary_max=job.salary_max,
            salary_currency=job.salary_currency,
            experience=job.experience,
            skills=job.skills or None,
            posted_at=job.posted_at,
            raw_data=job.raw,
        )
        db.add(db_job)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            self.duplicates += 1
            return False
        await db.commit()
        return True


class SearchAgent:
    def __init__(self, store: SearchStore) -> None:
        self.store = store

    async def _load_cache(self, source_names: List[str]) -> _RunCache:
        cache = _RunCache()
        async with SessionLocal() as db:
            if source_names:
                try:
                    result = await db.execute(
                        select(Job.source, Job.source_id).filter(Job.source.in_(source_names))
                    )
                    for src, sid in result.all():
                        if sid:
                            cache.existing.add((src, sid))
                except Exception:  # noqa: BLE001
                    pass
            result = await db.execute(select(Company.id, Company.name))
            for cid, name in result.all():
                cache.company_cache[name] = cid
        return cache

    async def run(
        self,
        run_id: str,
        query: Optional[str],
        company: Optional[str],
        location: Optional[str],
        sources: List[BaseSource],
        stop_event: asyncio.Event,
        max_pages: int = 5,
        max_jobs_per_source: int = 200,
    ) -> None:
        source_names = [s.name for s in sources]
        cache = await self._load_cache(source_names)
        rate_limiter = RateLimiter(min_interval=settings.search_rate_limit_per_host)
        fetcher = Fetcher(
            rate_limiter=rate_limiter,
            timeout=settings.search_request_timeout,
            max_retries=settings.search_max_retries,
        )
        dedupe = Deduplicator()

        async def _log(level: str, msg: str) -> None:
            await self.store.publish(run_id, SearchEvent(type="log", data={"level": level, "message": msg}))

        ctx = SearchContext(
            query=query,
            company=company,
            location=location,
            max_pages=max_pages,
            max_jobs=max_jobs_per_source,
            should_stop=lambda: stop_event.is_set(),
            log=_log,
            report_page=lambda src, page: self._on_page(run_id, src, page),
        )

        tasks = [
            asyncio.create_task(
                self._run_source(run_id, src, fetcher, ctx, cache, dedupe, stop_event)
            )
            for src in sources
        ]
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for src, res in zip(sources, results):
                if isinstance(res, Exception):
                    await _log("error", f"{src.friendly_name} failed: {res}")
        finally:
            await fetcher.close()
            await self._finalize(run_id, dedupe, stop_event)

    async def _on_page(self, run_id: str, source: str, page: int) -> None:
        await self.store.increment(run_id, pages_fetched=1)

    async def _run_source(
        self,
        run_id: str,
        src: BaseSource,
        fetcher: Fetcher,
        ctx: SearchContext,
        cache: _RunCache,
        dedupe: Deduplicator,
        stop_event: asyncio.Event,
    ) -> None:
        await self.store.publish(
            run_id,
            SearchEvent(type="source", source=src.name, data={"status": "running", "friendly_name": src.friendly_name}),
        )
        found = stored = 0
        try:
            async with SessionLocal() as db:
                storer = JobStorer(cache)
                async for job in src.search(fetcher, ctx):
                    if stop_event.is_set():
                        break
                    found += 1
                    await self.store.increment(run_id, jobs_found=1)
                    if not dedupe.mark(job.source, job.source_id, job.title, job.company):
                        await self.store.increment(run_id, jobs_duplicates=1)
                        continue
                    is_new_db = await storer.store(db, job)
                    if is_new_db:
                        stored += 1
                        await self.store.increment(run_id, jobs_stored=1)
                        await self.store.publish(
                            run_id,
                            SearchEvent(
                                type="job",
                                source=job.source,
                                data={
                                    "title": job.title,
                                    "company": job.company,
                                    "location": job.location,
                                    "url": job.url,
                                    "salary_min": job.salary_min,
                                    "salary_max": job.salary_max,
                                    "experience": job.experience,
                                    "skills": job.skills,
                                },
                            ),
                        )
                    else:
                        await self.store.increment(run_id, jobs_duplicates=1)
        except Exception as exc:  # noqa: BLE001
            await self.store.publish(
                run_id,
                SearchEvent(type="error", source=src.name, data={"message": str(exc)}),
            )
        finally:
            await self.store.increment(run_id, sources_done=1)
            await self.store.publish(
                run_id,
                SearchEvent(
                    type="source",
                    source=src.name,
                    data={"status": "done", "found": found, "stored": stored},
                ),
            )

    async def _finalize(self, run_id: str, dedupe: Deduplicator, stop_event: asyncio.Event) -> None:
        status = "stopped" if stop_event.is_set() else "completed"
        await self.store.update_status(
            run_id,
            status=status,
            finished_at=_now_iso(),
            message="Search stopped." if stop_event.is_set() else "Search complete.",
        )
        await self.store.publish(run_id, SearchEvent(type="done", data={"status": status}))


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
