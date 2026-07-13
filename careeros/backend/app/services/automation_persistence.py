import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from ..db.models import Application, AutomationRun, User  # noqa: E402
from ..db.session import SessionLocal  # noqa: E402
from automation.schemas import ApplicationHistoryEntry  # noqa: E402


def _parse(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return None


async def upsert_automation_run(session: AsyncSession, entry: ApplicationHistoryEntry) -> AutomationRun:
    result = await session.execute(select(AutomationRun).filter(AutomationRun.run_id == entry.run_id))
    run = result.scalars().first()
    if run is None:
        run = AutomationRun(run_id=entry.run_id)
        session.add(run)
    run.job_id = entry.job_id
    run.job_url = entry.job_url
    run.platform = entry.platform
    run.company = entry.company
    run.status = entry.status
    run.message = entry.message
    run.screenshots = entry.screenshots or ([entry.screenshot] if entry.screenshot else [])
    run.applied_at = _parse(entry.applied_at)
    run.finished_at = _parse(entry.created_at)
    return run


async def sync_application(session: AsyncSession, entry: ApplicationHistoryEntry) -> None:
    if not entry.job_id:
        return
    result = await session.execute(select(User).limit(1))
    user = result.scalars().first()
    if user is None:
        return
    result = await session.execute(
        select(Application).filter(Application.job_id == entry.job_id, Application.user_id == user.id)
    )
    application = result.scalars().first()
    if application is None:
        application = Application(user_id=user.id, job_id=entry.job_id, status=entry.status)
        session.add(application)
    else:
        application.status = entry.status
    if entry.status == "submitted" and entry.applied_at:
        application.applied_at = _parse(entry.applied_at)


async def persist_history(entry: ApplicationHistoryEntry) -> None:
    async with SessionLocal() as session:
        await upsert_automation_run(session, entry)
        await sync_application(session, entry)
        await session.commit()


async def get_automation_runs(session: AsyncSession) -> List[ApplicationHistoryEntry]:
    result = await session.execute(select(AutomationRun).order_by(AutomationRun.created_at.desc()))
    runs = result.scalars().all()
    entries = []
    for run in runs:
        entries.append(
            ApplicationHistoryEntry(
                run_id=run.run_id,
                job_id=run.job_id,
                job_url=run.job_url,
                platform=run.platform,
                company=run.company,
                status=run.status,
                applied_at=run.applied_at.isoformat() if run.applied_at else None,
                screenshots=run.screenshots or [],
                screenshot=(run.screenshots or [None])[0],
                message=run.message,
                created_at=run.created_at.isoformat() if run.created_at else "",
            )
        )
    return entries
