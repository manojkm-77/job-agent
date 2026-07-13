"""Deduplication for search results.

Two levels of de-duplication:
  1. Exact: (source, source_id) - a job should only ever be stored once.
  2. Fuzzy: normalized (title, company) across sources, to avoid the
     same role surfacing from multiple boards.

The agent keeps a single Deduplicator for the whole run so duplicates
are dropped before they reach the database.
"""
from __future__ import annotations

import re
from typing import Set, Tuple

_NONWORD_RE = re.compile(r"[^a-z0-9]+")


def _norm_key(text: str) -> str:
    return _NONWORD_RE.sub(" ", (text or "").lower()).strip()


class Deduplicator:
    def __init__(self) -> None:
        # Exact keys seen this run.
        self._exact: Set[Tuple[str, str]] = set()
        # Fuzzy keys (title|company) seen this run.
        self._fuzzy: Set[str] = set()
        # Count of dropped duplicates.
        self.duplicates: int = 0

    def is_duplicate(self, source: str, source_id: str, title: str, company: str) -> bool:
        exact = (source, source_id)
        if source_id and exact in self._exact:
            return True
        fuzzy = f"{_norm_key(title)}|{_norm_key(company)}"
        if fuzzy in self._fuzzy:
            return True
        return False

    def mark(self, source: str, source_id: str, title: str, company: str) -> bool:
        """Record a job. Returns False if it was a duplicate."""
        if self.is_duplicate(source, source_id, title, company):
            self.duplicates += 1
            return False
        if source_id:
            self._exact.add((source, source_id))
        self._fuzzy.add(f"{_norm_key(title)}|{_norm_key(company)}")
        return True

    def seen_exact(self, source: str, source_id: str) -> bool:
        return (source, source_id) in self._exact
