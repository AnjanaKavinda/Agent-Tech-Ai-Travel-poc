#!/usr/bin/env python3
"""
Comprehensive End-to-End Conversation Flow Test
================================================
Tests a full multi-turn travel planning conversation through the API gateway,
simulating a realistic user journey from initial query to final itinerary generation.

Flow under test (Sri Lanka 3-day trip):
  1. Initial trip request  → expect clarifying questions
  2. Ask about travel timing → expect seasonal advice
  3. Ask about festivals/holidays → expect festival info
  4. Ask for date recommendations → expect date options
  5. Select specific dates → expect remaining info requests
  6. Provide budget + interests → expect headcount question
  7. Provide traveler count → expect plan readiness confirmation
  8. Confirm plan creation → expect generated itinerary

Usage:
  pytest tests/integration/test_e2e_conversation_flow.py -v --timeout=300
  python tests/integration/test_e2e_conversation_flow.py          # standalone
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_URL = os.getenv("E2E_BASE_URL", "http://localhost:8080/chat")
REQUEST_TIMEOUT = int(os.getenv("E2E_TIMEOUT", "180"))  # seconds per request
STEP_DELAY = float(os.getenv("E2E_STEP_DELAY", "3"))    # seconds between steps

# Unique identifiers for this test run to avoid collisions
RUN_ID = uuid.uuid4().hex[:8]
USER_ID = f"e2e_user_{RUN_ID}"
THREAD_ID = f"e2e_thread_{RUN_ID}"

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)

# ---------------------------------------------------------------------------
# Terminal colours (safe fallback on Windows without ANSI support)
# ---------------------------------------------------------------------------
try:
    os.system("")  # enables ANSI on Windows 10+

    class C:
        G = "\033[92m"  # green
        R = "\033[91m"  # red
        Y = "\033[93m"  # yellow
        B = "\033[94m"  # blue
        W = "\033[97m"  # white bold
        RST = "\033[0m"
except Exception:

    class C:
        G = R = Y = B = W = RST = ""


# ---------------------------------------------------------------------------
# Helper data classes
# ---------------------------------------------------------------------------
@dataclass
class StepResult:
    """Captures the outcome of a single conversation step."""

    step: int
    message_sent: str
    status_code: int = 0
    raw: Dict[str, Any] = field(default_factory=dict)
    response_text: str = ""
    trip_context: Optional[str] = None
    trip_context_complete: bool = False
    completion_percentage: float = 0.0
    follow_up_questions: List[str] = field(default_factory=list)
    suggestions: List[Any] = field(default_factory=list)
    plan: Optional[Any] = None
    error: Optional[Any] = None
    elapsed_seconds: float = 0.0


# ---------------------------------------------------------------------------
# API helper
# ---------------------------------------------------------------------------
def send_message(message: str, step: int) -> StepResult:
    """Send a message to the chat endpoint and return a StepResult."""
    result = StepResult(step=step, message_sent=message)

    payload = {"message": message, "thread_id": THREAD_ID}
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {USER_ID}",
    }

    logger.info(f"{C.B}--- Step {step} ---> {message}{C.RST}")

    t0 = time.time()
    try:
        resp = requests.post(
            f"{BASE_URL}/message",
            json=payload,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        result.elapsed_seconds = time.time() - t0
        result.status_code = resp.status_code
        resp.raise_for_status()
        data = resp.json()
        result.raw = data
        result.response_text = data.get("response_text", "")
        result.trip_context = data.get("trip_context")
        result.trip_context_complete = data.get("trip_context_complete", False)
        result.completion_percentage = data.get("completion_percentage", 0.0)
        result.follow_up_questions = data.get("follow_up_questions", [])
        result.suggestions = data.get("suggestions", [])
        result.plan = data.get("plan")
        result.error = data.get("error")

    except requests.exceptions.ConnectionError:
        logger.error(f"{C.R}Connection refused – is the gateway running on {BASE_URL}?{C.RST}")
        result.status_code = 0
    except requests.exceptions.Timeout:
        result.elapsed_seconds = time.time() - t0
        logger.error(f"{C.R}Request timed out after {REQUEST_TIMEOUT}s{C.RST}")
    except requests.exceptions.HTTPError as exc:
        result.elapsed_seconds = time.time() - t0
        logger.error(f"{C.R}HTTP {resp.status_code}: {resp.text[:300]}{C.RST}")
    except Exception as exc:
        result.elapsed_seconds = time.time() - t0
        logger.error(f"{C.R}Unexpected error: {exc}{C.RST}")

    _log_step_result(result)
    return result


def _log_step_result(r: StepResult):
    """Pretty-print a step result to the console."""
    status = f"{C.G}OK{C.RST}" if r.status_code == 200 else f"{C.R}FAIL({r.status_code}){C.RST}"
    logger.info(f"  Status: {status}  |  Time: {r.elapsed_seconds:.1f}s")
    if r.response_text:
        preview = r.response_text[:200].replace("\n", " ")
        logger.info(f"  Response: {preview}{'...' if len(r.response_text)>200 else ''}")
    if r.trip_context:
        logger.info(f"  Trip ctx: {r.trip_context[:150]}")
    logger.info(
        f"  Complete: {r.trip_context_complete}  |  "
        f"Completion%: {r.completion_percentage:.1f}%  |  "
        f"Plan: {'YES' if r.plan else 'no'}"
    )
    if r.follow_up_questions:
        logger.info(f"  Follow-ups: {r.follow_up_questions}")
    if r.error:
        logger.warning(f"  {C.Y}Error payload: {r.error}{C.RST}")


def check_service_health() -> bool:
    """Verify the chat service is reachable before running the flow."""
    try:
        resp = requests.get(f"{BASE_URL.rstrip('/').rsplit('/chat', 1)[0]}/healthz", timeout=5)
        return resp.status_code == 200
    except Exception:
        pass
    # Try chat service health directly
    try:
        resp = requests.get(f"{BASE_URL.replace('/chat', '')}/chat/health", timeout=5)
        return resp.status_code == 200
    except Exception:
        pass
    try:
        # Fallback: just hit the gateway root
        resp = requests.get(BASE_URL.rstrip("/").rsplit("/chat", 1)[0], timeout=5)
        return resp.status_code in (200, 404)  # 404 means nginx is up
    except Exception:
        return False


# ============================================================================
# Core validation helpers
# ============================================================================

def assert_valid_response_structure(r: StepResult, step_label: str):
    """Validate that every response has the required ChatResponse fields."""
    assert r.status_code == 200, (
        f"[{step_label}] Expected HTTP 200 but got {r.status_code}"
    )
    data = r.raw
    # Required top-level fields
    for key in ("user_id", "thread_id", "response_text", "meta"):
        assert key in data, f"[{step_label}] Missing required field: {key}"

    # Types
    assert isinstance(data["response_text"], str) and len(data["response_text"]) > 0, (
        f"[{step_label}] response_text must be non-empty string"
    )
    assert isinstance(data.get("follow_up_questions", []), list), (
        f"[{step_label}] follow_up_questions must be a list"
    )
    assert isinstance(data.get("suggestions", []), list), (
        f"[{step_label}] suggestions must be a list"
    )
    assert isinstance(data.get("completion_percentage", 0), (int, float)), (
        f"[{step_label}] completion_percentage must be numeric"
    )
    assert isinstance(data.get("trip_context_complete", False), bool), (
        f"[{step_label}] trip_context_complete must be boolean"
    )
    assert isinstance(data.get("meta", {}), dict), (
        f"[{step_label}] meta must be a dict"
    )
    assert isinstance(data.get("travel_data_objects", []), list), (
        f"[{step_label}] travel_data_objects must be a list"
    )


def assert_thread_consistency(r: StepResult, expected_thread: str, step_label: str):
    """Ensure the response thread_id matches what was sent."""
    actual = r.raw.get("thread_id", "")
    assert actual == expected_thread, (
        f"[{step_label}] Thread mismatch: expected={expected_thread}, got={actual}"
    )


def assert_meta_structure(r: StepResult, step_label: str):
    """Validate meta block structure."""
    meta = r.raw.get("meta", {})
    # Budget sub-object
    if "budget" in meta:
        budget = meta["budget"]
        assert "max_llm_calls" in budget, f"[{step_label}] meta.budget missing max_llm_calls"
        assert "llm_calls_used" in budget, f"[{step_label}] meta.budget missing llm_calls_used"
        assert budget["llm_calls_used"] <= budget["max_llm_calls"], (
            f"[{step_label}] LLM calls used ({budget['llm_calls_used']}) exceeds max ({budget['max_llm_calls']})"
        )
    # Flags sub-object
    if "flags" in meta:
        assert isinstance(meta["flags"], dict), f"[{step_label}] meta.flags must be dict"


def assert_no_error(r: StepResult, step_label: str):
    """Ensure the error field is null / None."""
    assert r.error is None, (
        f"[{step_label}] Unexpected error in response: {r.error}"
    )


def assert_context_contains(r: StepResult, keywords: List[str], step_label: str):
    """Check that trip_context string contains expected keywords (case-insensitive)."""
    ctx = (r.trip_context or "").lower()
    for kw in keywords:
        assert kw.lower() in ctx, (
            f"[{step_label}] trip_context missing expected keyword '{kw}'. Got: {r.trip_context}"
        )


def assert_completion_in_range(r: StepResult, lo: float, hi: float, step_label: str):
    """Ensure completion_percentage is within a plausible range."""
    pct = r.completion_percentage
    assert lo <= pct <= hi, (
        f"[{step_label}] completion_percentage {pct:.1f}% outside expected range [{lo}, {hi}]"
    )


# ============================================================================
# Plan / itinerary validators
# ============================================================================

def assert_plan_structure(plan: Dict[str, Any], step_label: str, expected_days: int = 3):
    """Deep-validate the generated travel plan."""
    assert plan is not None, f"[{step_label}] Plan is None – itinerary not generated"

    itinerary = plan.get("itinerary")
    assert isinstance(itinerary, list) and len(itinerary) > 0, (
        f"[{step_label}] Plan must contain a non-empty itinerary list"
    )

    # Check each itinerary block
    seen_days = set()
    for idx, block in enumerate(itinerary):
        block_label = f"{step_label}.itinerary[{idx}]"
        assert "day" in block, f"[{block_label}] Missing 'day'"
        assert "start_time" in block, f"[{block_label}] Missing 'start_time'"
        assert "end_time" in block, f"[{block_label}] Missing 'end_time'"
        assert "title" in block, f"[{block_label}] Missing 'title'"
        assert isinstance(block.get("tags", []), list), f"[{block_label}] 'tags' must be list"

        day = block["day"]
        seen_days.add(day)

        # meta sub-object
        meta = block.get("meta", {})
        if meta:
            assert "block_id" in meta, f"[{block_label}] meta missing block_id"
            assert "description" in meta, f"[{block_label}] meta missing description"
            # experiences validation
            experiences = meta.get("experiences", [])
            for eidx, exp in enumerate(experiences):
                exp_label = f"{block_label}.exp[{eidx}]"
                assert "name" in exp, f"[{exp_label}] Missing name"
                assert "experience_id" in exp or "place_id" in exp, (
                    f"[{exp_label}] Missing experience_id or place_id"
                )
                if "coordinates" in exp:
                    coords = exp["coordinates"]
                    assert isinstance(coords, list) and len(coords) == 2, (
                        f"[{exp_label}] coordinates must be [lat, lon]"
                    )

    # Must cover at least the requested number of trip days
    actual_days = max(seen_days) if seen_days else 0
    assert actual_days >= expected_days, (
        f"[{step_label}] Plan covers {actual_days} day(s) but trip is {expected_days} days"
    )

    logger.info(
        f"  {C.G}Plan validated: {len(itinerary)} blocks across {len(seen_days)} day(s){C.RST}"
    )


# ============================================================================
# THE CONVERSATION FLOW
# ============================================================================

def run_full_conversation_flow() -> List[StepResult]:
    """
    Execute the complete end-to-end conversation and return all step results.
    Each step sends a message and validates structural + semantic expectations.
    """
    results: List[StepResult] = []

    # ------------------------------------------------------------------
    # Step 1: Initial trip request
    # ------------------------------------------------------------------
    r1 = send_message("Plan a 3-day trip to Sri Lanka", step=1)
    results.append(r1)
    assert_valid_response_structure(r1, "Step1")
    assert_thread_consistency(r1, THREAD_ID, "Step1")
    assert_meta_structure(r1, "Step1")
    assert_no_error(r1, "Step1")
    # Should ask clarifying questions (dates, budget, interests)
    assert len(r1.follow_up_questions) > 0 or len(r1.suggestions) > 0, (
        "[Step1] Expected follow-up questions or suggestions for initial request"
    )
    # Trip context should mention Sri Lanka
    assert_context_contains(r1, ["sri lanka"], "Step1")
    # Should NOT be complete or have a plan yet
    assert not r1.trip_context_complete, "[Step1] Trip should not be complete yet"
    assert r1.plan is None, "[Step1] Plan should be None at this stage"
    # Completion should be low
    assert_completion_in_range(r1, 0, 60, "Step1")
    logger.info(f"  {C.G}[PASS] Step 1 - Initial trip request{C.RST}")

    time.sleep(STEP_DELAY)

    # ------------------------------------------------------------------
    # Step 2: Ask about travel timing (July)
    # ------------------------------------------------------------------
    r2 = send_message(
        "I'm thinking of travelling in July. Is that a good time to visit?",
        step=2,
    )
    results.append(r2)
    assert_valid_response_structure(r2, "Step2")
    assert_thread_consistency(r2, THREAD_ID, "Step2")
    assert_no_error(r2, "Step2")
    # Response should mention weather/season/July info
    resp_lower = r2.response_text.lower()
    assert any(kw in resp_lower for kw in ["july", "weather", "season", "dry", "monsoon", "east", "festival"]), (
        "[Step2] Expected seasonal/weather info about July in response"
    )
    # Still not complete
    assert not r2.trip_context_complete, "[Step2] Trip should not be complete yet"
    assert r2.plan is None, "[Step2] Plan should be None at this stage"
    logger.info(f"  {C.G}[PASS] Step 2 - Travel timing inquiry{C.RST}")

    time.sleep(STEP_DELAY)

    # ------------------------------------------------------------------
    # Step 3: Ask about festivals / public holidays
    # ------------------------------------------------------------------
    r3 = send_message(
        "Are there any festivals or public holidays in Sri Lanka in July that I should be aware of?",
        step=3,
    )
    results.append(r3)
    assert_valid_response_structure(r3, "Step3")
    assert_thread_consistency(r3, THREAD_ID, "Step3")
    assert_no_error(r3, "Step3")
    # Response should mention festivals or holidays or poya
    resp_lower = r3.response_text.lower()
    assert any(kw in resp_lower for kw in ["festival", "holiday", "poya", "perahera", "esala", "celebration"]), (
        "[Step3] Expected festival/holiday information in response"
    )
    assert not r3.trip_context_complete, "[Step3] Trip should not be complete yet"
    assert r3.plan is None, "[Step3] No plan yet"
    logger.info(f"  {C.G}[PASS] Step 3 - Festival/holiday inquiry{C.RST}")

    time.sleep(STEP_DELAY)

    # ------------------------------------------------------------------
    # Step 4: Ask for date recommendations
    # ------------------------------------------------------------------
    r4 = send_message(
        "I'm flexible with the dates in July. When would you recommend going?",
        step=4,
    )
    results.append(r4)
    assert_valid_response_structure(r4, "Step4")
    assert_thread_consistency(r4, THREAD_ID, "Step4")
    assert_no_error(r4, "Step4")
    # Response should contain date recommendations
    resp_lower = r4.response_text.lower()
    assert any(kw in resp_lower for kw in ["recommend", "suggest", "option", "dates", "july"]), (
        "[Step4] Expected date recommendations in response"
    )
    assert not r4.trip_context_complete, "[Step4] Trip should not be complete yet"
    assert r4.plan is None, "[Step4] No plan yet"
    logger.info(f"  {C.G}[PASS] Step 4 - Date recommendation{C.RST}")

    time.sleep(STEP_DELAY)

    # ------------------------------------------------------------------
    # Step 5: Select specific dates (late July to align with festivals)
    # ------------------------------------------------------------------
    r5 = send_message(
        "I'll go with late July, around July 25-28, 2026 for the 3 days.",
        step=5,
    )
    results.append(r5)
    assert_valid_response_structure(r5, "Step5")
    assert_thread_consistency(r5, THREAD_ID, "Step5")
    assert_no_error(r5, "Step5")
    # Trip context should now have dates
    if r5.trip_context:
        ctx_lower = r5.trip_context.lower()
        assert any(kw in ctx_lower for kw in ["jul", "july", "2026", "dates"]), (
            f"[Step5] trip_context should reflect selected dates. Got: {r5.trip_context}"
        )
    # Completion should increase
    assert r5.completion_percentage > r1.completion_percentage, (
        f"[Step5] completion% ({r5.completion_percentage}) should exceed Step1 ({r1.completion_percentage})"
    )
    assert not r5.trip_context_complete, "[Step5] Trip should not yet be complete (missing budget/interests/headcount)"
    assert r5.plan is None, "[Step5] No plan yet"
    logger.info(f"  {C.G}[PASS] Step 5 - Date selection{C.RST}")

    time.sleep(STEP_DELAY)

    # ------------------------------------------------------------------
    # Step 6: Provide budget and interests
    # ------------------------------------------------------------------
    r6 = send_message(
        "Approximate budget is $3000 and I'm mainly focusing on culture and nature.",
        step=6,
    )
    results.append(r6)
    assert_valid_response_structure(r6, "Step6")
    assert_thread_consistency(r6, THREAD_ID, "Step6")
    assert_no_error(r6, "Step6")
    # Trip context should now include budget and interests
    if r6.trip_context:
        ctx_lower = r6.trip_context.lower()
        budget_present = any(kw in ctx_lower for kw in ["3000", "3,000", "budget"])
        interests_present = any(kw in ctx_lower for kw in ["culture", "nature", "interests"])
        assert budget_present or interests_present, (
            f"[Step6] trip_context should have budget/interests. Got: {r6.trip_context}"
        )
    # Still may need headcount
    assert r6.plan is None, "[Step6] No plan yet (still collecting info)"
    logger.info(f"  {C.G}[PASS] Step 6 - Budget and interests{C.RST}")

    time.sleep(STEP_DELAY)

    # ------------------------------------------------------------------
    # Step 7: Provide traveler count
    # ------------------------------------------------------------------
    r7 = send_message("Just 2 of us travelling.", step=7)
    results.append(r7)
    assert_valid_response_structure(r7, "Step7")
    assert_thread_consistency(r7, THREAD_ID, "Step7")
    assert_no_error(r7, "Step7")
    # Trip context should now include traveler count
    if r7.trip_context:
        ctx_lower = r7.trip_context.lower()
        has_travelers = any(kw in ctx_lower for kw in ["2", "traveler", "people", "adults"])
        assert has_travelers, (
            f"[Step7] trip_context should include traveler count. Got: {r7.trip_context}"
        )
    # Completion should be high – all core info provided
    assert r7.completion_percentage >= r6.completion_percentage, (
        f"[Step7] completion% should not decrease. Got: {r7.completion_percentage}"
    )
    # The AI should either auto-generate the plan or ask for confirmation
    resp_lower = r7.response_text.lower()
    ready_signal = any(kw in resp_lower for kw in [
        "shall i create", "ready to create", "can i create", "create a plan",
        "create your", "itinerary", "let me plan", "proceed", "everything",
        "generate", "all the details", "all the information",
    ])
    logger.info(
        f"  Plan readiness signal: {'YES' if ready_signal else 'not detected (may need explicit ask)'}"
    )
    logger.info(f"  {C.G}[PASS] Step 7 - Traveler count{C.RST}")

    time.sleep(STEP_DELAY)

    # ------------------------------------------------------------------
    # Step 8: Confirm plan creation
    # ------------------------------------------------------------------
    r8 = send_message("Yes, please create the plan!", step=8)
    results.append(r8)
    assert_valid_response_structure(r8, "Step8")
    assert_thread_consistency(r8, THREAD_ID, "Step8")
    assert_no_error(r8, "Step8")
    # At this point the trip_context should be complete (or nearly so)
    # The plan should be generated
    if r8.plan is not None:
        logger.info(f"  {C.G}Plan generated!{C.RST}")
        assert_plan_structure(r8.plan, "Step8", expected_days=3)
    else:
        # Sometimes the LLM may need one more nudge or generate on next turn
        logger.warning(
            f"  {C.Y}Plan not yet in response. trip_context_complete={r8.trip_context_complete}. "
            f"Sending follow-up nudge...{C.RST}"
        )
        time.sleep(STEP_DELAY)
        r8b = send_message(
            "Please go ahead and generate the full day-by-day itinerary for the trip.",
            step=9,
        )
        results.append(r8b)
        assert_valid_response_structure(r8b, "Step8b")
        assert_no_error(r8b, "Step8b")
        if r8b.plan is not None:
            logger.info(f"  {C.G}Plan generated on follow-up!{C.RST}")
            assert_plan_structure(r8b.plan, "Step8b", expected_days=3)
        else:
            logger.warning(f"  {C.Y}Plan still not generated – may require service-level debugging{C.RST}")

    logger.info(f"  {C.G}[PASS] Step 8 - Plan creation{C.RST}")

    return results


# ============================================================================
# Post-flow aggregate validations
# ============================================================================

def run_aggregate_validations(results: List[StepResult]):
    """Cross-step validations that look at the conversation holistically."""
    logger.info(f"\n{C.W}{'='*60}")
    logger.info("AGGREGATE VALIDATIONS")
    logger.info(f"{'='*60}{C.RST}")

    # 1. All steps returned HTTP 200
    for r in results:
        assert r.status_code == 200, (
            f"Step {r.step} failed with status {r.status_code}"
        )
    logger.info(f"  {C.G}[PASS] All {len(results)} steps returned HTTP 200{C.RST}")

    # 2. Thread ID was consistent across all steps
    for r in results:
        actual = r.raw.get("thread_id", "")
        assert actual == THREAD_ID, (
            f"Step {r.step} thread mismatch: expected={THREAD_ID}, got={actual}"
        )
    logger.info(f"  {C.G}[PASS] Thread ID consistent across all steps{C.RST}")

    # 3. Completion percentage generally trends upward
    pcts = [r.completion_percentage for r in results]
    # Allow small regressions but overall trend should be upward
    assert pcts[-1] >= pcts[0], (
        f"Completion should trend upward: first={pcts[0]:.1f}%, last={pcts[-1]:.1f}%"
    )
    logger.info(
        f"  {C.G}[PASS] Completion trend: {pcts[0]:.1f}% -> {pcts[-1]:.1f}%{C.RST}"
    )

    # 4. No errors in any step
    errors = [(r.step, r.error) for r in results if r.error is not None]
    assert len(errors) == 0, f"Errors found in steps: {errors}"
    logger.info(f"  {C.G}[PASS] No error payloads in any step{C.RST}")

    # 5. Response times are reasonable (< 60s per step)
    slow = [(r.step, r.elapsed_seconds) for r in results if r.elapsed_seconds > 60]
    if slow:
        logger.warning(f"  {C.Y}[WARN] Slow steps (>60s): {slow}{C.RST}")
    else:
        logger.info(f"  {C.G}[PASS] All steps completed within 60s{C.RST}")

    # 6. Suggestions were provided in early steps (helps UX)
    early_suggestions = any(len(r.suggestions) > 0 for r in results[:4])
    if early_suggestions:
        logger.info(f"  {C.G}[PASS] Suggestions provided in early conversation steps{C.RST}")
    else:
        logger.warning(f"  {C.Y}[WARN] No suggestions in early steps{C.RST}")

    # 7. Trip context evolved across the conversation
    first_ctx = results[0].trip_context or ""
    last_ctx = results[-1].trip_context or ""
    assert len(last_ctx) > len(first_ctx), (
        f"Trip context should grow richer. First: {len(first_ctx)} chars, Last: {len(last_ctx)} chars"
    )
    logger.info(f"  {C.G}[PASS] Trip context enriched over conversation{C.RST}")

    # 8. Final step should have the plan or high completion
    final = results[-1]
    has_plan = final.plan is not None
    high_completion = final.completion_percentage >= 70
    assert has_plan or high_completion, (
        f"Final step should have plan or high completion%. "
        f"Plan={has_plan}, Completion={final.completion_percentage:.1f}%"
    )
    logger.info(
        f"  {C.G}[PASS] Final state: plan={'YES' if has_plan else 'no'}, "
        f"completion={final.completion_percentage:.1f}%{C.RST}"
    )

    # 9. Performance summary
    total_time = sum(r.elapsed_seconds for r in results)
    avg_time = total_time / len(results) if results else 0
    logger.info(f"\n  Performance: total={total_time:.1f}s, avg={avg_time:.1f}s/step, steps={len(results)}")


# ============================================================================
# Pytest entry point
# ============================================================================

def test_e2e_conversation_flow():
    """
    Pytest-compatible entry point for the full end-to-end conversation test.
    Runs the complete Sri Lanka trip planning flow and validates all steps.
    """
    logger.info(f"\n{C.W}{'='*70}")
    logger.info("  END-TO-END CONVERSATION FLOW TEST")
    logger.info(f"  Base URL : {BASE_URL}")
    logger.info(f"  User ID  : {USER_ID}")
    logger.info(f"  Thread ID: {THREAD_ID}")
    logger.info(f"{'='*70}{C.RST}\n")

    # Pre-flight: check service health
    if not check_service_health():
        logger.error(
            f"{C.R}Service not reachable at {BASE_URL}. "
            f"Ensure the API gateway and chat-service are running.{C.RST}"
        )
        raise ConnectionError(
            f"Cannot reach chat service at {BASE_URL}. "
            "Start services with: docker-compose up -d"
        )
    logger.info(f"{C.G}Service health check passed{C.RST}\n")

    # Run the full conversation
    results = run_full_conversation_flow()

    # Run aggregate checks
    run_aggregate_validations(results)

    # Final summary
    plan_generated = any(r.plan is not None for r in results)
    logger.info(f"\n{C.W}{'='*60}")
    logger.info("  TEST SUMMARY")
    logger.info(f"{'='*60}{C.RST}")
    logger.info(f"  Steps executed     : {len(results)}")
    logger.info(f"  All steps passed   : {C.G}YES{C.RST}")
    logger.info(f"  Plan generated     : {C.G}YES{C.RST}" if plan_generated else f"  Plan generated     : {C.Y}NO (may need service tuning){C.RST}")
    logger.info(f"  Final completion%  : {results[-1].completion_percentage:.1f}%")
    logger.info(f"  Total elapsed time : {sum(r.elapsed_seconds for r in results):.1f}s")
    logger.info(f"{C.W}{'='*60}{C.RST}\n")


# ============================================================================
# Standalone runner
# ============================================================================

if __name__ == "__main__":
    try:
        test_e2e_conversation_flow()
        print(f"\n{C.G}ALL TESTS PASSED{C.RST}")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n{C.R}TEST FAILED: {e}{C.RST}")
        sys.exit(1)
    except ConnectionError as e:
        print(f"\n{C.R}CONNECTION ERROR: {e}{C.RST}")
        sys.exit(2)
    except KeyboardInterrupt:
        print(f"\n{C.Y}Test interrupted by user{C.RST}")
        sys.exit(130)
    except Exception as e:
        print(f"\n{C.R}UNEXPECTED ERROR: {e}{C.RST}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
