"""Shared data models for the Search Agent."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class NormalizedJob(BaseModel):
    """A job normalized into a single shape regardless of source."""

    source: str
    source_id: str
    title: str
    company: str
    company_raw: Optional[str] = None
    location: Optional[str] = None
    url: Optional[str] = None
    description: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    experience: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    posted_at: Optional[datetime] = None
    raw: Dict[str, Any] = Field(default_factory=dict)


class SourceProgress(BaseModel):
    name: str
    friendly_name: str
    status: str = "pending"  # pending, running, done, failed, stopped
    pages_fetched: int = 0
    jobs_found: int = 0
    jobs_stored: int = 0
    message: Optional[str] = None


class SearchStatus(BaseModel):
    run_id: str
    status: str = "running"  # running, completed, stopped, failed
    query: Optional[str] = None
    company_filter: Optional[str] = None
    location_filter: Optional[str] = None
    sources_total: int = 0
    sources_done: int = 0
    pages_fetched: int = 0
    jobs_found: int = 0
    jobs_stored: int = 0
    jobs_duplicates: int = 0
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    errors: List[str] = Field(default_factory=list)
    message: Optional[str] = None


class SearchEvent(BaseModel):
    type: str  # status, log, source, job, done, error
    source: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)
