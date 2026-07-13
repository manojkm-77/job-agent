"""Normalization helpers for the Search Agent.

Each source returns jobs in its own shape. These helpers produce a
consistent representation for company, location, salary, experience,
skills and description so that stored jobs can be filtered and ranked
uniformly downstream.
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from typing import List, Optional, Tuple

# A curated, case-insensitive skill vocabulary. Source descriptions are
# scanned for these tokens to extract a skills list without an external NLP
# dependency. Longer / more specific tokens are listed first so they are
# matched before their shorter substrings.
SKILL_TERMS: List[str] = [
    # Languages
    "TypeScript", "JavaScript", "Python", "Java", "Scala", "Kotlin", "Swift",
    "Go", "Golang", "Rust", "C++", "C#", "C", "Ruby", "PHP", "Perl",
    "Haskell", "Elixir", "Erlang", "Clojure", "Objective-C", "SQL", "PL/SQL",
    "Bash", "Shell", "R", "MATLAB", "Groovy", "Lua", "Dart", "Solidity",
    # Frameworks / libraries
    "React", "React Native", "Vue", "Angular", "Svelte", "Next.js", "Nuxt",
    "Node.js", "Express", "Django", "Flask", "FastAPI", "Spring", "Spring Boot",
    "Rails", "Ruby on Rails", "Laravel", "ASP.NET", "GraphQL", "gRPC", "Redux",
    "jQuery", "Tailwind", "Bootstrap", "TensorFlow", "PyTorch", "Keras",
    "Scikit-learn", "Pandas", "NumPy", "Spark", "Hadoop", "Kafka", "RabbitMQ",
    "Terraform", "Ansible", "Puppet", "Chef", "Airflow", "Beam", "Flink",
    # Cloud / infra
    "AWS", "Amazon Web Services", "GCP", "Google Cloud", "Azure", "OCI",
    "Oracle Cloud", "Docker", "Kubernetes", "Helm", "Istio", "Lambda", "EC2",
    "S3", "CloudFormation", "Cloud Run", "ECS", "EKS", "GKE", "OpenShift",
    # Data / DB
    "PostgreSQL", "MySQL", "MongoDB", "DynamoDB", "Redis", "Cassandra",
    "Elasticsearch", "Snowflake", "BigQuery", "Redshift", "Databricks",
    "Hive", "Presto", "dbt",
    # Practices / other
    "CI/CD", "Microservices", "REST", "gRPC", "Machine Learning", "Deep Learning",
    "NLP", "Computer Vision", "MLOps", "Observability", "Prometheus", "Grafana",
    "Linux", "Git", "Agile", "Scrum", "Jira", "Figma", "Webpack", "Vite",
]

# Pre-compiled, escaped patterns for each skill term.
_SKILL_PATTERNS = [
    (term, re.compile(r"(?<![A-Za-z0-9+#.])" + re.escape(term) + r"(?![A-Za-z0-9+#])", re.IGNORECASE))
    for term in SKILL_TERMS
]

_LOCATION_NORM = {
    "remote - worldwide": "Remote (Worldwide)",
    "remote, worldwide": "Remote (Worldwide)",
    "anywhere": "Remote",
    "work from home": "Remote",
}


def normalize_company(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    name = " ".join(str(name).split())
    if not name:
        return None
    # Preserve common all-caps brand tokens.
    special = {"ai", "ml", "api", "ui", "ux", "io", "db", "os", "hr", "it", "qa", "okr"}
    parts = []
    for word in name.split(" "):
        lw = word.lower().strip(".,")
        if lw in special and len(word) <= 3:
            parts.append(word.upper())
        elif word.isupper() and len(word) > 1:
            parts.append(word)
        else:
            parts.append(word[:1].upper() + word[1:] if word else word)
    result = " ".join(parts)
    return result or None


def normalize_location(location: Optional[str]) -> Optional[str]:
    if not location:
        return None
    loc = " ".join(str(location).split()).strip()
    loc_lower = loc.lower()
    if loc_lower in _LOCATION_NORM:
        return _LOCATION_NORM[loc_lower]
    if "remote" in loc_lower:
        m = re.search(
            r"remote[^a-z]*(us|usa|united states|eu|europe|uk|united kingdom|"
            r"canada|apac|latam|emea)",
            loc_lower,
        )
        if m:
            region = m.group(1).upper() if len(m.group(1)) <= 3 else m.group(1).title()
            return f"Remote ({region})"
        return "Remote"
    segments = [
        s.strip().title() if not s.strip().isupper() else s.strip()
        for s in loc.split(",")
    ]
    return ", ".join(s for s in segments if s) or None


_SYMBOL_TO_CUR = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY"}
_WORD_TO_CUR = {
    "usd": "USD", "eur": "EUR", "gbp": "GBP",
    "inr": "INR", "jpy": "JPY", "cad": "CAD", "aud": "AUD",
}
_MULTIPLIERS = {"k": 1_000, "m": 1_000_000, "thousand": 1_000, "million": 1_000_000}
_NUM_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(k|m|thousand|million)?", re.IGNORECASE)
_CUR_WORD_RE = re.compile(r"\b(usd|eur|gbp|inr|jpy|cad|aud)\b", re.IGNORECASE)
_SYMBOL_RE = re.compile(r"[\$€£¥]")


def _apply_multiplier(value: int, mult: Optional[str]) -> int:
    if not mult:
        return value
    return value * _MULTIPLIERS.get(mult.lower(), 1)


def _currency_for(text: str) -> str:
    for ch, cur in _SYMBOL_TO_CUR.items():
        if ch in text:
            return cur
    m = _CUR_WORD_RE.search(text)
    if m:
        return _WORD_TO_CUR.get(m.group(1).lower(), "USD")
    return "USD"


def parse_salary(text: Optional[str]) -> Tuple[Optional[int], Optional[int], str]:
    """Extract a (min, max, currency) salary tuple from free text."""
    if not text:
        return None, None, "USD"
    currency = _currency_for(text)

    anchors = [m.start() for m in _SYMBOL_RE.finditer(text)]
    anchors += [m.start() for m in _CUR_WORD_RE.finditer(text)]

    salary_numbers: List[int] = []
    for m in _NUM_RE.finditer(text):
        raw = m.group(1).replace(",", "")
        try:
            value = int(float(raw))
        except ValueError:
            continue
        value = _apply_multiplier(value, m.group(2))
        start, end = m.start(), m.end()
        has_mult = bool(m.group(2))
        near_anchor = any(abs(start - a) <= 30 or abs(end - a) <= 30 for a in anchors)
        if has_mult or near_anchor:
            salary_numbers.append(value)

    if not salary_numbers:
        # Fall back to a single multiplier number (e.g. "90k").
        for m in _NUM_RE.finditer(text):
            if m.group(2):
                try:
                    value = int(float(m.group(1).replace(",", "")))
                except ValueError:
                    continue
                salary_numbers.append(_apply_multiplier(value, m.group(2)))
        if not salary_numbers:
            return None, None, currency

    lo = min(salary_numbers)
    hi = max(salary_numbers) if len(salary_numbers) > 1 else None
    if hi is not None and hi < lo:
        lo, hi = hi, lo
    return lo, hi, currency


_EXPERIENCE_RE = re.compile(
    r"(\d+)(?:\s*[-–—to]+\s*(\d+))?\s*\+?\s*(?:-\s*)?(?:years?|yrs?|year of|yr)",
    re.IGNORECASE,
)


def parse_experience(text: Optional[str]) -> Optional[str]:
    """Extract an experience requirement string such as '3-5 years'."""
    if not text:
        return None
    m = _EXPERIENCE_RE.search(text)
    if not m:
        return None
    low = int(m.group(1))
    high = int(m.group(2)) if m.group(2) else None
    if high:
        return f"{low}-{high} years"
    if low >= 1:
        return f"{low}+ years"
    return None


def extract_skills(text: Optional[str], limit: int = 25) -> List[str]:
    if not text:
        return []
    seen: List[str] = []
    for term, pattern in _SKILL_PATTERNS:
        if pattern.search(text):
            canonical = term
            if term == "Golang":
                canonical = "Go"
            elif term == "Amazon Web Services":
                canonical = "AWS"
            if canonical not in seen:
                seen.append(canonical)
        if len(seen) >= limit:
            break
    return seen


_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_ENTITY_MAP = {
    "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"',
    "&#39;": "'", "&apos;": "'", "&nbsp;": " ",
}


def clean_description(text: Optional[str], max_length: int = 8000) -> Optional[str]:
    if not text:
        return None
    cleaned = text
    if "<" in cleaned and ">" in cleaned:
        cleaned = _TAG_RE.sub(" ", cleaned)
    for ent, char in _ENTITY_MAP.items():
        cleaned = cleaned.replace(ent, char)
    cleaned = html.unescape(cleaned)
    cleaned = _WS_RE.sub(" ", cleaned).strip()
    if not cleaned:
        return None
    return cleaned[:max_length]


def parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        raw = str(value).strip()
        if not raw:
            return None
        raw = raw.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError:
            dt = None
            for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    dt = datetime.strptime(raw[: len(fmt) + 5], fmt)
                    break
                except ValueError:
                    continue
            if dt is None:
                return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
