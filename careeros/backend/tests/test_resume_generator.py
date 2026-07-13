import pytest
import os
import tempfile
from unittest.mock import patch, MagicMock
from pathlib import Path
from app.services.resume_generator import build_latex_template, escape_latex, ResumeCompilationError, generate_resume_version
from app.db.models import Resume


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


def test_escape_latex_basic():
    assert escape_latex("hello & world") == "hello \\& world"
    assert escape_latex("100% done") == "100\\% done"
    assert escape_latex("price $5") == "price \\$5"
    assert escape_latex("path\\to\\file") == "path\\textbackslash{}to\\textbackslash{}file"


def test_escape_latex_empty():
    assert escape_latex("") == ""


def test_build_latex_template_contains_sections():
    resume = FakeResume()
    template = build_latex_template(resume)
    assert "\\section{Summary}" in template
    assert "\\section{Experience}" in template
    assert "\\section{Education}" in template
    assert "\\section{Skills}" in template
    assert "\\section{Projects}" in template
    assert "John Doe" in template
    assert "Test Resume" in template
    assert "python" in template
    assert "Software Engineer" in template
    assert "TechCorp" in template
    assert "MIT" in template
    assert "e-commerce platform" in template


def test_build_latex_template_with_job():
    resume = FakeResume()
    
    class FakeJob:
        id = 1
        title = "Senior Developer"
        description = "Looking for python expert"
    
    job = FakeJob()
    template = build_latex_template(resume, job)
    assert "\\section{Summary}" in template


@patch("app.services.resume_generator.subprocess.run")
@pytest.mark.asyncio
async def test_generate_resume_version_compile_success(mock_run, db):
    def fake_subprocess_run(cmd, **kwargs):
        output_dir = None
        for i, arg in enumerate(cmd):
            if arg == "-output-directory" and i + 1 < len(cmd):
                output_dir = cmd[i + 1]
                break
        if output_dir:
            pdf_name = Path(cmd[-1]).name.replace(".tex", ".pdf")
            Path(output_dir, pdf_name).write_bytes(b"%PDF-1.4 fake pdf")
        return MagicMock(returncode=0, stdout="", stderr="")
    
    mock_run.side_effect = fake_subprocess_run
    
    resume = Resume(
        user_id=1,
        title="Test Resume",
        file_type="pdf",
        content="Test content",
        skills=["python", "fastapi"],
        experience=[],
        education=[],
        projects=[],
        certifications=[],
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)
    
    version = await generate_resume_version(db, resume)
    
    assert version.version_num == 1
    assert version.content == "Test content"
    assert version.tex_path is not None
    assert version.pdf_path is not None
    assert Path(version.tex_path).exists()
    assert Path(version.pdf_path).exists()
    
    with open(version.tex_path, "r", encoding="utf-8") as f:
        tex = f.read()
    assert "\\documentclass" in tex
    assert "Test content" in tex


@patch("app.services.resume_generator.subprocess.run")
@pytest.mark.asyncio
async def test_generate_resume_version_compile_failure(mock_run, db):
    mock_run.side_effect = FileNotFoundError("pdflatex not found")
    
    resume = Resume(
        user_id=1,
        title="Test Resume",
        file_type="pdf",
        content="Test content",
        skills=[],
        experience=[],
        education=[],
        projects=[],
        certifications=[],
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)
    
    with pytest.raises(ResumeCompilationError):
        await generate_resume_version(db, resume)


def test_pdf_validation(tmp_path):
    minimal_pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF"
    pdf_file = tmp_path / "test.pdf"
    pdf_file.write_bytes(minimal_pdf)
    
    with open(pdf_file, "rb") as f:
        header = f.read(5)
    assert header == b"%PDF-"
    assert pdf_file.stat().st_size > 0
