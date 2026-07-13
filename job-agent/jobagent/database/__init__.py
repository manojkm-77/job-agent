"""Database package: models, enums, session, and repository helpers."""
from .enums import ApplicationStatus, JobSource, JobStatus
from .models import (
    Application,
    Base,
    Company,
    Job,
    ResumeProfile,
    ResumeVersion,
    utcnow,
)
from .repository import (
    application_exists,
    find_job,
    get_or_create_company,
    upsert_job,
)
from .session import (
    dispose_db,
    get_engine,
    get_session,
    get_sessionmaker,
    init_db,
    session_scope,
)

__all__ = [
    "ApplicationStatus",
    "JobSource",
    "JobStatus",
    "Application",
    "Base",
    "Company",
    "Job",
    "ResumeProfile",
    "ResumeVersion",
    "utcnow",
    "application_exists",
    "find_job",
    "get_or_create_company",
    "upsert_job",
    "dispose_db",
    "get_engine",
    "get_session",
    "get_sessionmaker",
    "init_db",
    "session_scope",
]
