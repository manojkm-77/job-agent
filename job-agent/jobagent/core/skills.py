"""A pragmatic skills taxonomy + lightweight NLP helpers for text matching.

This is deliberately dependency-free (no spaCy/model downloads) so the platform
runs anywhere. The taxonomy is used both for resume skill extraction and for
job-description keyword scoring.
"""
from __future__ import annotations

import re

# Canonical skill -> set of aliases (all lowercase). Extend freely.
SKILL_ALIASES: dict[str, set[str]] = {
    "python": {"python", "py"},
    "javascript": {"javascript", "js"},
    "typescript": {"typescript", "ts"},
    "java": {"java"},
    "c++": {"c++", "cpp"},
    "c#": {"c#", "csharp"},
    "go": {"go", "golang"},
    "rust": {"rust"},
    "ruby": {"ruby"},
    "php": {"php"},
    "sql": {"sql"},
    "react": {"react", "react.js", "reactjs"},
    "vue": {"vue", "vue.js", "vuejs"},
    "angular": {"angular"},
    "node.js": {"node", "node.js", "nodejs"},
    "fastapi": {"fastapi"},
    "flask": {"flask"},
    "django": {"django"},
    "express": {"express", "express.js"},
    "spring": {"spring", "spring boot", "springboot"},
    "postgresql": {"postgresql", "postgres", "psql"},
    "mysql": {"mysql"},
    "mongodb": {"mongodb", "mongo"},
    "redis": {"redis"},
    "docker": {"docker"},
    "kubernetes": {"kubernetes", "k8s"},
    "aws": {"aws", "amazon web services"},
    "gcp": {"gcp", "google cloud", "google cloud platform"},
    "azure": {"azure"},
    "terraform": {"terraform"},
    "graphql": {"graphql"},
    "rest": {"rest", "restful", "rest api"},
    "grpc": {"grpc"},
    "kafka": {"kafka"},
    "rabbitmq": {"rabbitmq"},
    "celery": {"celery"},
    "pandas": {"pandas"},
    "numpy": {"numpy"},
    "pytorch": {"pytorch", "torch"},
    "tensorflow": {"tensorflow", "tf"},
    "scikit-learn": {"scikit-learn", "sklearn", "scikit learn"},
    "machine learning": {"machine learning", "ml"},
    "deep learning": {"deep learning"},
    "nlp": {"nlp", "natural language processing"},
    "llm": {"llm", "large language model", "large language models"},
    "playwright": {"playwright"},
    "selenium": {"selenium"},
    "git": {"git"},
    "ci/cd": {"ci/cd", "cicd", "ci cd", "continuous integration"},
    "linux": {"linux", "unix"},
    "html": {"html", "html5"},
    "css": {"css", "css3"},
    "tailwind": {"tailwind", "tailwindcss", "tailwind css"},
    "sqlalchemy": {"sqlalchemy"},
    "pytest": {"pytest"},
    "microservices": {"microservices", "microservice"},
    "agile": {"agile", "scrum"},
}

# Build a reverse index alias -> canonical for fast lookup.
_ALIAS_TO_CANONICAL: dict[str, str] = {}
for canonical, aliases in SKILL_ALIASES.items():
    for alias in aliases:
        _ALIAS_TO_CANONICAL[alias] = canonical

# Common English stopwords for keyword extraction.
STOPWORDS: frozenset[str] = frozenset(
    """a an the and or but if then else for to of in on at by with from as is are was
    were be been being this that these those it its we you they he she our your their
    will would shall should can could may might must do does did have has had not no
    yes so than too very just about into over under out up down off more most such own
    same other any all each which who whom what when where why how also using use used
    including etc via per across within""".split()
)

_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9+#.\-]*")


def _normalize(text: str) -> str:
    return text.lower()


def extract_skills(text: str) -> list[str]:
    """Extract canonical skills mentioned in free text, order-stable & unique."""
    if not text:
        return []
    lowered = _normalize(text)
    found: list[str] = []
    seen: set[str] = set()
    # Match multi-word aliases first (longest alias per canonical), then singles.
    for alias, canonical in sorted(
        _ALIAS_TO_CANONICAL.items(), key=lambda kv: -len(kv[0])
    ):
        if canonical in seen:
            continue
        # Word-boundary-ish match that tolerates skill punctuation like c++/c#.
        pattern = r"(?<![A-Za-z0-9])" + re.escape(alias) + r"(?![A-Za-z0-9])"
        if re.search(pattern, lowered):
            found.append(canonical)
            seen.add(canonical)
    return found


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens, stopwords removed, length >= 2."""
    tokens = _WORD_RE.findall(_normalize(text))
    return [t for t in tokens if t not in STOPWORDS and len(t) >= 2]


def keyword_set(text: str, top_n: int | None = None) -> list[str]:
    """Return distinct, frequency-ordered keywords from text."""
    from collections import Counter

    counts = Counter(tokenize(text))
    ordered = [w for w, _ in counts.most_common()]
    return ordered[:top_n] if top_n else ordered
