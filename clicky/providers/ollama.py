"""Ollama provider via httpx."""
from __future__ import annotations
import base64
import httpx
from clicky.models import Request, Reply
from clicky.providers.base import Provider, ProviderError, SYSTEM_PROMPT, parse_reply


class OllamaProvider(Provider):
    def __init__(self, name: str, model: str, host: str, vision: bool):
        super().__init__(name, vision)
        self.model = model
        self.host = host.rstrip("/")

    def healthy(self) -> bool:
        try:
            r = httpx.get(f"{self.host}/api/tags", timeout=3.0)
            return r.status_code == 200
        except Exception:
            return False

    def generate(self, req: Request) -> Reply:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for role, text in req.history:
            messages.append({"role": role, "content": text})
        user_msg: dict = {"role": "user", "content": self.user_text(req)}
        if self.vision and req.image_png:
            b64 = base64.b64encode(req.image_png).decode()
            user_msg["images"] = [b64]
        messages.append(user_msg)
        payload = {"model": self.model, "messages": messages, "stream": False, "format": "json"}
        try:
            r = httpx.post(
                f"{self.host}/api/chat", json=payload,
                timeout=httpx.Timeout(connect=3.0, read=90.0, write=10.0, pool=5.0),
            )
            if r.status_code != 200:
                raise ProviderError(f"{self.name}: HTTP {r.status_code}", rate_limited=r.status_code == 429)
            data = r.json()
            raw = data.get("message", {}).get("content", "")
            if not raw:
                raise ProviderError(f"{self.name}: empty reply")
            return parse_reply(raw, self.name)
        except ProviderError:
            raise
        except httpx.ConnectError as e:
            raise ProviderError(f"{self.name}: connection refused — {e}")
        except httpx.TimeoutException as e:
            raise ProviderError(f"{self.name}: timeout — {e}")
        except Exception as e:
            raise ProviderError(f"{self.name}: {e}")
