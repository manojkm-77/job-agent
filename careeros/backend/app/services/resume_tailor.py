import re
from typing import Optional, List, Dict, Tuple
from pathlib import Path
import tempfile
import subprocess
import uuid
import shutil

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from ..db.models import Resume, Job, ResumeVersion
from ..core.config import settings
from ..services.ats_engine import extract_keywords, compute_keyword_match
from ..services.resume_generator import escape_latex, build_latex_template


class TailoringError(Exception):
    pass


def _normalize(text: str) -> str:
    return text.lower().strip()


def _tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9+#.]+", _normalize(text))
    return [t.rstrip(".") for t in tokens]


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "he",
    "in", "is", "it", "its", "of", "on", "that", "the", "to", "was", "were",
    "will", "with", "the", "this", "but", "they", "have", "had", "what", "when",
    "where", "who", "which", "why", "how", "all", "each", "every", "both", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own",
    "same", "so", "than", "too", "very", "can", "will", "just", "should", "now",
    "also", "into", "over", "after", "under", "through", "during", "before",
    "between", "within", "without", "again", "further", "then", "once", "here",
    "there", "where", "why", "because", "until", "while", "although", "though",
    "whether", "while", "since", "unless", "except", "upon", "about", "against",
    "among", "around", "along", "across", "behind", "beyond", "despite", "down",
    "inside", "outside", "toward", "towards", "upon", "via", "whether", "yet",
    "you", "your", "we", "our", "us", "i", "me", "my", "mine", "he", "him",
    "his", "she", "her", "hers", "it", "its", "they", "them", "their", "theirs",
    "us", "our", "ours", "able", "across", "after", "afterwards", "against",
    "almost", "alone", "already", "among", "amongst", "another", "anyhow", "anyone",
    "anything", "anywhere", "become", "becomes", "becoming", "been", "beforehand",
    "behind", "being", "beside", "besides", "besides", "beyond", "certain",
    "certainly", "clearly", "could", "done", "due", "during", "each", "either",
    "else", "elsewhere", "enough", "etc", "everyone", "everything", "everywhere",
    "except", "farther", "followed", "following", "found", "get", "gets", "getting",
    "give", "given", "gives", "go", "goes", "gone", "got", "gotten", "happens",
    "hardly", "hence", "hereafter", "hereby", "herein", "hereupon", "however",
    "indeed", "instead", "keep", "keeps", "kept", "know", "known", "knows",
    "last", "lately", "later", "latter", "least", "less", "let", "lets", "likely",
    "little", "look", "looking", "looks", "made", "many", "may", "maybe", "mean",
    "meanwhile", "might", "moreover", "mostly", "much", "must", "name", "namely",
    "necessary", "need", "needs", "neither", "never", "nevertheless", "next",
    "nobody", "none", "nothing", "nowhere", "often", "once", "one", "ones",
    "only", "onto", "others", "ought", "ourselves", "out", "perhaps", "please",
    "possible", "probably", "provide", "provides", "rather", "really", "regarding",
    "rather", "said", "same", "say", "says", "see", "seem", "seemed", "seeming",
    "seems", "several", "shall", "show", "showed", "shown", "shows", "somehow",
    "someone", "something", "sometime", "sometimes", "somewhat", "somewhere",
    "still", "such", "suppose", "take", "taken", "tell", "tends", "than", "that",
    "themselves", "then", "thence", "thereafter", "thereby", "therefore",
    "therein", "thereupon", "these", "they", "thing", "things", "think", "thinks",
    "third", "those", "though", "thought", "three", "throughout", "thru", "thus",
    "together", "took", "toward", "towards", "tried", "tries", "try", "trying",
    "twice", "two", "unless", "unlike", "until", "upon", "used", "using",
    "various", "via", "want", "wants", "was", "way", "ways", "we", "went",
    "were", "whatever", "whence", "whenever", "whereafter", "whereas", "whereby",
    "wherein", "whereupon", "wherever", "whether", "whichever", "while", "whilst",
    "whither", "whoever", "whom", "whose", "why", "whatever", "whenever",
    "wherever", "whichever", "within", "without", "would", "would", "yet", "you",
    "your", "yours", "yourself", "yourselves", "described", "described",
    "including", "include", "includes", "working", "work", "working", "role",
    "responsibilities", "responsibility", "requirements", "requirement", "skills",
    "skill", "experience", "years", "year", "preferred", "plus", "strong",
    "knowledge", "understanding", "familiarity", "ability", "capabilities",
    "capable", "using", "use", "used", "using", "well", "good", "great",
    "excellent", "proficient", "proficiency", "advanced", "intermediate",
    "basic", "fundamental", "deep", "solid", "hands", "on", "onsite", "remote",
    "hybrid", "based", "location", "locations", "join", "looking", "seeking",
    "applicant", "application", "apply", "candidate", "candidates", "team",
    "teams", "company", "business", "industry", "sector", "field", "domain",
    "area", "position", "opportunity", "opportunities", "job", "jobs", "title",
    "please", "submit", "resume", "cv", "cover", "letter", "email", "contact",
    "phone", "address", "apply", "application", "www", "http", "https", "com",
    "org", "net", "edu", "gov", "new", "open", "closed", "started", "ended",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december", "jan", "feb", "mar", "apr",
    "jun", "jul", "aug", "sep", "oct", "nov", "dec"
}


def _remove_stopwords(tokens: List[str]) -> List[str]:
    return [t for t in tokens if t not in STOP_WORDS and len(t) > 1]


def _get_resume_text(resume: Resume) -> str:
    parts = []
    if resume.content:
        parts.append(resume.content)
    if resume.skills:
        parts.append(" ".join(resume.skills))
    if resume.experience:
        for exp in resume.experience:
            parts.append(" ".join(str(v) for v in exp.values()))
    if resume.education:
        for edu in resume.education:
            parts.append(" ".join(str(v) for v in edu.values()))
    if resume.projects:
        for proj in resume.projects:
            parts.append(" ".join(str(v) for v in proj.values()))
    return " ".join(parts)


def _keyword_already_in_resume(keyword: str, resume_text: str) -> bool:
    tokens = set(_tokenize(resume_text))
    return keyword in tokens


def _enhance_skills(resume: Resume, job_keywords: List[str]) -> List[str]:
    resume_text = _get_resume_text(resume)
    existing_skills = set(s.lower() for s in (resume.skills or []))

    new_skills = list(resume.skills or [])

    for kw in job_keywords:
        if kw not in existing_skills and _keyword_already_in_resume(kw, resume_text):
            if kw not in new_skills:
                new_skills.append(kw)

    return new_skills


def _enhance_summary(resume: Resume, job_keywords: List[str]) -> str:
    original = resume.content or ""
    resume_text = _get_resume_text(resume)

    keywords_to_add = []
    for kw in job_keywords:
        if not _keyword_already_in_resume(kw, original) and _keyword_already_in_resume(kw, resume_text):
            keywords_to_add.append(kw)

    if not keywords_to_add:
        return original

    additions = ", ".join(keywords_to_add[:8])

    if original:
        sentences = re.split(r'(?<=[.!?])\s+', original)
        if len(sentences) >= 2:
            sentences.insert(1, f"Skilled in {additions}.")
            return " ".join(sentences)
        return original + f" Skilled in {additions}."
    return f"Skilled in {additions}."


def _reorder_skills(skills: List[str], job_keywords: List[str]) -> List[str]:
    job_kw_set = set(job_keywords)
    matched = [s for s in skills if s.lower() in job_kw_set]
    unmatched = [s for s in skills if s.lower() not in job_kw_set]
    return matched + unmatched


async def generate_tailored_version(db: AsyncSession, resume: Resume, job_id: int) -> ResumeVersion:
    job = None
    if job_id:
        result = await db.execute(select(Job).filter(Job.id == job_id))
        job = result.scalars().first()
        if not job:
            raise TailoringError(f"Job {job_id} not found")

    job_text = job.description or "" if job else ""

    job_keywords = extract_keywords(job_text, top_n=40)

    original_skills = list(resume.skills or [])
    original_summary = resume.content or ""

    tailored_skills = _enhance_skills(resume, job_keywords)
    tailored_skills = _reorder_skills(tailored_skills, job_keywords)
    tailored_summary = _enhance_summary(resume, job_keywords)

    tailored_resume = Resume(
        id=resume.id,
        user_id=resume.user_id,
        title=resume.title,
        file_path=resume.file_path,
        file_type=resume.file_type,
        file_name=resume.file_name,
        file_size=resume.file_size,
        content=tailored_summary,
        skills=tailored_skills,
        experience=resume.experience,
        projects=resume.projects,
        education=resume.education,
        certifications=resume.certifications,
        is_default=resume.is_default,
    )

    tex_content = build_latex_template(tailored_resume, job)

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

    base_filename = f"tailored_resume_{resume.id}_v{version_num}_{uuid.uuid4().hex[:8]}"
    tex_path = Path("generated_resumes") / f"{base_filename}.tex"
    pdf_path = Path("generated_resumes") / f"{base_filename}.pdf"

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
        raise TailoringError(
            "pdflatex is not installed or not in PATH. Install MiKTeX or TeX Live to compile resumes."
        )
    except subprocess.CalledProcessError as e:
        raise TailoringError(f"pdflatex compilation failed: {e.stderr}")

    version = ResumeVersion(
        resume_id=resume.id,
        job_id=job_id,
        version_num=version_num,
        content=tailored_summary,
        original_content=original_summary,
        original_skills=original_skills,
        tex_path=str(tex_path),
        pdf_path=str(compiled_pdf) if compiled_pdf else None,
    )
    db.add(version)
    await db.commit()
    await db.refresh(version)
    return version
