from .base import BasePlatform


class WorkdayPlatform(BasePlatform):
    name = "workday"
    friendly_name = "Workday"

    URL_HINTS = ["workday.com", "myworkdayjobs.com", "wd1.myworkdayjobs.com", "workdaysuccessfactors"]
    HTML_HINTS = ["workday", "myworkday", "wd-"]

    SUBMIT_SELECTORS = [
        "button:has-text('Submit')",
        "button:has-text('Apply')",
        "button[type=submit]",
    ]
    RESUME_INPUT_HINTS = ["resume", "cv"]
    COVER_LETTER_INPUT_HINTS = ["cover", "letter"]

    async def apply(self, ctx) -> str:
        page = ctx.page
        await ctx.log("info", "Workday detected — multi-step flow, automating first steps", "fill_form")
        apply_clicked = await self._click_apply(page)
        if apply_clicked:
            await page.wait_for_timeout(3000)
            await ctx.screenshot("workday_apply_step")
        await self._fill_fields(ctx)
        await ctx.set_progress(50)
        await self._upload_files(ctx)
        await ctx.set_progress(70)
        await self._pre_submit_captcha_check(ctx)
        await ctx.log(
            "info",
            "Workday flow is partially automated; pausing for manual completion of remaining steps.",
            "manual_review",
        )
        await ctx.await_review(
            "Workday uses a multi-step flow. Please complete remaining steps and submit in the browser, then resume."
        )
        await ctx.set_progress(95)
        await ctx.screenshot("workday_after_review")
        return self.name

    async def _click_apply(self, page) -> bool:
        for selector in [
            "button:has-text('Apply')",
            "a:has-text('Apply')",
            "button:has-text('Apply for this job')",
        ]:
            try:
                locator = page.locator(selector).first
                if await locator.count() and await locator.is_visible():
                    await locator.click()
                    return True
            except Exception:  # noqa: BLE001
                continue
        return False
