import asyncio
import uuid
from typing import Awaitable, Callable, Optional

from .context import ApplyContext
from .schemas import (
    ApplicationHistoryEntry,
    AutomationStartRequest,
    AutomationStatus,
    now_iso,
)
from .session import BrowserSession
from .store import AutomationStore
from .captcha import detect_captcha
from .platforms import detect_platform, CaptchaStillPresent


TERMINAL_STATUSES = {"completed", "failed", "stopped"}


class RunCancelled(Exception):
    pass


class AutomationManager:
    def __init__(self, session_factory=BrowserSession, store: Optional[AutomationStore] = None) -> None:
        self.session_factory = session_factory
        self.store = store or AutomationStore()
        self._session = None
        self._task: Optional[asyncio.Task] = None
        self.history_sink: Optional[Callable[[ApplicationHistoryEntry], Awaitable[None]]] = None

    def get_status(self) -> AutomationStatus:
        return self.store.status

    def get_logs(self):
        return self.store.get_logs()

    def get_history(self):
        return self.store.get_history()

    def is_active(self) -> bool:
        return self.store.status.status not in ({"idle"} | TERMINAL_STATUSES)

    async def start(self, request: AutomationStartRequest) -> AutomationStatus:
        if self.is_active():
            raise RuntimeError("An automation run is already in progress")
        run_id = uuid.uuid4().hex
        if request.job_id is not None:
            request.extra.setdefault("job_id", request.job_id)
        self.store.resume_event = asyncio.Event()
        self.store.cancel_event = asyncio.Event()
        company = request.extra.get("company") or _company_from_url(request.job_url)
        await self.store.update_status(
            run_id=run_id,
            status="starting",
            platform=request.platform,
            url=request.job_url,
            company=company,
            current_step="init",
            message="Starting automation run",
            manual_review_required=False,
            captcha_detected=False,
            progress=5,
            started_at=now_iso(),
            error=None,
            screenshots=[],
        )
        self._task = asyncio.create_task(self.run(request, run_id))
        return self.store.status

    async def stop(self) -> AutomationStatus:
        if self.store.cancel_event is not None:
            self.store.cancel_event.set()
        if self.store.resume_event is not None:
            self.store.resume_event.set()
        await self.store.update_status(status="stopping", message="Stop requested by user")
        return self.store.status

    async def resume(self) -> AutomationStatus:
        if self.store.resume_event is not None:
            self.store.resume_event.set()
        await self.store.update_status(message="Resume requested by user")
        return self.store.status

    async def run(self, request: AutomationStartRequest, run_id: str) -> None:
        session = self.session_factory(headless=request.headless)
        self._session = session
        history_status = "failed"
        history_message = None
        try:
            await self._log("info", f"Launching browser (headless={request.headless})", "init")
            await session.launch()
            await self._require_continue()
            await self.store.update_status(status="navigating", current_step="navigate", progress=10)
            await self._log("info", f"Navigating to {request.job_url}", "navigate")
            await session.goto(request.job_url)
            await session.wait(2000)
            await self._screenshot("landing")

            platform = await detect_platform(request.job_url, session.page)
            if request.platform and request.platform != platform.name:
                from .platforms import get_platform
                platform = get_platform(request.platform)
            await self.store.update_status(platform=platform.name)
            await self._log("info", f"Detected platform: {platform.friendly_name}", "detect")

            await self._require_continue()
            await self.store.update_status(status="logging_in", current_step="login", progress=20)
            await platform.login(self._make_context(request))

            await self._require_continue()
            await self.store.update_status(status="filling_form", current_step="fill_form", progress=30)
            await platform.apply(self._make_context(request))

            await self._require_continue()
            await self.store.update_status(
                status="completed",
                current_step="done",
                progress=100,
                message="Application submitted",
                manual_review_required=False,
                captcha_detected=False,
            )
            history_status = "submitted"
            history_message = "Application submitted successfully"
            await self._log("info", "Application completed", "done")
        except CaptchaStillPresent:
            await self.store.update_status(
                status="failed",
                current_step="captcha",
                error="CAPTCHA still present after manual review",
                message="Aborted: CAPTCHA not solved during manual review",
                manual_review_required=False,
            )
            history_status = "failed"
            history_message = "CAPTCHA not solved during manual review"
            await self._log("error", "Aborted due to unresolved CAPTCHA", "captcha")
        except RunCancelled:
            await self.store.update_status(status="stopped", current_step="stopped", message="Run stopped by user")
            history_status = "stopped"
            history_message = "Run stopped by user"
            await self._log("info", "Run stopped by user", "stopped")
        except Exception as exc:  # noqa: BLE001
            await self.store.update_status(
                status="failed",
                current_step="error",
                error=str(exc),
                message=f"Run failed: {exc}",
            )
            history_status = "failed"
            history_message = str(exc)
            await self._log("error", f"Run failed: {exc}", "error")
        finally:
            screenshot = self.store.status.screenshots[-1].path if self.store.status.screenshots else None
            screenshots = [s.path for s in self.store.status.screenshots]
            entry = ApplicationHistoryEntry(
                run_id=run_id,
                job_id=request.job_id or request.extra.get("job_id"),
                job_url=request.job_url,
                platform=self.store.status.platform,
                company=self.store.status.company,
                status=history_status,
                applied_at=now_iso() if history_status == "submitted" else None,
                screenshot=screenshot,
                screenshots=screenshots,
                message=history_message,
                created_at=now_iso(),
            )
            self.store.add_history(entry)
            if self.history_sink is not None:
                try:
                    await self.history_sink(entry)
                except Exception as exc:  # noqa: BLE001
                    await self._log("error", f"Failed to persist run history: {exc}", "history")
            try:
                await session.close()
            except Exception:  # noqa: BLE001
                pass
            self._session = None

    def _make_context(self, request: AutomationStartRequest) -> ApplyContext:
        return ApplyContext(
            page=self._session.page,
            profile=request.candidate,
            resume_path=request.resume_path,
            cover_letter_path=request.cover_letter_path,
            log=self._log,
            screenshot=self._screenshot,
            detect_captcha=self._detect_captcha,
            should_continue=self._should_continue,
            await_review=self._await_review,
            set_progress=self._set_progress,
        )

    async def _log(self, level: str, message: str, step: str = "") -> None:
        await self.store.publish_log(self.store.log(level, message, step))

    async def _screenshot(self, step: str) -> str:
        path = await self._session.screenshot(step)
        self.store.add_screenshot(step, path)
        await self.store.update_status(screenshots=list(self.store.status.screenshots))
        return path

    async def _detect_captcha(self) -> dict:
        result = await detect_captcha(self._session.page)
        if result.get("detected"):
            await self.store.update_status(captcha_detected=True)
        return result

    def _should_continue(self) -> bool:
        if self.store.cancel_event is None:
            return True
        return not self.store.cancel_event.is_set()

    async def _set_progress(self, value: int) -> None:
        await self.store.update_status(progress=value)

    async def _require_continue(self) -> None:
        if not self._should_continue():
            raise RunCancelled()

    async def _await_review(self, message: str) -> bool:
        await self.store.update_status(
            status="awaiting_review",
            manual_review_required=True,
            current_step="manual_review",
            message=message,
        )
        await self._log("warning", f"Paused for manual review: {message}", "manual_review")
        event = self.store.resume_event
        cancel = self.store.cancel_event
        while True:
            if cancel is not None and cancel.is_set():
                raise RunCancelled()
            try:
                await asyncio.wait_for(event.wait(), timeout=2.0)
            except asyncio.TimeoutError:
                continue
            event.clear()
            if cancel is not None and cancel.is_set():
                raise RunCancelled()
            break
        await self.store.update_status(
            status="resuming",
            manual_review_required=False,
            current_step="resume",
            message="Manual review complete, resuming",
        )
        return True


def _company_from_url(url: str) -> Optional[str]:
    try:
        from urllib.parse import urlparse
        netloc = urlparse(url).netloc
        parts = [p for p in netloc.split(".") if p not in ("www", "jobs", "boards", "app", "api")]
        return parts[0].capitalize() if parts else None
    except Exception:  # noqa: BLE001
        return None


_manager: Optional[AutomationManager] = None


def get_manager() -> AutomationManager:
    global _manager
    if _manager is None:
        _manager = AutomationManager()
    return _manager
