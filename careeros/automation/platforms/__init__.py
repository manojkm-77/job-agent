from .ashby import AshbyPlatform
from .base import BasePlatform, CaptchaStillPresent
from .greenhouse import GreenhousePlatform
from .lever import LeverPlatform
from .workday import WorkdayPlatform

PLATFORMS = [
    GreenhousePlatform(),
    LeverPlatform(),
    AshbyPlatform(),
    WorkdayPlatform(),
]

PLATFORM_NAMES = {p.name for p in PLATFORMS}


def get_platform(name: str) -> BasePlatform:
    for platform in PLATFORMS:
        if platform.name == name:
            return platform
    return BasePlatform()


async def detect_platform(url: str, page=None) -> BasePlatform:
    html = ""
    if page is not None:
        try:
            html = await page.content()
        except Exception:  # noqa: BLE001
            html = ""
    for platform in PLATFORMS:
        if platform.detect(url, html):
            return platform
    return BasePlatform()


__all__ = [
    "PLATFORMS",
    "PLATFORM_NAMES",
    "BasePlatform",
    "GreenhousePlatform",
    "LeverPlatform",
    "AshbyPlatform",
    "WorkdayPlatform",
    "CaptchaStillPresent",
    "get_platform",
    "detect_platform",
]
