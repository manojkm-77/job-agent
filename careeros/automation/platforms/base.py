from typing import List


class BasePlatform:
    name: str = "base"
    friendly_name: str = "Generic ATS"

    URL_HINTS: List[str] = []
    HTML_HINTS: List[str] = []

    SUBMIT_SELECTORS: List[str] = [
        "button[type=submit]",
        "input[type=submit]",
        "button:has-text('Submit')",
        "button:has-text('Apply')",
    ]
    RESUME_INPUT_HINTS: List[str] = ["resume", "cv", "upload"]
    COVER_LETTER_INPUT_HINTS: List[str] = ["cover", "letter"]

    def detect(self, url: str, html: str = "") -> bool:
        url_lower = (url or "").lower()
        if any(hint in url_lower for hint in self.URL_HINTS):
            return True
        if html:
            html_lower = html.lower()
            if any(hint in html_lower for hint in self.HTML_HINTS):
                return True
        return False

    async def login(self, ctx) -> None:
        return None

    async def apply(self, ctx) -> str:
        await ctx.log("info", f"Filling {self.friendly_name} application form", "fill_form")
        await self._fill_fields(ctx)
        await ctx.set_progress(40)
        await self._upload_files(ctx)
        await ctx.set_progress(70)
        await self._pre_submit_captcha_check(ctx)
        await self._submit(ctx)
        await ctx.set_progress(95)
        await ctx.screenshot("after_submit")
        return self.name

    async def _fill_fields(self, ctx) -> None:
        page = ctx.page
        inputs = await self._collect_inputs(page)
        full_name = ctx.profile.full_name.strip()
        name_parts = full_name.split()
        first_name = name_parts[0] if name_parts else full_name
        last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""

        has_first = any("first" in i["sig"] and "name" in i["sig"] for i in inputs)
        has_last = any("last" in i["sig"] and "name" in i["sig"] for i in inputs)

        for item in inputs:
            if item["type"] == "file":
                continue
            value = self._map_value(item["sig"], ctx, first_name, last_name, has_first, has_last)
            if not value:
                continue
            try:
                if await item["element"].is_visible():
                    await self._set_value(item["element"], value)
                    await ctx.log("debug", f"Filled field: {item['label'] or item['name']}", "fill_form")
            except Exception as exc:  # noqa: BLE001
                await ctx.log("warning", f"Could not fill field {item['label']}: {exc}", "fill_form")

    def _map_value(self, sig, ctx, first_name, last_name, has_first, has_last) -> str:
        profile = ctx.profile
        if "email" in sig:
            return profile.email
        if "phone" in sig or "tel" in sig or "mobile" in sig:
            return profile.phone
        if "linkedin" in sig:
            return profile.linkedin
        if "portfolio" in sig or "website" in sig:
            return profile.portfolio
        if "location" in sig or "city" in sig or "address" in sig:
            return profile.location
        if "first" in sig and "name" in sig:
            return first_name
        if "last" in sig and "name" in sig:
            return last_name
        if "name" in sig:
            if has_first or has_last:
                return ""
            return profile.full_name
        for key, val in profile.additional_fields.items():
            if key.lower() in sig or sig in key.lower():
                return val
        return ""

    async def _upload_files(self, ctx) -> None:
        page = ctx.page
        file_inputs = await self._collect_file_inputs(page)
        if not file_inputs:
            await ctx.log("info", "No file upload fields detected", "upload")
            return
        resume_assigned = False
        cover_assigned = False
        for item in file_inputs:
            sig = item["sig"]
            target = None
            if (not resume_assigned) and any(h in sig for h in self.RESUME_INPUT_HINTS):
                target = ctx.resume_path
                resume_assigned = True
            elif (not cover_assigned) and any(h in sig for h in self.COVER_LETTER_INPUT_HINTS):
                target = ctx.cover_letter_path
                cover_assigned = True
            elif not resume_assigned and ctx.resume_path:
                target = ctx.resume_path
                resume_assigned = True
            elif not cover_assigned and ctx.cover_letter_path:
                target = ctx.cover_letter_path
                cover_assigned = True
            if not target:
                continue
            try:
                if await item["element"].is_visible():
                    await item["element"].set_input_files(target)
                    await ctx.log("info", f"Uploaded {target} to {item['label'] or 'file field'}", "upload")
                    await ctx.screenshot(f"upload_{item['label'] or 'file'}")
            except Exception as exc:  # noqa: BLE001
                await ctx.log("warning", f"Upload failed for {item['label']}: {exc}", "upload")

    async def _pre_submit_captcha_check(self, ctx) -> None:
        result = await ctx.detect_captcha()
        if result.get("detected"):
            await ctx.log(
                "warning",
                f"CAPTCHA detected (provider={result.get('provider')}). Pausing for manual review.",
                "captcha",
            )
            await ctx.await_review(
                "A CAPTCHA was detected. Please solve it in the browser, then resume."
            )
            recheck = await ctx.detect_captcha()
            if recheck.get("detected"):
                await ctx.log(
                    "error",
                    "CAPTCHA still present after manual review. Not bypassing; aborting.",
                    "captcha",
                )
                raise CaptchaStillPresent(recheck)

    async def _submit(self, ctx) -> None:
        page = ctx.page
        for selector in self.SUBMIT_SELECTORS:
            try:
                locator = page.locator(selector).first
                if await locator.count() and await locator.is_visible():
                    await ctx.log("info", f"Clicking submit ({selector})", "submit")
                    await locator.click()
                    await page.wait_for_timeout(2000)
                    return
            except Exception as exc:  # noqa: BLE001
                await ctx.log("warning", f"Submit via {selector} failed: {exc}", "submit")
        await ctx.log(
            "warning",
            "No confident submit button found; pausing for manual submission.",
            "submit",
        )
        await ctx.await_review("Could not automatically submit. Please submit manually, then resume.")

    async def _collect_inputs(self, page) -> List[dict]:
        elements = await page.locator("input, textarea, select").element_handles()
        items = []
        for el in elements:
            try:
                tag = (await el.get_attribute("tagName") or "INPUT").upper()
                if tag == "SELECT":
                    continue
                input_type = (await el.get_attribute("type") or "text").lower()
                name = (await el.get_attribute("name") or "").lower()
                pid = (await el.get_attribute("id") or "").lower()
                placeholder = (await el.get_attribute("placeholder") or "").lower()
                label = await self._label_for(page, el, pid)
                sig = " ".join([label, name, pid, placeholder])
                items.append({
                    "element": page.locator(f"#{pid}") if pid else el,
                    "label": label,
                    "name": name,
                    "type": input_type,
                    "sig": sig,
                })
            except Exception:  # noqa: BLE001
                continue
        return items

    async def _collect_file_inputs(self, page) -> List[dict]:
        elements = await page.locator("input[type=file]").element_handles()
        items = []
        for el in elements:
            try:
                name = (await el.get_attribute("name") or "").lower()
                pid = (await el.get_attribute("id") or "").lower()
                label = await self._label_for(page, el, pid)
                sig = " ".join([label, name, pid])
                items.append({
                    "element": page.locator(f"#{pid}") if pid else el,
                    "label": label,
                    "name": name,
                    "sig": sig,
                })
            except Exception:  # noqa: BLE001
                continue
        return items

    async def _label_for(self, page, el, pid: str) -> str:
        try:
            if pid:
                lab = page.locator(f"label[for='{pid}']")
                if await lab.count():
                    return (await lab.first.inner_text()).lower()
            parent = await el.evaluate("node => { const p = node.closest('label'); return p ? p.innerText : ''; }")
            if parent:
                return parent.lower()
        except Exception:  # noqa: BLE001
            pass
        return ""

    async def _set_value(self, element, value: str) -> None:
        try:
            await element.fill(value)
        except Exception:  # noqa: BLE001
            await element.evaluate(
                "(node, val) => { node.value = val; node.dispatchEvent(new Event('input', {bubbles:true})); node.dispatchEvent(new Event('change', {bubbles:true})); }",
                value,
            )


class CaptchaStillPresent(Exception):
    def __init__(self, detail: dict) -> None:
        super().__init__("CAPTCHA still present after manual review")
        self.detail = detail
