"""Plugin registry and loader."""
from __future__ import annotations
import importlib
import pkgutil
import re
import logging
from typing import Callable, Optional

log = logging.getLogger(__name__)


class Registry:
    def __init__(self):
        self._commands: list[tuple[re.Pattern, Callable]] = []
        self._tools: list[dict] = []

    def command(self, pattern: str):
        compiled = re.compile(pattern, re.IGNORECASE)
        def decorator(fn):
            self._commands.append((compiled, fn))
            return fn
        return decorator

    def tool(self, name: str, description: str):
        def decorator(fn):
            self._tools.append({"name": name, "description": description, "fn": fn})
            return fn
        return decorator

    def handle_command(self, text: str) -> Optional[str]:
        clean = re.sub(r'[^\w\s]', '', text).strip()
        for pattern, fn in self._commands:
            m = pattern.search(clean)
            if m:
                result = fn(m)
                if result is not None:
                    return result
        return None


_registry = Registry()

def get_registry() -> Registry:
    return _registry

def load():
    import clicky.plugins as pkg
    for _, module_name, _ in pkgutil.iter_modules(pkg.__path__):
        if module_name != "__init__":
            try:
                importlib.import_module(f"clicky.plugins.{module_name}")
            except Exception as e:
                log.warning("Failed to load plugin %s: %s", module_name, e)
