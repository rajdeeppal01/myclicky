"""Gemini provider via google-genai SDK."""
from __future__ import annotations
import os
from clicky.models import Request, Reply
from clicky.providers.base import Provider, ProviderError, SYSTEM_PROMPT, parse_reply


class GeminiProvider(Provider):
    def __init__(self, name: str, model: str, vision: bool):
        super().__init__(name, vision)
        self.model = model
        self._client = None

    def _get_client(self):
        if self._client is None:
            try:
                from google import genai
                api_key = os.environ.get("GEMINI_API_KEY", "").strip()
                if not api_key:
                    raise ProviderError(f"{self.name}: GEMINI_API_KEY not set")
                self._client = genai.Client(api_key=api_key)
            except ImportError:
                raise ProviderError(f"{self.name}: google-genai not installed")
        return self._client

    def healthy(self) -> bool:
        try:
            self._get_client()
            return bool(os.environ.get("GEMINI_API_KEY", "").strip())
        except ProviderError:
            return False

    def generate(self, req: Request) -> Reply:
        try:
            from google import genai
            from google.genai import types as gtypes
            client = self._get_client()
            history_contents = []
            for role, text in req.history:
                api_role = "model" if role == "assistant" else "user"
                history_contents.append(gtypes.Content(
                    role=api_role, parts=[gtypes.Part(text=text)]
                ))
            parts = []
            if self.vision and req.image_png:
                parts.append(gtypes.Part(
                    inline_data=gtypes.Blob(mime_type="image/png", data=req.image_png)
                ))
            parts.append(gtypes.Part(text=self.user_text(req)))
            contents = history_contents + [gtypes.Content(role="user", parts=parts)]
            config = gtypes.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.3,
            )
            response = client.models.generate_content(
                model=self.model, contents=contents, config=config,
            )
            raw = response.text or ""
            return parse_reply(raw, self.name)
        except ProviderError:
            raise
        except Exception as e:
            rate_limited = getattr(e, "code", None) == 429
            raise ProviderError(str(e), rate_limited=rate_limited)
