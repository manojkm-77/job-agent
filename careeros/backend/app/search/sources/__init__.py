"""Source registry for the Search Agent.

Imports the concrete source classes and exposes helpers to list and
look up sources by name.
"""
from __future__ import annotations

from typing import Dict, List, Type

from .base import BaseSource
from .amazon import AmazonCareersSource
from .apple import AppleCareersSource
from .ashby import AshbySource
from .google import GoogleCareersSource
from .greenhouse import (
    GreenhouseSource,
    CloudflareSource,
    StripeSource,
    DatabricksSource,
)
from .lever import LeverSource
from .microsoft import MicrosoftCareersSource
from .netflix import NetflixCareersSource
from .nvidia import NVIDIACareersSource
from .wellfound import WellfoundSource
from .yc import YCJobsSource

# Order matters only for display; keep alphabetical-ish.
_SOURCE_CLASSES: List[Type[BaseSource]] = [
    GreenhouseSource,
    LeverSource,
    AshbySource,
    YCJobsSource,
    WellfoundSource,
    GoogleCareersSource,
    MicrosoftCareersSource,
    AmazonCareersSource,
    AppleCareersSource,
    NetflixCareersSource,
    CloudflareSource,
    StripeSource,
    DatabricksSource,
    NVIDIACareersSource,
]

_REGISTRY: Dict[str, BaseSource] = {}


def _build_registry() -> Dict[str, BaseSource]:
    reg: Dict[str, BaseSource] = {}
    for cls in _SOURCE_CLASSES:
        try:
            inst = cls()
        except Exception:  # noqa: BLE001
            continue
        reg[inst.name] = inst
    return reg


def get_registry() -> Dict[str, BaseSource]:
    global _REGISTRY
    if not _REGISTRY:
        _REGISTRY = _build_registry()
    return _REGISTRY


def list_sources() -> List[BaseSource]:
    return list(get_registry().values())


def get_source(name: str) -> BaseSource:
    reg = get_registry()
    src = reg.get(name)
    if src is None:
        raise KeyError(f"Unknown search source: {name}")
    return src


def get_sources(names: List[str]) -> List[BaseSource]:
    reg = get_registry()
    out: List[BaseSource] = []
    for n in names:
        src = reg.get(n)
        if src is not None:
            out.append(src)
    return out


def all_source_names() -> List[str]:
    return list(get_registry().keys())
