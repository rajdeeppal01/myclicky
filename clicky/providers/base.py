"""Base provider interface, shared prompt, and reply parser."""
from __future__ import annotations
import json
import re
from abc import ABC, abstractmethod
from clicky.models import Request, Reply

SYSTEM_PROMPT = (
    "You are Clicky, a helpful desktop AI assistant. "
    "The user will describe what they need help with. "
    "You will be given a screenshot of their screen (when available). "
    "Reply with ONLY valid JSON in this exact format:\n"
    '{"say": "<1-3 short spoken sentences>", '
    '"point": {"x": 0, "y": 0} or null, '
    '"label": "<2-4 words>"}\n'
    "x and y are normalized coordinates (0=top-left, 1000=bottom-right). "
    "Set point to null if there is nothing specific to point at. "
    "Do NOT include any text outside the JSON."
)

_JSON_RE = re.compile(r'\{.*\}', re.DOTALL)


def parse_reply(raw: str, provider_name: str = "") -> Reply:
    """Parse LLM output into a Reply. Tolerates fenced JSON and plain text."""
    text = raw.strip()
    fenced = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    m = _JSON_RE.search(text)
    if not m:
        return Reply(say=raw.strip(), provider=provider_name)
    try:
        data = json.loads(m.group())
    except json.JSONDecodeError:
        return Reply(say=raw.strip(), provider=provider_name)
    say = str(data.get("say", raw.strip()))
    label = str(data.get("label", ""))
    point = None
    raw_point = data.get("point")
    if isinstance(raw_point, dict):
        try:
            x = max(0.0, min(1.0, float(raw_point["x"]) / 1000.0))
            y = max(0.0, min(1.0, float(raw_point["y"]) / 1000.0))
            point = (x, y)
        except (KeyError, TypeError, ValueError):
            point = None
    return Reply(say=say, point=point, label=label, provider=provider_name)


class ProviderError(Exception):
    def __init__(self, message: str, rate_limited: bool = False):
        super().__init__(message)
        self.rate_limited = rate_limited


class Provider(ABC):
    def __init__(self, name: str, vision: bool):
        self.name = name
        self.vision = vision

    @abstractmethod
    def generate(self, req: Request) -> Reply: ...

    @abstractmethod
    def healthy(self) -> bool: ...

    def user_text(self, req: Request) -> str:
        if not self.vision and not req.image_png:
            prefix = f"[Active window: {req.window_title}] [No screenshot available - do not point.]\n"
            return prefix + req.text
        return req.text
