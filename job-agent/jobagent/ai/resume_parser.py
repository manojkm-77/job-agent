"""Resume parsing: text extraction (PDF/DOCX/TXT) + structured profile extraction."""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..core.logging import get_logger
from ..core.skills import extract_skills

log = get_logger(__name__)

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?:(?:\+|00)\d{1,3}[\s.\-]?)?(?:\(?\d{2,4}\)?[\s.\-]?){2,4}\d{2,4}")
# Years of experience like "5 years", "5+ years", "3-5 years".
YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)", re.I)

SECTION_HEADERS = {
    "summary": {"summary", "objective", "profile", "about"},
    "experience": {"experience", "work experience", "employment", "professional experience"},
    "education": {"education", "academic", "qualifications"},
    "skills": {"skills", "technical skills", "core competencies", "technologies"},
    "projects": {"projects", "personal projects", "side projects"},
}


class UnsupportedResumeFormat(ValueError):
    """Raised when a file extension/content type cannot be parsed."""


@dataclass
class ParsedResume:
    full_name: str = ""
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    headline: str | None = None
    summary: str = ""
    skills: list[str] = field(default_factory=list)
    experience: list[dict] = field(default_factory=list)
    education: list[dict] = field(default_factory=list)
    projects: list[dict] = field(default_factory=list)
    years_experience: float = 0.0
    raw_text: str = ""
    source_filename: str | None = None


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------
def extract_text_from_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    parts = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception as exc:  # pragma: no cover - defensive
            log.warning("Failed to extract a PDF page: %s", exc)
    return "\n".join(parts)


def extract_text_from_docx(data: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def extract_text(data: bytes, filename: str) -> str:
    """Extract plaintext from resume bytes based on the filename extension."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(data)
    if ext in {".docx"}:
        return extract_text_from_docx(data)
    if ext in {".txt", ".md", ""}:
        return data.decode("utf-8", errors="replace")
    raise UnsupportedResumeFormat(f"Unsupported resume format: {ext!r}")


# ---------------------------------------------------------------------------
# Structured extraction
# ---------------------------------------------------------------------------
def _clean_lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def _guess_name(lines: list[str], email: str | None) -> str:
    """Heuristic: the first non-contact line that looks like a person's name."""
    for ln in lines[:5]:
        low = ln.lower()
        if email and email.lower() in low:
            continue
        if EMAIL_RE.search(ln) or "http" in low or "@" in ln:
            continue
        words = ln.split()
        if 1 < len(words) <= 4 and all(w[0].isalpha() for w in words if w):
            # Avoid all-caps section headers.
            if not ln.isupper() or len(words) <= 3:
                return ln.strip(" |,-")
    return lines[0].strip(" |,-") if lines else ""


def _match_section(line: str) -> str | None:
    key = re.sub(r"[^a-z ]", "", line.lower()).strip()
    if len(key) > 40:
        return None
    for section, names in SECTION_HEADERS.items():
        if key in names:
            return section
    return None


def _split_sections(lines: list[str]) -> dict[str, list[str]]:
    """Bucket lines into sections keyed by detected headers."""
    sections: dict[str, list[str]] = {"_preamble": []}
    current = "_preamble"
    for ln in lines:
        sec = _match_section(ln)
        if sec is not None:
            current = sec
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(ln)
    return sections


def _estimate_years(text: str) -> float:
    """Estimate years of experience from explicit mentions in the text."""
    matches = [int(m) for m in YEARS_RE.findall(text)]
    return float(max(matches)) if matches else 0.0


def parse_resume(data: bytes, filename: str) -> ParsedResume:
    """Parse resume bytes into a structured :class:`ParsedResume`."""
    text = extract_text(data, filename)
    lines = _clean_lines(text)
    joined = "\n".join(lines)

    email_m = EMAIL_RE.search(joined)
    email = email_m.group(0) if email_m else None
    phone_m = PHONE_RE.search(joined)
    phone = None
    if phone_m:
        candidate = phone_m.group(0).strip()
        # Require enough digits to be a real phone number.
        if sum(c.isdigit() for c in candidate) >= 7:
            phone = candidate

    sections = _split_sections(lines)
    summary_lines = sections.get("summary", [])
    summary = " ".join(summary_lines[:8])

    skills = extract_skills(joined)

    experience = [{"text": ln} for ln in sections.get("experience", [])]
    education = [{"text": ln} for ln in sections.get("education", [])]
    projects = [{"text": ln} for ln in sections.get("projects", [])]

    name = _guess_name(lines, email)
    headline = None
    preamble = sections.get("_preamble", [])
    # Line after the name in the preamble is often a headline/title.
    if name in preamble:
        idx = preamble.index(name)
        if idx + 1 < len(preamble) and not EMAIL_RE.search(preamble[idx + 1]):
            headline = preamble[idx + 1]

    return ParsedResume(
        full_name=name,
        email=email,
        phone=phone,
        headline=headline,
        summary=summary,
        skills=skills,
        experience=experience,
        education=education,
        projects=projects,
        years_experience=_estimate_years(joined),
        raw_text=text,
        source_filename=filename,
    )
