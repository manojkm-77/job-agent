import asyncio
import json
import sys
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ..db.session import get_db  # noqa: E402
from ..db.models import Resume, CoverLetter, Job  # noqa: E402
from ..core.logging import logger  # noqa: E402
from ..services.automation_persistence import get_automation_runs, persist_history  # noqa: E402
from automation.manager import get_manager  # noqa: E402
from automation.schemas import (  # noqa: E402
    ApplicationHistoryEntry,
    AutomationStartRequest,
    AutomationStatus,
    LogEntry,
)

router = APIRouter(prefix="/automation", tags=["automation"])

manager = get_manager()
manager.history_sink = persist_history


@router.post("/start", response_model=AutomationStatus)
async def start_automation(
    payload: AutomationStartRequest,
    db: AsyncSession = Depends(get_db),
):
    logger.info(f"Automation start requested for URL: {payload.job_url}")
    resume_path = payload.resume_path
    if payload.resume_id and not resume_path:
        result = await db.execute(select(Resume).filter(Resume.id == payload.resume_id))
        resume = result.scalars().first()
        if not resume or not resume.file_path:
            raise HTTPException(status_code=404, detail="Resume not found")
        resume_path = resume.file_path

    cover_letter_path = payload.cover_letter_path
    if payload.cover_letter_id and not cover_letter_path:
        result = await db.execute(select(CoverLetter).filter(CoverLetter.id == payload.cover_letter_id))
        cover_letter = result.scalars().first()
        if not cover_letter:
            raise HTTPException(status_code=404, detail="Cover letter not found")
        cover_letter_path = cover_letter.pdf_path or cover_letter.tex_path
        if not cover_letter_path:
            raise HTTPException(status_code=400, detail="Cover letter has no compiled file")

    job_url = payload.job_url
    company = payload.extra.get("company")
    if payload.job_id and (not job_url or not company):
        result = await db.execute(select(Job).filter(Job.id == payload.job_id))
        job = result.scalars().first()
        if not job or not job.url:
            raise HTTPException(status_code=404, detail="Job not found or missing URL")
        if not job_url:
            job_url = job.url
        if not company and job.company:
            company = job.company.name

    request = payload.model_copy(update={
        "job_url": job_url,
        "resume_path": resume_path,
        "cover_letter_path": cover_letter_path,
    })
    if company:
        request.extra["company"] = company
    if payload.job_id is not None:
        request.extra.setdefault("job_id", payload.job_id)

    try:
        status_out = await manager.start(request)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return status_out


@router.get("/status", response_model=AutomationStatus)
async def get_status():
    return manager.get_status()


@router.get("/logs", response_model=List[LogEntry])
async def get_logs():
    return manager.get_logs()


@router.get("/history", response_model=List[ApplicationHistoryEntry])
async def get_history(db: AsyncSession = Depends(get_db)):
    try:
        db_entries = await get_automation_runs(db)
    except Exception:  # noqa: BLE001
        db_entries = []
    combined = {entry.run_id: entry for entry in db_entries}
    for entry in manager.get_history():
        combined.setdefault(entry.run_id, entry)
    ordered = sorted(combined.values(), key=lambda e: e.created_at or "", reverse=True)
    return ordered


@router.post("/stop", response_model=AutomationStatus)
async def stop_automation():
    logger.info("Automation stop requested")
    return await manager.stop()


@router.post("/resume", response_model=AutomationStatus)
async def resume_automation():
    logger.info("Automation resume requested")
    return await manager.resume()


@router.get("/stream")
async def stream_events():
    queue = manager.store.subscribe()

    def format_event(event_type: str, data: dict) -> str:
        return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"

    async def event_generator():
        yield format_event("status", manager.get_status().model_dump())
        try:
            while True:
                entry = await queue.get()
                yield format_event(entry["type"], entry["data"])
        except asyncio.CancelledError:
            return

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
