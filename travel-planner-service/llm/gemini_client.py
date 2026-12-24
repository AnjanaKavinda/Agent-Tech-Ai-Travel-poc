# llm/gemini_client.py
from __future__ import annotations
import os
import asyncio
from typing import Optional, Dict, Any

# Robust import of the unified Google AI SDK
try:
    from google import genai as _genai_pkg  # type: ignore
    from google.genai import types as _genai_types  # type: ignore
except Exception:  # pragma: no cover
    _genai_pkg = None     # type: ignore
    _genai_types = None   # type: ignore


def _coerce_json(txt: str) -> Dict[str, Any]:
    """Turn fenced code JSON or plain JSON string into dict."""
    import re, json
    s = re.sub(r"^```json|```$", "", (txt or "").strip(), flags=re.MULTILINE).strip()
    return json.loads(s) if s else {}


class GeminiClient:
    """
    Minimal wrapper around the Google unified SDK.
    - Safe to import even if google-ai is not installed.
    - Async-friendly: runs sync SDK method in a thread.
    """

    def __init__(
        self, 
        api_key: str, 
        default_model: str = None, 
        default_temperature: float = None
    ):
        if not (_genai_pkg and _genai_types):
            raise RuntimeError("google-ai SDK not available. Install `google-ai` and try again.")
        if not api_key:
            raise RuntimeError("Gemini API key is empty.")
        self._client = _genai_pkg.Client(api_key=api_key)
        self._default_model = default_model or os.getenv("PLANNER_GEMINI_MODEL", "gemini-3.6-flash")
        self._default_temp = default_temperature if default_temperature is not None else float(os.getenv("PLANNER_GEMINI_TEMPERATURE", "0.2"))

    # ---------- helpers ----------
    @staticmethod
    def available() -> bool:
        return bool(_genai_pkg and _genai_types)

    @classmethod
    def from_env(cls) -> "GeminiClient":
        # CRITICAL: Never hardcode API keys - always use environment variables
        api_key = os.getenv("GOOGLE_GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Gemini API key not found. Please set GOOGLE_GEMINI_API_KEY or GEMINI_API_KEY environment variable."
            )
        model = os.getenv("PLANNER_GEMINI_MODEL", "gemini-3.6-flash")
        temp = float(os.getenv("PLANNER_GEMINI_TEMPERATURE", "0.2"))
        return cls(api_key=api_key, default_model=model, default_temperature=temp)

    # ---------- core calls ----------
    async def generate_text(
        self,
        contents: list[str] | str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        **kwargs,
    ) -> str:
        """
        Returns text. Uses thread offload so it doesn't block the event loop.
        `contents` can be a single string or list[str].
        """
        if isinstance(contents, str):
            contents = [contents]
        _model = model or self._default_model
        _temp = self._default_temp if temperature is None else float(temperature)
        config = _genai_types.GenerateContentConfig(temperature=_temp)

        resp = await asyncio.to_thread(
            self._client.models.generate_content,
            model=_model,
            contents=contents,
            config=config,
            **kwargs,
        )

        # Primary path (modern SDKs)
        text = getattr(resp, "text", None)
        if text:
            return text

        # Fallback path (older response shapes)
        cand0 = (getattr(resp, "candidates", None) or [{}])[0]
        content = getattr(cand0, "content", None)
        parts = getattr(content, "parts", None) or []
        return "".join(getattr(p, "text", "") for p in parts)

    async def generate_json(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        txt = await self.generate_text(prompt, model=model, temperature=temperature, **kwargs)
        try:
            return _coerce_json(txt)
        except Exception:
            # If model returned non-json text, just ship it back under a key
            return {"text": txt}
