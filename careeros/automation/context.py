from typing import Awaitable, Callable, Optional

from .schemas import CandidateProfile


class ApplyContext:
    def __init__(
        self,
        page,
        profile: CandidateProfile,
        resume_path: Optional[str],
        cover_letter_path: Optional[str],
        log: Callable[[str, str, str], Awaitable[None]],
        screenshot: Callable[[str], Awaitable[str]],
        detect_captcha: Callable[[], Awaitable[dict]],
        should_continue: Callable[[], bool],
        await_review: Callable[[str], Awaitable[bool]],
        set_progress: Callable[[int], Awaitable[None]],
    ) -> None:
        self.page = page
        self.profile = profile
        self.resume_path = resume_path
        self.cover_letter_path = cover_letter_path
        self.log = log
        self.screenshot = screenshot
        self.detect_captcha = detect_captcha
        self.should_continue = should_continue
        self.await_review = await_review
        self.set_progress = set_progress
