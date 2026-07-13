"""Enumerations shared across the data model."""
from __future__ import annotations

import enum


class JobSource(str, enum.Enum):
    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"
    WELLFOUND = "wellfound"
    YC = "yc"
    LINKEDIN = "linkedin"
    INDEED = "indeed"
    NAUKRI = "naukri"
    INTERNSHALA = "internshala"
    MANUAL = "manual"


class JobStatus(str, enum.Enum):
    DISCOVERED = "discovered"   # freshly scraped
    SCORED = "scored"           # scoring computed
    REJECTED = "rejected"       # below threshold
    QUEUED = "queued"           # passed threshold, awaiting application
    PROCESSED = "processed"     # tailoring/application generated


class ApplicationStatus(str, enum.Enum):
    PREPARED = "prepared"       # resume + cover letter generated, not submitted
    PENDING_REVIEW = "pending_review"  # form filled, paused for human review
    SUBMITTED = "submitted"
    FAILED = "failed"
    INTERVIEW = "interview"
    REJECTED = "rejected"
    OFFER = "offer"
