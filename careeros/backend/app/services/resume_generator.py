import os
import subprocess
import tempfile
import uuid
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from ..db.models import Resume, ResumeVersion, Job
from ..core.config import settings

RESUME_OUTPUT_DIR = Path("generated_resumes").resolve()
RESUME_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class ResumeCompilationError(Exception):
    pass


def escape_latex(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\\", "\x00BACKSLASH\x00")
    text = text.replace("&", "\\&")
    text = text.replace("%", "\\%")
    text = text.replace("$", "\\$")
    text = text.replace("#", "\\#")
    text = text.replace("^", "\\textasciicircum{}")
    text = text.replace("_", "\\_")
    text = text.replace("{", "\\{")
    text = text.replace("}", "\\}")
    text = text.replace("~", "\\textasciitilde{}")
    text = text.replace("\x00BACKSLASH\x00", "\\textbackslash{}")
    return text


def build_latex_template(resume: Resume, job: Optional[Job] = None) -> str:
    name = escape_latex("Candidate")
    try:
        if resume.user:
            name = escape_latex(resume.user.full_name)
    except Exception:
        pass
    title = escape_latex(resume.title)
    contact = escape_latex("")
    summary = escape_latex(resume.content or "")

    experience_items = ""
    for exp in (resume.experience or []):
        role = escape_latex(exp.get("roles", [""])[0] if exp.get("roles") else "")
        company = escape_latex(exp.get("company", ""))
        period = escape_latex(exp.get("periods", [""])[0] if exp.get("periods") else "")
        desc = escape_latex(" ".join(exp.get("descriptions", [])))
        experience_items += f"\\resumeItem{{{role}}}{{{company}}}{{{period}}}\n  {{{desc}}}\n"

    education_items = ""
    for edu in (resume.education or []):
        degree = escape_latex(edu.get("fields", [""])[0] if edu.get("fields") else "")
        school = escape_latex(edu.get("institution", ""))
        education_items += f"\\resumeEducationEntry{{{degree}}}{{{school}}}\n"

    skills_str = ", ".join([escape_latex(s) for s in (resume.skills or [])])

    projects_items = ""
    for proj in (resume.projects or []):
        pname = escape_latex(proj.get("name", ""))
        pdesc = escape_latex(" ".join(proj.get("descriptions", [])))
        projects_items += f"\\resumeProjectHeading{{{pname}}}\n  {{{pdesc}}}\n"

    template = r"""
\documentclass[letterpaper,11pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{geometry}
\usepackage{enumitem}
\usepackage{titlesec}
\usepackage{xcolor}
\usepackage{hyperref}
\usepackage{parskip}

\geometry{left=0.6in, right=0.6in, top=0.6in, bottom=0.6in}

\hypersetup{hidelinks}

\titleformat{\section}{\Large\bfseries\scshape\raggedright}{}{0em}{}[\titlerule]
\titlespacing*{\section}{0pt}{12pt}{8pt}

\newcommand{\resumeItem}[3]{
  \noindent\textbf{#1} \hfill #2 \\
  \noindent\footnotesize{#3}
  \vspace{4pt}
}

\newcommand{\resumeEducationEntry}[2]{
  \noindent\textbf{#1} \hfill #2 \\
  \vspace{4pt}
}

\newcommand{\resumeProjectHeading}[1]{
  \noindent\textbf{#1} \\
  \vspace{2pt}
}

\begin{document}

\begin{center}
    {\Huge \textbf{""" + name + r"""}} \\
    \vspace{4pt}
    {\large """ + title + r"""} \\
    \vspace{4pt}
    \small """ + contact + r"""
\end{center}

\vspace{8pt}

\section{Summary}
""" + summary + r"""

\section{Experience}
""" + experience_items + r"""

\section{Education}
""" + education_items + r"""

\section{Skills}
""" + skills_str + r"""

\section{Projects}
""" + projects_items + r"""

\end{document}
"""
    return template


async def generate_resume_version(db: AsyncSession, resume: Resume, job_id: Optional[int] = None) -> ResumeVersion:
    await db.refresh(resume)
    
    job = None
    if job_id:
        result = await db.execute(select(Job).filter(Job.id == job_id))
        job = result.scalars().first()

    version_num = 1
    result = await db.execute(
        select(ResumeVersion)
        .filter(ResumeVersion.resume_id == resume.id)
        .order_by(ResumeVersion.version_num.desc())
        .limit(1)
    )
    last_version = result.scalars().first()
    if last_version:
        version_num = last_version.version_num + 1

    tex_content = build_latex_template(resume, job)

    base_filename = f"resume_{resume.id}_v{version_num}_{uuid.uuid4().hex[:8]}"
    tex_path = RESUME_OUTPUT_DIR / f"{base_filename}.tex"
    pdf_path = RESUME_OUTPUT_DIR / f"{base_filename}.pdf"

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
        raise ResumeCompilationError(
            "pdflatex is not installed or not in PATH. "
            "Install MiKTeX or TeX Live to compile resumes."
        )
    except subprocess.CalledProcessError as e:
        raise ResumeCompilationError(f"pdflatex compilation failed: {e.stderr}")

    version = ResumeVersion(
        resume_id=resume.id,
        job_id=job_id,
        version_num=version_num,
        content=resume.content or "",
        tex_path=str(tex_path),
        pdf_path=str(compiled_pdf) if compiled_pdf else None,
    )
    db.add(version)
    await db.commit()
    await db.refresh(version)
    return version
