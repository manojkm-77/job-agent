import uuid
from pathlib import Path


class BrowserSession:
    def __init__(self, headless: bool = True, screenshots_dir: str = "screenshots") -> None:
        self.headless = headless
        self.screenshots_dir = Path(screenshots_dir)
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    async def launch(self):
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)
        self._context = await self._browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            accept_downloads=True,
        )
        self._page = await self._context.new_page()
        return self._page

    @property
    def page(self):
        if self._page is None:
            raise RuntimeError("Browser session not launched")
        return self._page

    async def goto(self, url: str, timeout: int = 30000) -> None:
        await self._page.goto(url, wait_until="domcontentloaded", timeout=timeout)

    async def wait(self, timeout: int = 5000) -> None:
        await self._page.wait_for_timeout(timeout)

    async def screenshot(self, step: str) -> str:
        safe_step = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in step)
        name = f"{safe_step}_{uuid.uuid4().hex[:8]}.png"
        path = self.screenshots_dir / name
        await self._page.screenshot(path=str(path), full_page=False)
        return str(path)

    async def close(self) -> None:
        errors = []
        for closer in (self._context, self._browser, self._playwright):
            try:
                if closer is not None:
                    await closer.close()
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)
        self._page = None
        self._context = None
        self._browser = None
        self._playwright = None
        if errors:
            raise errors[0]
