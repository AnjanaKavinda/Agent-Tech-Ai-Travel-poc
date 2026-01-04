from __future__ import annotations

import os


def disable_langsmith_if_unconfigured() -> None:
    """Disable LangSmith tracing when keys aren't configured.

    This prevents noisy 401/403 logs in dev/prod environments.

    Env:
    - ENABLE_LANGSMITH=true|false (default false)

    If enabled, caller must also configure LANGCHAIN_API_KEY/LANGSMITH_API_KEY.
    """

    enable = os.getenv("ENABLE_LANGSMITH", "false").lower() == "true"
    if enable:
        return

    # Hard-disable common flags.
    os.environ.setdefault("LANGSMITH_TRACING_V2", "false")
    os.environ.setdefault("LANGSMITH_TRACING", "false")
    os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
