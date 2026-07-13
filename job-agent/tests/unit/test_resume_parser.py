"""Tests for resume parsing and skill extraction."""
from __future__ import annotations

import pytest

from jobagent.ai.resume_parser import (
    UnsupportedResumeFormat,
    parse_resume,
)
from jobagent.core.skills import extract_skills, keyword_set, tokenize

SAMPLE = """Ada Lovelace
Senior Backend Engineer
ada@example.com | +1 (555) 123-4567 | London, UK

Summary
Backend engineer with 7 years of experience building scalable APIs in Python.

Skills
Python, FastAPI, PostgreSQL, Docker, Kubernetes, AWS, React, SQL

Experience
Acme Corp - Senior Engineer - built microservices with FastAPI and Postgres.
Globex - Engineer - developed REST APIs and CI/CD pipelines.

Education
BSc Computer Science, University of London

Projects
Job Agent - an autonomous application platform using Playwright and LLMs.
"""


def test_extract_skills_canonical_and_aliases():
    skills = extract_skills("I use py, JS, k8s, postgres and react.js daily")
    assert "python" in skills
    assert "javascript" in skills
    assert "kubernetes" in skills
    assert "postgresql" in skills
    assert "react" in skills


def test_tokenize_removes_stopwords():
    toks = tokenize("We are building the best APIs with Python")
    assert "the" not in toks
    assert "are" not in toks
    assert "python" in toks


def test_keyword_set_frequency_order():
    kws = keyword_set("python python fastapi python fastapi docker")
    assert kws[0] == "python"
    assert "fastapi" in kws


def test_parse_plaintext_resume():
    p = parse_resume(SAMPLE.encode("utf-8"), "ada.txt")
    assert p.full_name == "Ada Lovelace"
    assert p.email == "ada@example.com"
    assert p.phone is not None and any(c.isdigit() for c in p.phone)
    assert "python" in p.skills
    assert "fastapi" in p.skills
    assert p.years_experience == 7.0
    assert "Backend engineer" in p.summary
    assert any("Acme" in e["text"] for e in p.experience)
    assert any("Computer Science" in e["text"] for e in p.education)
    assert any("Playwright" in pr["text"] for pr in p.projects)
    assert p.headline == "Senior Backend Engineer"


def test_unsupported_format_raises():
    with pytest.raises(UnsupportedResumeFormat):
        parse_resume(b"data", "resume.rtf")


def test_parse_real_docx():
    docx = pytest.importorskip("docx")
    import io

    doc = docx.Document()
    for line in SAMPLE.splitlines():
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    p = parse_resume(buf.getvalue(), "ada.docx")
    assert "python" in p.skills
    assert p.email == "ada@example.com"


def test_parse_real_pdf():
    # Build a minimal but valid PDF with extractable text using pypdf + reportlab
    # if available; otherwise skip (reportlab is not a core dependency).
    reportlab = pytest.importorskip("reportlab")
    import io

    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 800
    for line in SAMPLE.splitlines():
        c.drawString(50, y, line)
        y -= 15
    c.save()
    p = parse_resume(buf.getvalue(), "ada.pdf")
    assert "python" in p.skills
