"""Shared data-transfer objects."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Request:
    text: str
    image_png: Optional[bytes] = None
    window_title: str = ""
    history: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class Reply:
    say: str
    point: Optional[tuple[float, float]] = None
    label: str = ""
    provider: str = ""
