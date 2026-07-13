from fastapi import APIRouter, Depends, HTTPException, status, File, UploadFile, Form
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from datetime import datetime

from ..db.session import get_db
from sqlalchemy.orm import joinedload
from ..schemas.schemas import (
    Token, LoginPayload, UserRead, UserCreate,
    ResumeRead, ResumeCreate, ResumeUpdate, ResumeVersionRead, ResumeUploadResponse,
    ResumeVersionCreate, ResumeGenerateRequest, TailorResumeRequest, TailorResumeResponse,
    JobRead, JobCreate, JobUpdate,
    ApplicationRead, ApplicationCreate, ApplicationUpdate,
    CompanyRead, CompanyCreate,
    SettingsRead, SettingsCreate, SettingsUpdate,
    AuditLogRead,
    ATSCompareRequest, ATSBatchCompareRequest, ATSResult, ATSBatchResult, ATSBreakdown, ATSRankedResult,
    CoverLetterGenerateRequest, CoverLetterRead
)
from ..core.security import get_password_hash, create_access_token, verify_password
from ..core.logging import logger
from ..db.models import User, Resume, ResumeVersion, Job, Application, Company, Settings, AuditLog, CoverLetter
from ..services.resume_parser import parse_resume
from ..services.resume_generator import generate_resume_version
from ..services.resume_tailor import generate_tailored_version, TailoringError
from ..services.cover_letter_generator import generate_cover_letter, CoverLetterCompilationError
from ..services.ats_engine import (
    compute_keyword_match, compute_skill_match, compute_experience_match,
    compute_education_match, compute_overall_match, generate_missing_skills,
    generate_suggestions, generate_reasons, evaluate_job, rank_jobs
)
from ..core.uploads import save_upload_file
from sqlalchemy.future import select

router = APIRouter()

# --- AUTH ENDPOINTS ---
@router.post("/auth/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Registering user with email: {payload.email}")
    result = await db.execute(select(User).filter(User.email == payload.email))
    existing = result.scalars().first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        full_name=payload.full_name,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

@router.post("/auth/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    logger.info(f"Logging in user: {form_data.username}")
    result = await db.execute(select(User).filter(User.email == form_data.username))
    user = result.scalars().first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token({"sub": user.email, "user_id": user.id})
    return {"access_token": token, "token_type": "bearer"}

# --- RESUME ENDPOINTS ---
@router.get("/resumes", response_model=List[ResumeRead])
async def list_resumes(db: AsyncSession = Depends(get_db)):
    logger.info("Listing resumes")
    result = await db.execute(select(Resume).order_by(Resume.created_at.desc()))
    return result.scalars().all()

@router.post("/resumes", response_model=ResumeRead, status_code=status.HTTP_201_CREATED)
async def create_resume(payload: ResumeCreate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Creating resume: {payload.title}")
    resume = Resume(**payload.model_dump())
    db.add(resume)
    await db.commit()
    await db.refresh(resume)
    return resume

@router.get("/resumes/{resume_id}", response_model=ResumeRead)
async def get_resume(resume_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Getting resume: {resume_id}")
    result = await db.execute(select(Resume).filter(Resume.id == resume_id))
    resume = result.scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume

@router.patch("/resumes/{resume_id}", response_model=ResumeRead)
async def update_resume(resume_id: int, payload: ResumeUpdate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Updating resume: {resume_id}")
    result = await db.execute(select(Resume).filter(Resume.id == resume_id))
    resume = result.scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(resume, field, value)
    await db.commit()
    await db.refresh(resume)
    return resume

@router.delete("/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(resume_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Deleting resume: {resume_id}")
    result = await db.execute(select(Resume).filter(Resume.id == resume_id))
    resume = result.scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    await db.delete(resume)
    await db.commit()
    return

@router.post("/resumes/upload", response_model=ResumeUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    title: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    logger.info(f"Uploading resume: {title}")
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    ext = file.filename.split(".")[-1].lower()
    if ext not in ("pdf", "docx", "doc"):
        raise HTTPException(status_code=400, detail="Unsupported file type. Use PDF or DOCX.")
    content_bytes = await file.read()
    file_path = save_upload_file(content_bytes, file.filename, ext)
    parsed = parse_resume(content_bytes, ext)
    resume = Resume(
        title=title,
        file_path=file_path,
        file_type=ext,
        file_name=file.filename,
        file_size=len(content_bytes),
        content=parsed.get("content"),
        skills=parsed.get("skills"),
        experience=parsed.get("experience"),
        projects=parsed.get("projects"),
        education=parsed.get("education"),
        certifications=parsed.get("certifications"),
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)
    version = ResumeVersion(
        resume_id=resume.id,
        version_num=1,
        content=resume.content or "",
    )
    db.add(version)
    await db.commit()
    return resume

@router.get("/resumes/{resume_id}/versions", response_model=List[ResumeVersionRead])
async def list_resume_versions(resume_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Listing resume versions for resume: {resume_id}")
    result = await db.execute(select(ResumeVersion).filter(ResumeVersion.resume_id == resume_id).order_by(ResumeVersion.version_num.desc()))
    return result.scalars().all()

@router.post("/resumes/generate", response_model=ResumeVersionRead, status_code=status.HTTP_201_CREATED)
async def generate_resume(payload: ResumeGenerateRequest, db: AsyncSession = Depends(get_db)):
    logger.info(f"Generating resume version for resume: {payload.resume_id}, job: {payload.job_id}")
    result = await db.execute(select(Resume).filter(Resume.id == payload.resume_id))
    resume = result.scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    version = await generate_resume_version(db, resume, payload.job_id)
    return version

@router.get("/resumes/versions/{version_id}/download/pdf")
async def download_resume_pdf(version_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Downloading PDF for version: {version_id}")
    result = await db.execute(select(ResumeVersion).filter(ResumeVersion.id == version_id))
    version = result.scalars().first()
    if not version or not version.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    from fastapi.responses import FileResponse
    return FileResponse(version.pdf_path, filename=f"resume_v{version.version_num}.pdf", media_type="application/pdf")

@router.get("/resumes/versions/{version_id}/download/tex")
async def download_resume_tex(version_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Downloading TEX for version: {version_id}")
    result = await db.execute(select(ResumeVersion).filter(ResumeVersion.id == version_id))
    version = result.scalars().first()
    if not version or not version.tex_path:
        raise HTTPException(status_code=404, detail="TEX not found")
    from fastapi.responses import FileResponse
    return FileResponse(version.tex_path, filename=f"resume_v{version.version_num}.tex", media_type="application/x-tex")

@router.get("/resumes/versions/{version_id}/preview")
async def preview_resume(version_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Previewing version: {version_id}")
    result = await db.execute(select(ResumeVersion).filter(ResumeVersion.id == version_id))
    version = result.scalars().first()
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    return {"content": version.content, "tex_path": version.tex_path, "pdf_path": version.pdf_path, "version_num": version.version_num}

@router.post("/resumes/tailor", response_model=TailorResumeResponse, status_code=status.HTTP_201_CREATED)
async def tailor_resume(payload: TailorResumeRequest, db: AsyncSession = Depends(get_db)):
    logger.info(f"Tailoring resume: {payload.resume_id} for job: {payload.job_id}")
    result = await db.execute(select(Resume).filter(Resume.id == payload.resume_id))
    resume = result.scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    try:
        version = await generate_tailored_version(db, resume, payload.job_id)
    except TailoringError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return version

# --- COVER LETTER ENDPOINTS ---
@router.get("/cover-letters", response_model=List[CoverLetterRead])
async def list_cover_letters(db: AsyncSession = Depends(get_db)):
    logger.info("Listing cover letters")
    result = await db.execute(select(CoverLetter).order_by(CoverLetter.created_at.desc()))
    return result.scalars().all()

@router.post("/cover-letters/generate", response_model=CoverLetterRead, status_code=status.HTTP_201_CREATED)
async def generate_cover_letter_endpoint(payload: CoverLetterGenerateRequest, db: AsyncSession = Depends(get_db)):
    logger.info(f"Generating cover letter for resume: {payload.resume_id}, job: {payload.job_id}")
    result = await db.execute(select(Resume).filter(Resume.id == payload.resume_id))
    resume = result.scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    try:
        cover_letter = await generate_cover_letter(db, resume, payload.job_id)
    except CoverLetterCompilationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return cover_letter

@router.get("/cover-letters/{cover_letter_id}/download/pdf")
async def download_cover_letter_pdf(cover_letter_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Downloading PDF for cover letter: {cover_letter_id}")
    result = await db.execute(select(CoverLetter).filter(CoverLetter.id == cover_letter_id))
    cover_letter = result.scalars().first()
    if not cover_letter or not cover_letter.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    from fastapi.responses import FileResponse
    return FileResponse(cover_letter.pdf_path, filename=f"cover_letter_v{cover_letter.version_num}.pdf", media_type="application/pdf")

@router.get("/cover-letters/{cover_letter_id}/download/tex")
async def download_cover_letter_tex(cover_letter_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Downloading TEX for cover letter: {cover_letter_id}")
    result = await db.execute(select(CoverLetter).filter(CoverLetter.id == cover_letter_id))
    cover_letter = result.scalars().first()
    if not cover_letter or not cover_letter.tex_path:
        raise HTTPException(status_code=404, detail="TEX not found")
    from fastapi.responses import FileResponse
    return FileResponse(cover_letter.tex_path, filename=f"cover_letter_v{cover_letter.version_num}.tex", media_type="application/x-tex")

@router.get("/cover-letters/{cover_letter_id}/preview")
async def preview_cover_letter(cover_letter_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Previewing cover letter: {cover_letter_id}")
    result = await db.execute(select(CoverLetter).filter(CoverLetter.id == cover_letter_id))
    cover_letter = result.scalars().first()
    if not cover_letter:
        raise HTTPException(status_code=404, detail="Cover letter not found")
    return {"content": cover_letter.content, "tex_path": cover_letter.tex_path, "pdf_path": cover_letter.pdf_path, "version_num": cover_letter.version_num}

# --- MOCK DATA ---
MOCK_USER = {"id": 1, "email": "candidate@careeros.com", "full_name": "John Doe", "is_active": True}
MOCK_COMPANY = {"id": 1, "name": "Google", "website": "https://google.com"}
MOCK_JOB = {"id": 1, "title": "Software Engineer", "company_id": 1, "location": "Remote", "description": "Python, FastAPI", "url": "https://jobs.google.com/1", "status": "discovered", "company": MOCK_COMPANY}
MOCK_RESUME = {"id": 1, "user_id": 1, "title": "Main Tech Resume", "file_path": "/uploads/resume.pdf", "file_type": "pdf", "content": "Experienced Developer", "is_default": True}
MOCK_APPLICATION = {"id": 1, "user_id": 1, "job_id": 1, "resume_id": 1, "status": "preparing", "applied_at": None, "created_at": datetime.utcnow(), "job": MOCK_JOB, "resume": MOCK_RESUME}
MOCK_SETTING = {"id": 1, "user_id": 1, "key": "theme", "value": "dark"}
MOCK_AUDIT_LOG = {"id": 1, "user_id": 1, "action": "user_logged_in", "timestamp": datetime.utcnow(), "details": "IP: 127.0.0.1"}

# --- JOBS ENDPOINTS ---
@router.get("/jobs", response_model=List[JobRead])
async def list_jobs(
    db: AsyncSession = Depends(get_db),
    company: Optional[str] = None,
    location: Optional[str] = None,
    source: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
):
    logger.info(f"Listing jobs (company={company}, location={location}, source={source})")
    stmt = select(Job).options(joinedload(Job.company))
    if company:
        stmt = stmt.join(Job.company).filter(Company.name.ilike(f"%{company}%"))
    if location:
        stmt = stmt.filter(Job.location.ilike(f"%{location}%"))
    if source:
        stmt = stmt.filter(Job.source == source)
    stmt = stmt.order_by(Job.posted_at.desc().nullslast(), Job.id.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()

@router.post("/jobs", response_model=JobRead, status_code=status.HTTP_201_CREATED)
async def create_job(payload: JobCreate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Creating job: {payload.title}")
    result = await db.execute(select(Company).filter(Company.name == payload.company_name))
    company = result.scalars().first()
    if not company:
        company = Company(name=payload.company_name)
        db.add(company)
        await db.commit()
        await db.refresh(company)
    job = Job(
        title=payload.title,
        company_id=company.id,
        location=payload.location,
        description=payload.description,
        url=payload.url,
        status=payload.status,
        source=payload.source,
        source_id=payload.source_id,
        salary_min=payload.salary_min,
        salary_max=payload.salary_max,
        salary_currency=payload.salary_currency,
        experience=payload.experience,
        skills=payload.skills,
        posted_at=payload.posted_at,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job

@router.get("/jobs/{job_id}", response_model=JobRead)
async def get_job(job_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Getting job: {job_id}")
    result = await db.execute(select(Job).options(joinedload(Job.company)).filter(Job.id == job_id))
    job = result.scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@router.patch("/jobs/{job_id}", response_model=JobRead)
async def update_job(job_id: int, payload: JobUpdate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Updating job: {job_id}")
    result = await db.execute(select(Job).filter(Job.id == job_id))
    job = result.scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(job, field, value)
    await db.commit()
    await db.refresh(job)
    return job

@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Deleting job: {job_id}")
    result = await db.execute(select(Job).filter(Job.id == job_id))
    job = result.scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    await db.delete(job)
    await db.commit()
    return

# --- APPLICATION ENDPOINTS ---
@router.get("/applications", response_model=List[ApplicationRead])
async def list_applications(db: AsyncSession = Depends(get_db)):
    logger.info("Listing applications")
    return [MOCK_APPLICATION]

@router.post("/applications", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
async def create_application(payload: ApplicationCreate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Creating application for job: {payload.job_id}")
    return MOCK_APPLICATION

@router.patch("/applications/{application_id}", response_model=ApplicationRead)
async def update_application(application_id: int, payload: ApplicationUpdate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Updating application: {application_id}")
    return MOCK_APPLICATION

@router.get("/applications/{application_id}", response_model=ApplicationRead)
async def get_application(application_id: int, db: AsyncSession = Depends(get_db)):
    logger.info(f"Getting application: {application_id}")
    return MOCK_APPLICATION

# --- COMPANIES ENDPOINTS ---
@router.get("/companies", response_model=List[CompanyRead])
async def list_companies(db: AsyncSession = Depends(get_db), search: Optional[str] = None):
    logger.info("Listing companies")
    stmt = select(Company)
    if search:
        stmt = stmt.filter(Company.name.ilike(f"%{search}%"))
    stmt = stmt.order_by(Company.name.asc())
    result = await db.execute(stmt)
    return result.scalars().all()

@router.post("/companies", response_model=CompanyRead, status_code=status.HTTP_201_CREATED)
async def create_company(payload: CompanyCreate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Creating company: {payload.name}")
    result = await db.execute(select(Company).filter(Company.name == payload.name))
    existing = result.scalars().first()
    if existing:
        return existing
    company = Company(name=payload.name, website=payload.website, mission=payload.mission)
    db.add(company)
    await db.commit()
    await db.refresh(company)
    return company

# --- SETTINGS ENDPOINTS ---
@router.get("/settings", response_model=List[SettingsRead])
async def list_settings(db: AsyncSession = Depends(get_db)):
    logger.info("Listing settings")
    return [MOCK_SETTING]

@router.patch("/settings/{setting_id}", response_model=SettingsRead)
async def update_setting(setting_id: int, payload: SettingsUpdate, db: AsyncSession = Depends(get_db)):
    logger.info(f"Updating setting: {setting_id}")
    return MOCK_SETTING

# --- AUDIT LOG ENDPOINTS ---
@router.get("/audit-logs", response_model=List[AuditLogRead])
async def list_audit_logs(db: AsyncSession = Depends(get_db)):
    logger.info("Listing audit logs")
    return [MOCK_AUDIT_LOG]

# --- ATS ENDPOINTS ---
@router.post("/ats/compare", response_model=ATSResult)
async def compare_resume_to_job(payload: ATSCompareRequest, db: AsyncSession = Depends(get_db)):
    logger.info(f"ATS compare resume={payload.resume_id} job={payload.job_id}")
    result = await db.execute(select(Resume).filter(Resume.id == payload.resume_id))
    resume = result.scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    result = await db.execute(select(Job).filter(Job.id == payload.job_id))
    job = result.scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    resume_text = resume.content or ""
    job_text = job.description or ""
    keyword_match = compute_keyword_match(resume_text, job_text)
    skill_match = compute_skill_match(resume.skills, job_text)
    experience_match = compute_experience_match(resume.experience, job_text)
    education_match = compute_education_match(resume.education, job_text)
    overall = compute_overall_match(keyword_match, skill_match, experience_match, education_match)
    passed = evaluate_job(overall, payload.threshold)
    missing_skills = generate_missing_skills(resume.skills, job_text)
    reasons = generate_reasons(keyword_match, skill_match, experience_match, education_match, overall)
    suggestions = generate_suggestions(keyword_match, skill_match, experience_match, education_match, missing_skills, job.title)
    company_name = None
    if job.company_id:
        cresult = await db.execute(select(Company).filter(Company.id == job.company_id))
        company = cresult.scalars().first()
        if company:
            company_name = company.name
    return {
        "resume_id": resume.id,
        "job_id": job.id,
        "job_title": job.title,
        "company_name": company_name,
        "breakdown": {
            "keyword_match": keyword_match,
            "skill_match": skill_match,
            "experience_match": experience_match,
            "education_match": education_match,
            "overall": overall,
        },
        "reasons": reasons,
        "missing_skills": missing_skills,
        "suggestions": suggestions,
        "passed": passed,
        "threshold": payload.threshold,
    }


@router.post("/ats/compare/batch", response_model=ATSBatchResult)
async def batch_compare_resumes(payload: ATSBatchCompareRequest, db: AsyncSession = Depends(get_db)):
    logger.info(f"ATS batch compare resume={payload.resume_id} jobs={payload.job_ids}")
    result = await db.execute(select(Resume).filter(Resume.id == payload.resume_id))
    resume = result.scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    if not payload.job_ids:
        return {"total_jobs": 0, "passed_count": 0, "rejected_count": 0, "ranked_results": [], "rejected_jobs": []}
    result = await db.execute(select(Job).filter(Job.id.in_(payload.job_ids)))
    jobs = result.scalars().all()
    job_map = {j.id: j for j in jobs}
    resume_text = resume.content or ""
    comparisons = []
    for job_id in payload.job_ids:
        job = job_map.get(job_id)
        if not job:
            continue
        job_text = job.description or ""
        keyword_match = compute_keyword_match(resume_text, job_text)
        skill_match = compute_skill_match(resume.skills, job_text)
        experience_match = compute_experience_match(resume.experience, job_text)
        education_match = compute_education_match(resume.education, job_text)
        overall = compute_overall_match(keyword_match, skill_match, experience_match, education_match)
        passed = evaluate_job(overall, payload.threshold)
        missing_skills = generate_missing_skills(resume.skills, job_text)
        company_name = None
        if job.company_id:
            cresult = await db.execute(select(Company).filter(Company.id == job.company_id))
            company = cresult.scalars().first()
            if company:
                company_name = company.name
        comparisons.append({
            "resume_id": resume.id,
            "job_id": job.id,
            "job_title": job.title,
            "company_name": company_name,
            "overall": overall,
            "passed": passed,
            "missing_skills": missing_skills,
        })
    ranked = rank_jobs(comparisons)
    passed_results = [r for r in ranked if r["passed"]]
    rejected_results = [r for r in ranked if not r["passed"]]
    ranked_output = [
        {
            "rank": idx + 1,
            "resume_id": r["resume_id"],
            "job_id": r["job_id"],
            "job_title": r["job_title"],
            "company_name": r["company_name"],
            "overall": r["overall"],
            "passed": r["passed"],
            "missing_skills": r["missing_skills"],
        }
        for idx, r in enumerate(ranked)
    ]
    return {
        "total_jobs": len(comparisons),
        "passed_count": len(passed_results),
        "rejected_count": len(rejected_results),
        "ranked_results": ranked_output,
        "rejected_jobs": [
            {
                "rank": idx + 1,
                "resume_id": r["resume_id"],
                "job_id": r["job_id"],
                "job_title": r["job_title"],
                "company_name": r["company_name"],
                "overall": r["overall"],
                "passed": r["passed"],
                "missing_skills": r["missing_skills"],
            }
            for idx, r in enumerate(rejected_results)
        ],
    }
