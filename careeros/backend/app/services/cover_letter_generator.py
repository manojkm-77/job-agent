import os
import subprocess
import tempfile
import uuid
import shutil
from pathlib import Path
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from ..db.models import Resume, Job, Company, CoverLetter
from ..services.ats_engine import extract_keywords
from ..services.resume_generator import escape_latex

COVER_LETTER_OUTPUT_DIR = Path("generated_cover_letters")
COVER_LETTER_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class CoverLetterCompilationError(Exception):
    pass


def _select_relevant_skills(resume: Resume, job_keywords: List[str], max_skills: int = 6) -> List[str]:
    if not resume.skills:
        return []
    job_kw_set = set(kw.lower() for kw in job_keywords)
    matched = [s for s in resume.skills if s.lower() in job_kw_set]
    unmatched = [s for s in resume.skills if s.lower() not in job_kw_set]
    return (matched + unmatched)[:max_skills]


def _select_relevant_projects(resume: Resume, job_keywords: List[str], max_projects: int = 2) -> List[dict]:
    if not resume.projects:
        return []
    job_kw_set = set(kw.lower() for kw in job_keywords)
    scored = []
    for proj in resume.projects:
        desc = " ".join(proj.get("descriptions", [])).lower()
        name = proj.get("name", "").lower()
        score = sum(1 for kw in job_kw_set if kw in desc or kw in name)
        scored.append((score, proj))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in scored[:max_projects]]


def build_cover_letter_tex(resume: Resume, job: Job, company: Optional[Company] = None) -> str:
    user_name = escape_latex("Candidate")
    try:
        if resume.user:
            user_name = escape_latex(resume.user.full_name)
    except Exception:
        pass

    job_title = escape_latex(job.title)
    company_name = escape_latex(company.name if company else "the company")
    location = escape_latex(job.location or "Remote")

    job_text = job.description or ""
    job_keywords = extract_keywords(job_text, top_n=20)

    relevant_skills = _select_relevant_skills(resume, job_keywords, max_skills=6)
    relevant_projects = _select_relevant_projects(resume, job_keywords, max_projects=2)

    skills_bullets = ""
    if relevant_skills:
        skills_bullets = "\n".join([f"\\item {escape_latex(s)}" for s in relevant_skills])

    projects_text = ""
    for proj in relevant_projects:
        pname = escape_latex(proj.get("name", "Project"))
        pdesc = " ".join(proj.get("descriptions", []))
        pdesc = escape_latex(pdesc[:220] + "..." if len(pdesc) > 220 else pdesc)
        projects_text += f"\\textbf{{{pname}}}: {pdesc}\\\\[4pt]\n"

    company_mission = ""
    if company and company.mission:
        company_mission = escape_latex(company.mission)
    else:
        top_kw = job_keywords[:5]
        if top_kw:
            company_mission = escape_latex(f"focus on {', '.join(top_kw)}")
        else:
            company_mission = escape_latex("delivering exceptional solutions")

    lead_skill = escape_latex(relevant_skills[0]) if relevant_skills else "technology"

    tex = r"""
\documentclass[letterpaper,11pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{geometry}
\usepackage{parskip}
\usepackage{enumitem}
\usepackage{hyperref}

\geometry{left=1in, right=1in, top=1in, bottom=1in}

\hypersetup{hidelinks}

\begin{document}

\noindent """ + user_name + r"""\\
\noindent \today

\vspace{24pt}

\noindent Hiring Manager\\
\noindent """ + company_name + r"""\\
\noindent """ + location + r"""

\vspace{24pt}

\noindent Dear Hiring Manager,

I am writing to express my strong interest in the """ + job_title + r""" position at """ + company_name + r""". With a solid foundation in """ + lead_skill + r""" and hands-on experience delivering impactful solutions, I am excited about the opportunity to contribute to your team.

\vspace{12pt}

\noindent \textbf{Relevant Skills:}
\begin{itemize}[leftmargin=*,noitemsep]
""" + skills_bullets + r"""
\end{itemize}

\vspace{12pt}

\noindent \textbf{Selected Projects:}
""" + projects_text + r"""

\vspace{12pt}

I am particularly drawn to """ + company_name + r""" because of its mission to """ + company_mission + r""". I believe my background and passion for innovation align well with your organization's goals, and I am eager to bring my expertise to your team.

\vspace{12pt}

I would welcome the opportunity to discuss how my skills and experiences can contribute to """ + company_name + r""". Thank you for considering my application.

\vspace{24pt}

\noindent Sincerely,\\
\noindent """ + user_name + r"""

\end{document}
"""
    return tex


async def generate_cover_letter(db: AsyncSession, resume: Resume, job_id: int) -> CoverLetter:
    result = await db.execute(select(Job).filter(Job.id == job_id))
    job = result.scalars().first()
    if not job:
        raise ValueError(f"Job {job_id} not found")

    company = None
    if job.company_id:
        cresult = await db.execute(select(Company).filter(Company.id == job.company_id))
        company = cresult.scalars().first()

    version_num = 1
    result = await db.execute(
        select(CoverLetter)
        .filter(CoverLetter.resume_id == resume.id, CoverLetter.job_id == job_id)
        .order_by(CoverLetter.version_num.desc())
        .limit(1)
    )
    last_version = result.scalars().first()
    if last_version:
        version_num = last_version.version_num + 1

    tex_content = build_cover_letter_tex(resume, job, company)

    base_filename = f"cover_letter_{resume.id}_v{version_num}_{uuid.uuid4().hex[:8]}"
    tex_path = COVER_LETTER_OUTPUT_DIR / f"{base_filename}.tex"
    pdf_path = COVER_LETTER_OUTPUT_DIR / f"{base_filename}.pdf"

    tex_path.write_text(tex_content, encoding="utf-8")

    compiled_pdf = None
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", "-output-directory", tmpdir, str(tex_path)],
                check=True,
                capture_output=True,
                text=True,
            )
            tmp_pdf = Path(tmpdir) / f"{base_filename}.pdf"
            if tmp_pdf.exists():
                shutil.move(str(tmp_pdf), str(pdf_path))
                compiled_pdf = pdf_path
    except FileNotFoundError:
        raise CoverLetterCompilationError(
            "pdflatex is not installed or not in PATH. "
            "Install MiKTeX or TeX Live to compile cover letters."
        )
    except subprocess.CalledProcessError as e:
        raise CoverLetterCompilationError(f"pdflatex compilation failed: {e.stderr}")

    cover_letter = CoverLetter(
        resume_id=resume.id,
        job_id=job_id,
        version_num=version_num,
        content=tex_content,
        tex_path=str(tex_path),
        pdf_path=str(compiled_pdf) if compiled_pdf else None,
    )
    db.add(cover_letter)
    await db.commit()
    await db.refresh(cover_letter)
    return cover_letter
