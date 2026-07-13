from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from typing import List
from ..database import get_db
from ..schemas import ApplicationCreate, ApplicationUpdate, ApplicationRead
from ..models import Application as ApplicationModel, Job as JobModel, Resume as ResumeModel
from ..services import generate_tailored_resume, generate_cover_letter, score_job
from ..utils.logging import logger

router = APIRouter(prefix="/applications", tags=["applications"])


@router.post("/prepare", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def prepare_application(payload: ApplicationCreate, db: Session = Depends(get_db)):
    job = db.query(JobModel).filter(JobModel.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    resume = None
    if payload.resume_id:
        resume = db.query(ResumeModel).filter(ResumeModel.id == payload.resume_id).first()
        if not resume:
            raise HTTPException(status_code=404, detail="Resume not found")

    resume_text = resume.content_text if resume else ""
    scores = score_job(resume_text, resume.extracted_skills.split(",") if resume and resume.extracted_skills else [], job.description or job.requirements or "")
    for field, value in scores.items():
        setattr(job, field, value)
    job.status = "ready"

    tailored_resume = generate_tailored_resume(resume_text, job.description or job.requirements or "")
    cover_letter = generate_cover_letter(resume_text, job.description or job.requirements or "", job.company.name if job.company else "")

    import os
    os.makedirs("generated", exist_ok=True)
    res_path = f"generated/resume_{payload.job_id}.txt"
    cov_path = f"generated/cover_{payload.job_id}.txt"
    with open(res_path, "w", encoding="utf-8") as f:
        f.write(tailored_resume)
    with open(cov_path, "w", encoding="utf-8") as f:
        f.write(cover_letter)

    application = ApplicationModel(
        user_id=1,
        job_id=payload.job_id,
        resume_id=payload.resume_id,
        status="ready",
        tailored_resume_path=f"/{res_path}",
        cover_letter_path=f"/{cov_path}",
        cover_letter_text=cover_letter,
    )
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


@router.get("/", response_model=List[ApplicationRead])
def list_applications(db: Session = Depends(get_db)):
    return db.query(ApplicationModel).filter(ApplicationModel.user_id == 1).order_by(ApplicationModel.created_at.desc()).all()


@router.get("/{application_id}", response_model=ApplicationRead)
def get_application(application_id: int, db: Session = Depends(get_db)):
    app = db.query(ApplicationModel).filter(ApplicationModel.id == application_id, ApplicationModel.user_id == 1).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


@router.patch("/{application_id}", response_model=ApplicationRead)
def update_application(application_id: int, payload: ApplicationUpdate, db: Session = Depends(get_db)):
    app = db.query(ApplicationModel).filter(ApplicationModel.id == application_id, ApplicationModel.user_id == 1).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    for field, value in payload.dict(exclude_unset=True).items():
        setattr(app, field, value)
    db.commit()
    db.refresh(app)
    return app


@router.post("/{application_id}/submit", response_model=ApplicationRead)
def submit_application(application_id: int, db: Session = Depends(get_db)):
    app = db.query(ApplicationModel).filter(ApplicationModel.id == application_id, ApplicationModel.user_id == 1).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    app.status = "submitted"
    app.applied_at = func.now()
    db.commit()
    db.refresh(app)
    return app


@router.post("/{application_id}/requeue", response_model=ApplicationRead)
def requeue_application(application_id: int, db: Session = Depends(get_db)):
    """Reset a failed/dead-lettered application back into the queue for retry."""
    from ..models import ApplicationStatus

    app = db.query(ApplicationModel).filter(ApplicationModel.id == application_id, ApplicationModel.user_id == 1).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    app.status = ApplicationStatus.ready
    app.retry_count = 0
    app.last_error = None
    app.review_required = False
    app.captcha_detected = False
    app.automation_status = None
    db.commit()
    db.refresh(app)
    return app
