from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class RequestBudget:
    """Simple per-request budget.

    We use this to prevent runaway multi-agent / extra LLM calls.

    This budget is *not* a token-accurate counter. It's a pragmatic call limiter.
    """

    max_llm_calls: int
    llm_calls_used: int = 0

    def allow(self, calls: int = 1) -> bool:
        return (self.llm_calls_used + calls) <= self.max_llm_calls

    def consume(self, calls: int = 1) -> None:
        self.llm_calls_used += calls


def budget_from_env() -> RequestBudget:
    """Create budgets from env.

    Env:
    - REQUEST_MAX_LLM_CALLS: default 4

    Notes:
    - This covers optional LLM calls like summarization/follow-ups.
    - Tool calls (HTTP) are not counted here.
    """

    max_calls = int(os.getenv("REQUEST_MAX_LLM_CALLS", "4"))
    if max_calls < 1:
        max_calls = 1
    return RequestBudget(max_llm_calls=max_calls)
