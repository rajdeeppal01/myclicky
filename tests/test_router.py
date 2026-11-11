"""Tests for Router failover logic and parse_reply."""
from __future__ import annotations
import time
import pytest
from clicky.models import Request, Reply
from clicky.providers.base import Provider, ProviderError
from clicky.router import Router


class _OK(Provider):
    def __init__(self, name="ok"):
        super().__init__(name, vision=False)
        self.calls = 0
    def healthy(self): return True
    def generate(self, req):
        self.calls += 1
        return Reply(say="ok", provider=self.name)

class _429(Provider):
    def __init__(self, name="rl"):
        super().__init__(name, vision=False)
    def healthy(self): return True
    def generate(self, req):
        raise ProviderError("429", rate_limited=True)

class _Down(Provider):
    def __init__(self, name="down"):
        super().__init__(name, vision=False)
    def healthy(self): return False
    def generate(self, req):
        raise ProviderError("refused")


def _req(): return Request(text="hello")


class TestRouterFailover:
    def test_first_ok(self):
        ok = _OK("first")
        r = Router([ok, _Down()])
        assert r.ask(_req()).provider == "first"
        assert ok.calls == 1

    def test_falls_through_on_error(self):
        ok = _OK("second")
        assert Router([_Down("first"), ok]).ask(_req()).provider == "second"

    def test_429_uses_long_cooldown(self):
        rl, ok = _429(), _OK()
        router = Router([rl, ok], cooldown=60, rate_limit_cooldown=900)
        router.ask(_req())
        assert router._backoff["rl"] > time.monotonic() + 800

    def test_cooled_down_provider_skipped(self):
        rl, ok = _429(), _OK()
        router = Router([rl, ok], cooldown=60, rate_limit_cooldown=900)
        router.ask(_req())
        ok.calls = 0
        router.ask(_req())
        assert ok.calls == 1

    def test_last_resort_retries_all(self):
        ok = _OK()
        router = Router([_429("rl"), ok], cooldown=60, rate_limit_cooldown=900)
        router._backoff["rl"] = time.monotonic() + 900
        router._backoff["ok"] = time.monotonic() + 60
        assert router.ask(_req()).provider == "ok"

    def test_all_failing_raises(self):
        with pytest.raises(RuntimeError, match="All providers failed"):
            Router([_Down("a"), _Down("b")], cooldown=0).ask(_req())


class TestParseReply:
    def test_plain_json(self):
        from clicky.providers.base import parse_reply
        r = parse_reply('{"say":"Hello","point":{"x":500,"y":250},"label":"btn"}')
        assert r.say == "Hello"
        assert r.point == pytest.approx((0.5, 0.25))
        assert r.label == "btn"

    def test_fenced_json(self):
        from clicky.providers.base import parse_reply
        r = parse_reply('```json\n{"say":"Sure","point":null,"label":""}\n```')
        assert r.say == "Sure"
        assert r.point is None

    def test_plain_text_fallback(self):
        from clicky.providers.base import parse_reply
        r = parse_reply("I cannot help.")
        assert r.say == "I cannot help."
        assert r.point is None

    def test_out_of_range_clamped(self):
        from clicky.providers.base import parse_reply
        r = parse_reply('{"say":"x","point":{"x":1500,"y":-200},"label":""}')
        fx, fy = r.point
        assert 0.0 <= fx <= 1.0
        assert 0.0 <= fy <= 1.0

    def test_extra_text_around_json(self):
        from clicky.providers.base import parse_reply
        r = parse_reply('Here: {"say":"hi","point":null,"label":""} done.')
        assert r.say == "hi"
