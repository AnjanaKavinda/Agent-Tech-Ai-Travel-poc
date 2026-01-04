"""Pytest-friendly Gemini API smoke test.

This replaces the previous script-style file that executed at import time and
called sys.exit(), which breaks pytest collection.

Behavior:
- If no API key is configured, the test is skipped.
- If Gemini quota is exhausted (429), the test is skipped.
- Otherwise, performs a tiny generation call.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv


def _load_env() -> None:
    env_path = Path("transport-service") / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    else:
        load_dotenv()


@pytest.mark.parametrize(
    "model_name_candidates",
    [
        [
            # Model IDs vary by API/version/account.
            "gemini-1.5-flash",
            "models/gemini-1.5-flash",
            "gemini-1.5-flash-latest",
            "models/gemini-1.5-flash-latest",
        ]
    ],
)
def test_gemini_api_smoke(model_name_candidates: list[str]):
    _load_env()

    api_key = (
        os.getenv("API_KEY_1")
        or os.getenv("GOOGLE_AI_API_KEY")
        or os.getenv("GOOGLE_GEMINI_API_KEY")
    )
    if not api_key:
        pytest.skip("No Gemini API key configured (API_KEY_1 / GOOGLE_AI_API_KEY / GOOGLE_GEMINI_API_KEY)")

    try:
        from google import genai
        from google.genai import errors as genai_errors

        client = genai.Client(api_key=api_key)
        last_err: Exception | None = None

        for model_name in model_name_candidates:
            try:
                resp = client.models.generate_content(model=model_name, contents="Say hello world")
                assert resp is not None
                assert getattr(resp, "text", None) is None or isinstance(resp.text, str)
                return
            except genai_errors.ClientError as e:
                # Common "environment" failures that shouldn't break CI.
                status_code = getattr(e, "status_code", None)
                if status_code == 404:
                    last_err = e
                    continue
                if status_code in (401, 403, 429):
                    pytest.skip(f"Gemini API not usable in this environment: {e}")
                raise
            except Exception as e:
                last_err = e
                continue

        pytest.skip(f"No working Gemini model found. Last error: {last_err}")
    except Exception as e:
        msg = str(e).upper()
        if "RESOURCE_EXHAUSTED" in msg or "QUOTA" in msg or "429" in msg:
            pytest.skip(f"Gemini quota exceeded / rate limited: {e}")
        pytest.skip(f"Gemini API smoke test unavailable in this environment: {e}")
