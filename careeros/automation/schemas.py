from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel


class CandidateProfile(BaseModel):
    full_name: str
    email: str
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    portfolio: str = ""
    additional_fields: Dict[str, str] = {}


class AutomationStartRequest(BaseModel):
    job_url: str
    job_id: Optional[int] = None
    platform: Optional[str] = None
    resume_id: Optional[int] = None
    resume_path: Optional[str] = None
    cover_letter_id: Optional[int] = None
    cover_letter_path: Optional[str] = None
    candidate: CandidateProfile
    headless: bool = True
    extra: Dict[str, str] = {}


class LogEntry(BaseModel):
    timestamp: str
    level: str
    message: str
    step: str


class ScreenshotEntry(BaseModel):
    timestamp: str
    path: str
    step: str


class AutomationStatus(BaseModel):
    run_id: Optional[str] = None
    status: str = "idle"
    platform: Optional[str] = None
    url: Optional[str] = None
    company: Optional[str] = None
    current_step: Optional[str] = None
    message: Optional[str] = None
    manual_review_required: bool = False
    captcha_detected: bool = False
    progress: int = 0
    started_at: Optional[str] = None
    updated_at: Optional[str] = None
    screenshots: List[ScreenshotEntry] = []
    error: Optional[str] = None


class ApplicationHistoryEntry(BaseModel):
    run_id: str
    job_id: Optional[int] = None
    job_url: str
    platform: Optional[str] = None
    company: Optional[str] = None
    status: str
    applied_at: Optional[str] = None
    screenshot: Optional[str] = None
    screenshots: List[str] = []
    message: Optional[str] = None
    created_at: str


def now_iso() -> str:
    return datetime.utcnow().isoformat()
