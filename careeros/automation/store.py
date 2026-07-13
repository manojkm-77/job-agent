import asyncio
from typing import List, Optional
from .schemas import (
    ApplicationHistoryEntry,
    AutomationStatus,
    LogEntry,
    ScreenshotEntry,
    now_iso,
)


class AutomationStore:
    def __init__(self) -> None:
        self.status = AutomationStatus()
        self.history: List[ApplicationHistoryEntry] = []
        self._logs: List[LogEntry] = []
        self._subscribers: List[asyncio.Queue] = []
        self._lock = asyncio.Lock()
        self.resume_event: Optional[asyncio.Event] = None
        self.cancel_event: Optional[asyncio.Event] = None

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=500)
        self._subscribers.append(queue)
        return queue

    def _emit(self, payload: dict) -> None:
        stale = []
        for idx, queue in enumerate(self._subscribers):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                stale.append(idx)
        for idx in reversed(stale):
            self._subscribers.pop(idx)

    async def publish_log(self, entry: LogEntry) -> None:
        async with self._lock:
            self._logs.append(entry)
        self._emit({"type": "log", "data": entry.model_dump()})

    def log(self, level: str, message: str, step: str = "") -> LogEntry:
        entry = LogEntry(timestamp=now_iso(), level=level, message=message, step=step)
        return entry

    async def update_status(self, **changes) -> AutomationStatus:
        async with self._lock:
            for key, value in changes.items():
                setattr(self.status, key, value)
            self.status.updated_at = now_iso()
            snapshot = self.status.model_dump()
        self._emit({"type": "status", "data": snapshot})
        return self.status

    def get_logs(self) -> List[LogEntry]:
        return list(self._logs)

    def add_screenshot(self, step: str, path: str) -> ScreenshotEntry:
        entry = ScreenshotEntry(timestamp=now_iso(), path=path, step=step)
        self.status.screenshots.append(entry)
        return entry

    def add_history(self, entry: ApplicationHistoryEntry) -> None:
        self.history.insert(0, entry)

    def get_history(self) -> List[ApplicationHistoryEntry]:
        return list(self.history)

    async def reset(self) -> None:
        async with self._lock:
            self._logs.clear()
            self.status = AutomationStatus()
            self.resume_event = None
            self.cancel_event = None
