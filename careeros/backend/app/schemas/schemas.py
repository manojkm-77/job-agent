from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List

# Token / Auth
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    user_id: Optional[int] = None

class LoginPayload(BaseModel):
    email: EmailStr
    password: str

# User
class UserBase(BaseModel):
    email: EmailStr
    full_name: str

class UserCreate(UserBase):
    password: str

class UserRead(UserBase):
    id: int
    is_active: bool

    class Config:
        from_attributes = True

# Company
class CompanyBase(BaseModel):
    name: str
    website: Optional[str] = None
    mission: Optional[str] = None

class CompanyCreate(CompanyBase):
    pass

class CompanyRead(CompanyBase):
    id: int

    class Config:
        from_attributes = True

# Job
class JobBase(BaseModel):
    title: str
    location: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    status: str = "discovered"
    source: Optional[str] = None
    source_id: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    experience: Optional[str] = None
    skills: Optional[List[str]] = None
    posted_at: Optional[datetime] = None

class JobCreate(JobBase):
    company_name: str

class JobUpdate(BaseModel):
    title: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    status: Optional[str] = None
    source: Optional[str] = None
    source_id: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    experience: Optional[str] = None
    skills: Optional[List[str]] = None
    posted_at: Optional[datetime] = None

class JobRead(JobBase):
    id: int
    company_id: int
    company: Optional[CompanyRead] = None

    class Config:
        from_attributes = True

# Resume
class ResumeBase(BaseModel):
    title: str
    file_type: str
    content: Optional[str] = None
    skills: Optional[List[str]] = None
    experience: Optional[List[dict]] = None
    projects: Optional[List[dict]] = None
    education: Optional[List[dict]] = None
    certifications: Optional[List[str]] = None
    is_default: bool = False

class ResumeCreate(ResumeBase):
    user_id: int

class ResumeUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    skills: Optional[List[str]] = None
    experience: Optional[List[dict]] = None
    projects: Optional[List[dict]] = None
    education: Optional[List[dict]] = None
    certifications: Optional[List[str]] = None
    is_default: Optional[bool] = None

class ResumeRead(ResumeBase):
    id: int
    user_id: int
    file_path: Optional[str] = None
    file_name: Optional[str] = None
    file_size: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ResumeUploadResponse(BaseModel):
    id: int
    title: str
    file_type: str
    file_name: Optional[str] = None
    file_size: Optional[int] = None
    skills: Optional[List[str]] = None
    experience: Optional[List[dict]] = None
    projects: Optional[List[dict]] = None
    education: Optional[List[dict]] = None
    certifications: Optional[List[str]] = None

    class Config:
        from_attributes = True

# ResumeVersion
class ResumeVersionRead(BaseModel):
    id: int
    resume_id: int
    job_id: Optional[int] = None
    version_num: int
    content: str
    original_content: Optional[str] = None
    original_skills: Optional[List[str]] = None
    tex_path: Optional[str] = None
    pdf_path: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ResumeVersionCreate(BaseModel):
    resume_id: int
    job_id: Optional[int] = None
    content: str

class ResumeGenerateRequest(BaseModel):
    resume_id: int
    job_id: Optional[int] = None

class TailorResumeRequest(BaseModel):
    resume_id: int
    job_id: int

class TailorResumeResponse(BaseModel):
    id: int
    resume_id: int
    job_id: int
    version_num: int
    content: str
    original_content: Optional[str] = None
    original_skills: Optional[List[str]] = None
    tex_path: Optional[str] = None
    pdf_path: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

# Application
class ApplicationBase(BaseModel):
    status: str = "preparing"
    applied_at: Optional[datetime] = None

class ApplicationCreate(BaseModel):
    job_id: int
    resume_id: Optional[int] = None

class ApplicationUpdate(BaseModel):
    status: Optional[str] = None
    applied_at: Optional[datetime] = None

class ApplicationRead(ApplicationBase):
    id: int
    user_id: int
    job_id: int
    resume_id: Optional[int] = None
    created_at: datetime
    job: Optional[JobRead] = None
    resume: Optional[ResumeRead] = None

    class Config:
        from_attributes = True

# Settings
class SettingsBase(BaseModel):
    key: str
    value: str

class SettingsCreate(SettingsBase):
    pass

class SettingsUpdate(BaseModel):
    value: str

class SettingsRead(SettingsBase):
    id: int
    user_id: int

    class Config:
        from_attributes = True

# AuditLog
class AuditLogRead(BaseModel):
    id: int
    user_id: Optional[int] = None
    action: str
    timestamp: datetime
    details: Optional[str] = None

    class Config:
        from_attributes = True

# ATS Engine
class ATSBreakdown(BaseModel):
    keyword_match: float
    skill_match: float
    experience_match: float
    education_match: float
    overall: float


class ATSResult(BaseModel):
    resume_id: int
    job_id: int
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    breakdown: ATSBreakdown
    reasons: List[str]
    missing_skills: List[str]
    suggestions: List[str]
    passed: bool
    threshold: float


class ATSCompareRequest(BaseModel):
    resume_id: int
    job_id: int
    threshold: float = 0.6


class ATSRankedResult(BaseModel):
    rank: int
    resume_id: int
    job_id: int
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    overall: float
    passed: bool
    missing_skills: List[str]


class ATSBatchCompareRequest(BaseModel):
    resume_id: int
    job_ids: List[int]
    threshold: float = 0.6


class ATSBatchResult(BaseModel):
    total_jobs: int
    passed_count: int
    rejected_count: int
    ranked_results: List[ATSRankedResult]
    rejected_jobs: List[ATSRankedResult]

class CoverLetterGenerateRequest(BaseModel):
    resume_id: int
    job_id: int

class CoverLetterRead(BaseModel):
    id: int
    resume_id: int
    job_id: Optional[int] = None
    version_num: int
    content: str
    tex_path: Optional[str] = None
    pdf_path: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

# Search Agent
class SourceInfo(BaseModel):
    name: str
    friendly_name: str
    enabled: bool = True

class SearchRequest(BaseModel):
    query: Optional[str] = None
    company_filter: Optional[str] = None
    location_filter: Optional[str] = None
    sources: Optional[List[str]] = None
    max_pages: Optional[int] = None
    max_jobs_per_source: Optional[int] = None

class SearchStartResponse(BaseModel):
    run_id: str
    sources: List[str]
    query: Optional[str] = None
    company_filter: Optional[str] = None
    location_filter: Optional[str] = None

class SearchProgress(BaseModel):
    run_id: str
    status: str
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
    errors: List[str] = []
    message: Optional[str] = None

class SearchEvent(BaseModel):
    type: str
    source: Optional[str] = None
    data: dict = {}
