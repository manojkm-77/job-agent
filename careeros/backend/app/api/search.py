"""Search Agent API.

Endpoints:
  GET  /search/sources                 - list available sources
  POST /search                        - start a search (returns run_id)
  GET  /search/{run_id}              - current status snapshot
  GET  /search/{run_id}/events      - SSE stream of live progress
  POST /search/{run_id}/stop         - stop an in-progress run
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.session import get_db
from ..schemas.schemas import (
    SearchEvent,
    SearchProgress,
    SearchRequest,
    SearchStartResponse,
    SourceInfo,
)
from ..core.logging import logger

from ..search.agent import SearchAgent
from ..search.sources import get_sources, list_sources
from ..search.store import search_store

router = APIRouter()

# Maps run_id -> stop event so the /stop endpoint can signal the run.
RUN_STOP_EVENTS: Dict[str, asyncio.Event] = {}
_agent = SearchAgent(search_store)


@router.get("/search/sources", response_model=List[SourceInfo])
async def search_sources(db: AsyncSession = Depends(get_db)):
    out = []
    for src in list_sources():
        out.append(SourceInfo(name=src.name, friendly_name=src.friendly_name, enabled=True))
    return out


@router.post("/search", response_model=SearchStartResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_search(payload: SearchRequest, db: AsyncSession = Depends(get_db)):
    sources = get_sources(payload.sources) if payload.sources else list_sources()
    if not sources:
        raise HTTPException(status_code=400, detail="No valid sources selected")
    run_id = uuid.uuid4().hex
    stop_event = asyncio.Event()
    RUN_STOP_EVENTS[run_id] = stop_event
    search_store.create_run(
        run_id,
        query=payload.query,
        company=payload.company_filter,
        location=payload.location_filter,
        sources=[s.name for s in sources],
    )
    max_pages = payload.max_pages or 5
    max_jobs = payload.max_jobs_per_source or 200
    logger.info(f"Starting search run {run_id} across {len(sources)} sources")
    asyncio.create_task(
        _agent.run(
            run_id,
            query=payload.query,
            company=payload.company_filter,
            location=payload.location_filter,
            sources=sources,
            stop_event=stop_event,
            max_pages=max_pages,
            max_jobs_per_source=max_jobs,
        )
    )
    return SearchStartResponse(
        run_id=run_id,
        sources=[s.name for s in sources],
        query=payload.query,
        company_filter=payload.company_filter,
        location_filter=payload.location_filter,
    )


@router.get("/search/{run_id}", response_model=SearchProgress)
async def search_status(run_id: str):
    status_obj = search_store.get_status(run_id)
    if status_obj is None:
        raise HTTPException(status_code=404, detail="Search run not found")
    return status_obj


@router.post("/search/{run_id}/stop", response_model=SearchProgress)
async def stop_search(run_id: str):
    status_obj = search_store.get_status(run_id)
    if status_obj is None:
        raise HTTPException(status_code=404, detail="Search run not found")
    event = RUN_STOP_EVENTS.get(run_id)
    if event is not None:
        event.set()
    await search_store.update_status(run_id, message="Stop requested.")
    return status_obj


@router.get("/search/{run_id}/events")
async def search_events(run_id: str):
    status_obj = search_store.get_status(run_id)
    if status_obj is None:
        raise HTTPException(status_code=404, detail="Search run not found")

    queue = search_store.subscribe(run_id)

    async def event_stream():
        initial = search_store.get_status(run_id)
        if initial is not None:
            yield _sse(SearchEvent(type="status", data=initial.model_dump()))
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                st = search_store.get_status(run_id)
                if st is not None and st.status in ("completed", "stopped", "failed"):
                    while not queue.empty():
                        yield _sse(queue.get_nowait())
                    break
                continue
            yield _sse(event)
            if event.type in ("done", "close"):
                while not queue.empty():
                    yield _sse(queue.get_nowait())
                break

    return StreamingResponse(event_stream(), media_type="text/event-stream")


def _sse(event: SearchEvent) -> str:
    return f"data: {event.model_dump_json()}\n\n"
