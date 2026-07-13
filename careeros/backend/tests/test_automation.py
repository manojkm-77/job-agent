import asyncio
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from automation.captcha import match_captcha_text
from automation.manager import get_manager
from automation.platforms import detect_platform
from automation.schemas import (
    ApplicationHistoryEntry,
    AutomationStartRequest,
    CandidateProfile,
)
from automation.store import AutomationStore


class FakeLocator:
    async def count(self):
        return 0

    async def element_handles(self):
        return []

    @property
    def first(self):
        return self

    async def is_visible(self):
        return False

    async def inner_text(self):
        return ""

    async def fill(self, value):
        return None

    async def set_input_files(self, path):
        return None

    async def click(self):
        return None


class FakePage:
    async def content(self):
        return "<html><body></body></html>"

    async def evaluate(self, *args, **kwargs):
        return ""

    def locator(self, selector):
        return FakeLocator()

    async def wait_for_timeout(self, *args, **kwargs):
        return None

    async def screenshot(self, *args, **kwargs):
        return None


class FakeSession:
    def __init__(self, headless=True, screenshots_dir="screenshots"):
        self.headless = headless
        self._page = FakePage()

    async def launch(self):
        return self._page

    @property
    def page(self):
        return self._page

    async def goto(self, url, timeout=30000):
        return None

    async def wait(self, timeout=5000):
        return None

    async def screenshot(self, step):
        return f"screenshots/{step}.png"

    async def close(self):
        return None


def make_request():
    return AutomationStartRequest(
        job_url="https://boards.greenhouse.io/acme/jobs/123",
        job_id=7,
        platform="greenhouse",
        resume_path="uploads/resume.pdf",
        cover_letter_path="generated_resumes/cl.pdf",
        candidate=CandidateProfile(
            full_name="John Doe",
            email="candidate@careeros.com",
            phone="+1 555 000 0000",
            location="Remote",
        ),
    )


def test_captcha_text_matching():
    assert match_captcha_text("Please verify you are a human") != []
    assert match_captcha_text("I'm not a robot") != []
    assert match_captcha_text("Welcome to our career page") == []


@pytest.mark.asyncio
async def test_platform_detection_by_url():
    gh = await detect_platform("https://boards.greenhouse.io/acme/jobs/1")
    assert gh.name == "greenhouse"
    lv = await detect_platform("https://jobs.lever.co/acme/2")
    assert lv.name == "lever"
    wd = await detect_platform("https://acme.wd1.myworkdayjobs.com/careers")
    assert wd.name == "workday"


@pytest.mark.asyncio
async def test_store_log_status_history():
    store = AutomationStore()
    store.log("info", "hello", "step")
    await store.update_status(status="running", progress=50)
    assert store.status.status == "running"
    assert store.status.progress == 50
    store.add_history(
        ApplicationHistoryEntry(
            run_id="abc",
            job_url="https://example.com",
            platform="greenhouse",
            status="submitted",
            created_at="2026-01-01T00:00:00",
        )
    )
    assert store.get_history()[0].status == "submitted"


@pytest.mark.asyncio
async def test_api_status_and_history_empty(db):
    async def override_get_db():
        yield db
    from app.db.session import get_db
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r1 = await ac.get("/api/v1/automation/status")
            assert r1.status_code == 200
            assert r1.json()["status"] == "idle"
            r2 = await ac.get("/api/v1/automation/history")
            assert r2.status_code == 200
            assert r2.json() == []
            r3 = await ac.get("/api/v1/automation/logs")
            assert r3.status_code == 200
            assert r3.json() == []
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_automation_lifecycle_with_fake_session():
    manager = get_manager()
    original_factory = manager.session_factory
    manager.session_factory = FakeSession
    try:
        await manager.start(make_request())
        for _ in range(100):
            if manager.get_status().status in ("awaiting_review", "completed", "failed", "stopped"):
                break
            await asyncio.sleep(0.02)
        assert manager.get_status().status == "awaiting_review"

        await manager.resume()
        for _ in range(100):
            if manager.get_status().status in ("completed", "failed", "stopped"):
                break
            await asyncio.sleep(0.02)
        assert manager.get_status().status == "completed"
        assert manager.get_history()[0].status == "submitted"
    finally:
        manager.session_factory = original_factory


@pytest.mark.asyncio
async def test_automation_requires_stop_before_restart():
    manager = get_manager()
    original_factory = manager.session_factory
    manager.session_factory = FakeSession
    try:
        manager.store.cancel_event = None
        manager.store.resume_event = None
        await manager.start(make_request())
        with pytest.raises(RuntimeError):
            await manager.start(make_request())
        await manager.stop()
        for _ in range(100):
            if not manager.is_active():
                break
            await asyncio.sleep(0.02)
    finally:
        manager.session_factory = original_factory
