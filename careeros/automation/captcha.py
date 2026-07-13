import re
from typing import List


CAPTCHA_TEXT_PATTERNS = [
    r"i'?m not a robot",
    r"verify (?:you are|that you are|you'?re) (?:a )?human",
    r"please (?:complete|solve) (?:the )?(?:captcha|security check|verification)",
    r"unusual traffic",
    r"confirm you are (?:a )?human",
    r"security check",
    r"complete the (?:security|verification) challenge",
    r"prove you are (?:a )?human",
    r"bot verification",
    r"are you a robot",
]

COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in CAPTCHA_TEXT_PATTERNS]

RECAPTCHA_SELECTORS = [
    "iframe[src*='recaptcha']",
    ".g-recaptcha",
    "#g-recaptcha-response",
    "div[data-sitekey]",
    "[data-recaptcha]",
]

HCAPTCHA_SELECTORS = [
    "iframe[src*='hcaptcha']",
    ".h-captcha",
    "[data-hcaptcha-widget-id]",
]

GENERIC_CAPTCHA_SELECTORS = [
    "iframe[title*='captcha' i]",
    "iframe[src*='captcha']",
    "[class*='captcha' i]",
    "[id*='captcha' i]",
    "img[src*='captcha']",
]


def match_captcha_text(text: str) -> List[str]:
    if not text:
        return []
    found = []
    for pattern in COMPILED_PATTERNS:
        if pattern.search(text):
            found.append(pattern.pattern)
    return found


async def detect_captcha(page) -> dict:
    result = {
        "detected": False,
        "provider": None,
        "reasons": [],
        "text_matches": [],
    }
    try:
        body_text = await page.evaluate("() => document.body ? document.body.innerText : ''")
    except Exception:
        body_text = ""
    text_matches = match_captcha_text(body_text)
    if text_matches:
        result["text_matches"].extend(text_matches)
        result["reasons"].append("captcha_text_found")

    for selector in RECAPTCHA_SELECTORS:
        if await _exists(page, selector):
            result["detected"] = True
            result["provider"] = "recaptcha"
            result["reasons"].append(f"selector:{selector}")
            break

    if not result["detected"]:
        for selector in HCAPTCHA_SELECTORS:
            if await _exists(page, selector):
                result["detected"] = True
                result["provider"] = "hcaptcha"
                result["reasons"].append(f"selector:{selector}")
                break

    if not result["detected"]:
        for selector in GENERIC_CAPTCHA_SELECTORS:
            if await _exists(page, selector):
                result["detected"] = True
                result["provider"] = "unknown"
                result["reasons"].append(f"selector:{selector}")
                break

    if text_matches and not result["detected"]:
        result["detected"] = True
        if result["provider"] is None:
            result["provider"] = "unknown"

    return result


async def _exists(page, selector: str) -> bool:
    try:
        count = await page.locator(selector).count()
        return count > 0
    except Exception:
        return False
