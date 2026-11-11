"""Router: tries providers in order with cooldown logic."""
from __future__ import annotations
import time
import logging
from clicky.models import Request, Reply
from clicky.providers.base import Provider, ProviderError

log = logging.getLogger(__name__)


class Router:
    def __init__(self, providers: list[Provider], cooldown: float = 60.0, rate_limit_cooldown: float = 900.0):
        self._providers = providers
        self._cooldown = cooldown
        self._rl_cooldown = rate_limit_cooldown
        self._backoff: dict[str, float] = {}

    def _available(self, p: Provider) -> bool:
        return time.monotonic() >= self._backoff.get(p.name, 0.0)

    def _penalise(self, p: Provider, rate_limited: bool) -> None:
        wait = self._rl_cooldown if rate_limited else self._cooldown
        self._backoff[p.name] = time.monotonic() + wait
        log.warning("%s on cooldown for %.0fs (rate_limited=%s)", p.name, wait, rate_limited)

    def ask(self, req: Request) -> Reply:
        candidates = [p for p in self._providers if self._available(p)]
        if not candidates:
            log.warning("All providers cooling down — retrying all as last resort")
            candidates = list(self._providers)
        for p in candidates:
            try:
                reply = p.generate(req)
                log.info("Reply from %s", p.name)
                return reply
            except ProviderError as e:
                log.warning("Provider %s failed: %s", p.name, e)
                self._penalise(p, e.rate_limited)
        raise RuntimeError("All providers failed.")
