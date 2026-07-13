import pytest
import os
from unittest.mock import patch, MagicMock
from pathlib import Path
from app.services.resume_tailor import (
    _enhance_skills,
    _enhance_summary,
    _reorder_skills,
    _keyword_already_in_resume,
    _get_resume_text,
    TailoringError,
    generate_tailored_version,
)
from app.db.models import Resume, User, ResumeVersion, Job
from datetime import datetime


class FakeUser:
    id = 1
    email = "test@example.com"
    full_name = "John Doe"
    is_active = True


class FakeResume:
    id = 1
    user_id = 1
    title = "Test Resume"
    content = "Experienced developer with Python and FastAPI skills."
    skills = ["python", "fastapi", "sql"]
    experience = [
        {
            "roles": ["Software Engineer"],
            "company": "TechCorp",
            "periods": ["2020 - Present"],
            "descriptions": ["Built web applications using python and fastapi."]
        }
    ]
    education = [
        {
            "fields": ["B.Sc Computer Science"],
            "institution": "MIT",
            "notes": []
        }
    ]
    projects = [
        {
            "descriptions": ["Built an e-commerce platform using react and node.js"]
        }
    ]
    certifications = ["AWS Certified Solutions Architect"]
    user = FakeUser()


def test_keyword_already_in_resume():
    resume = FakeResume()
    assert _keyword_already_in_resume("python", resume.content) is True
    assert _keyword_already_in_resume("java", resume.content) is False


def test_get_resume_text():
    resume = FakeResume()
    text = _get_resume_text(resume)
    assert "python" in text.lower()
    assert "fastapi" in text.lower()


def test_enhance_skills_no_fabrication():
    resume = FakeResume()
    job_keywords = ["python", "fastapi", "sql", "java", "docker"]

    enhanced = _enhance_skills(resume, job_keywords)

    assert "python" in enhanced
    assert "fastapi" in enhanced
    assert "sql" in enhanced
    assert "java" not in enhanced
    assert "docker" not in enhanced


def test_enhance_skills_adds_existing_keywords():
    resume = FakeResume()
    resume.content = "Built applications using Docker containers."
    job_keywords = ["docker"]

    enhanced = _enhance_skills(resume, job_keywords)

    assert "docker" in enhanced


def test_enhance_summary_no_fabrication():
    resume = FakeResume()
    resume.content = "Experienced developer."
    resume.experience = [{"descriptions": ["Used Kubernetes for deployment."]}]
    job_keywords = ["kubernetes"]

    enhanced = _enhance_summary(resume, job_keywords)

    assert "kubernetes" in enhanced.lower()
    assert len(enhanced) > len("Experienced developer.")


def test_enhance_summary_unchanged_when_no_match():
    resume = FakeResume()
    resume.content = "Experienced developer."
    job_keywords = ["blockchain", "web3", "nft"]

    enhanced = _enhance_summary(resume, job_keywords)

    assert enhanced == "Experienced developer."


def test_reorder_skills():
    skills = ["python", "fastapi", "sql", "react", "node.js"]
    job_keywords = ["react", "node.js", "fastapi"]

    reordered = _reorder_skills(skills, job_keywords)

    assert reordered[0] == "fastapi"
    assert "react" in reordered[:3]
    assert "node.js" in reordered[:3]
    assert reordered[3] == "python"
    assert reordered[4] == "sql"


@pytest.mark.asyncio
@patch("app.services.resume_tailor.subprocess.run")
async def test_generate_tailored_version_success(mock_run, db):
    def mock_subprocess_run(cmd, **kwargs):
        tmpdir = None
        tex_path = None
        for i, arg in enumerate(cmd):
            if arg == "-output-directory" and i + 1 < len(cmd):
                tmpdir = cmd[i + 1]
            if isinstance(arg, str) and arg.endswith(".tex"):
                tex_path = arg
        if tmpdir and tex_path:
            pdf_name = f"{Path(tex_path).stem}.pdf"
            Path(tmpdir, pdf_name).write_bytes(b"%PDF-1.4\nfake")
        return MagicMock(returncode=0, stdout="", stderr="")

    mock_run.side_effect = mock_subprocess_run

    from app.services.resume_tailor import generate_tailored_version
    from app.db.models import User, Job, Company

    user = User(id=1, email="test@example.com", full_name="John Doe", is_active=True, hashed_password="test")
    db.add(user)
    await db.commit()
    await db.refresh(user)

    company = Company(id=1, name="TestCorp")
    db.add(company)
    await db.commit()
    await db.refresh(company)

    job = Job(id=1, title="Senior Developer", company_id=1, description="Looking for python expert with docker and kubernetes")
    db.add(job)
    await db.commit()
    await db.refresh(job)

    resume = Resume(
        user_id=1,
        title="Test Resume",
        file_type="pdf",
        content="Experienced developer with Python and FastAPI skills.",
        skills=["python", "fastapi", "sql"],
        experience=[
            {
                "roles": ["Software Engineer"],
                "company": "TechCorp",
                "periods": ["2020 - Present"],
                "descriptions": ["Built web applications using python and fastapi.", "Deployed with Docker."]
            }
        ],
        education=[],
        projects=[],
        certifications=[],
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)

    resume_id = resume.id
    version = await generate_tailored_version(db, resume, 1)

    assert version.resume_id == resume_id
    assert version.job_id == 1
    assert version.version_num == 1
    assert version.original_content == "Experienced developer with Python and FastAPI skills."
    assert "docker" in version.content.lower() or "docker" in (version.original_skills or [])
    assert version.tex_path is not None
    assert version.pdf_path is not None


@pytest.mark.asyncio
@patch("app.services.resume_tailor.subprocess.run")
async def test_generate_tailored_version_job_not_found(mock_run, db):
    from app.services.resume_tailor import generate_tailored_version
    from app.db.models import User

    user = User(id=1, email="test@example.com", full_name="John Doe", is_active=True, hashed_password="test")
    db.add(user)
    await db.commit()
    await db.refresh(user)

    resume = Resume(
        user_id=1,
        title="Test Resume",
        file_type="pdf",
        content="Test content",
        skills=["python"],
        experience=[],
        education=[],
        projects=[],
        certifications=[],
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)

    with pytest.raises(TailoringError):
        await generate_tailored_version(db, resume, 999)
