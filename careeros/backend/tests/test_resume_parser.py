import pytest
from app.services.resume_parser import parse_resume, extract_skills, extract_experience, extract_education, extract_projects, extract_certifications


def test_extract_skills_basic():
    text = "I am a python developer with experience in java, javascript, and sql."
    skills = extract_skills(text)
    assert "python" in skills
    assert "java" in skills
    assert "javascript" in skills
    assert "sql" in skills


def test_extract_skills_case_insensitive():
    text = "Proficient in PYTHON and JavaScript."
    skills = extract_skills(text)
    assert "python" in skills
    assert "javascript" in skills


def test_extract_skills_no_duplicates():
    text = "python python python"
    skills = extract_skills(text)
    assert skills.count("python") == 1


def test_extract_experience_basic():
    text = """
    Experience
    2020 - Present: Software Engineer at TechCorp
    Developed web applications using python and fastapi.
    """
    exp = extract_experience(text)
    assert len(exp) > 0
    assert any("Software Engineer" in str(item.get("roles", [])) for item in exp)


def test_extract_education_basic():
    text = """
    Education
    Bachelor of Science in Computer Science at MIT
    """
    edu = extract_education(text)
    assert len(edu) > 0
    assert any("MIT" in str(item.get("institution", "")) for item in edu)


def test_extract_projects_basic():
    text = """
    Projects
    Built an e-commerce platform using react and node.js
    """
    projs = extract_projects(text)
    assert len(projs) > 0


def test_extract_certifications_basic():
    text = """
    Certifications
    AWS Certified Solutions Architect
    """
    certs = extract_certifications(text)
    assert len(certs) > 0


def test_parse_resume_unsupported_type():
    with pytest.raises(ValueError):
        parse_resume(b"", "txt")


def test_parse_resume_empty_pdf():
    result = parse_resume(b"", "pdf")
    assert result["content"] == ""
    assert result["skills"] == []
