"""In-memory store for live Search Agent run state and event streaming.

Mirrors the pattern used by the automation store: each run keeps a
:class:`SearchStatus` snapshot and a set of subscriber queues that
receive :class:`SearchEvent` payloads (used for SSE progress).
"""
from __future__ import annotations

import asyncio
from typing import Dict, List, Optional

from .models import SearchEvent, SearchStatus


class SearchStore:
    def __init__(self) -> None:
        self.runs: Dict[str, SearchStatus] = {}
        self._subscribers: Dict[str, List[asyncio.Queue]] = {}
        self._lock = asyncio.Lock()

    def create_run(
        self, run_id: str, query, company, location, sources: List[str]
    ) -> SearchStatus:
        status = SearchStatus(
            run_id=run_id,
            status="running",
            query=query,
            company_filter=company,
            location_filter=location,
            sources_total=len(sources),
            sources_done=0,
            started_at=_now_iso(),
        )
        self.runs[run_id] = status
        self._subscribers[run_id] = []
        return status

    def subscribe(self, run_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=500)
        subs = self._subscribers.setdefault(run_id, [])
        subs.append(queue)
        return queue

    def _emit(self, run_id: str, event: SearchEvent) -> None:
        subs = self._subscribers.get(run_id, [])
        stale = []
        for idx, queue in enumerate(subs):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                stale.append(idx)
        for idx in reversed(stale):
            subs.pop(idx)

    async def publish(self, run_id: str, event: SearchEvent) -> None:
        self._emit(run_id, event)

    async def update_status(self, run_id: str, **changes) -> None:
        async with self._lock:
            status = self.runs.get(run_id)
            if status is None:
                return
            for key, value in changes.items():
                setattr(status, key, value)
            snapshot = status.model_dump()

        # Emit a status event even though we released the lock; the
        # snapshot is already a copy.
        self._emit(run_id, SearchEvent(type="status", data=snapshot))

    async def increment(self, run_id: str, **fields) -> None:
        async with self._lock:
            status = self.runs.get(run_id)
            if status is None:
                return
            for key, value in fields.items():
                current = getattr(status, key, 0)
                if isinstance(current, int):
                    setattr(status, key, current + int(value))
                else:
                    setattr(status, key, value)
            snapshot = status.model_dump()
        self._emit(run_id, SearchEvent(type="status", data=snapshot))

    def get_status(self, run_id: str) -> Optional[SearchStatus]:
        return self.runs.get(run_id)

    def list_runs(self) -> List[SearchStatus]:
        return list(self.runs.values())


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


# Module-level singleton used by the API layer.
search_store = SearchStore()
