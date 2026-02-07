# chat-service/main.py
from __future__ import annotations

import asyncio
import datetime as _dt
import os
import uuid
import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional, List

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from request_budget import budget_from_env
from cache_layer import Cache, make_cache_key
from tracing import disable_langsmith_if_unconfigured
from circuit_breaker import get_circuit_breaker, CircuitBreakerError, is_quota_error

# -----------------------------
# Logging Configuration
# -----------------------------
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Create logger for this service
logger = logging.getLogger("chat-service")

# Set log levels for different components
logging.getLogger("httpx").setLevel(logging.WARNING)  # Reduce HTTP client noise
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("uvicorn.access").setLevel(logging.WARNING)  # Reduce access log noise

# Disable LangSmith tracing unless explicitly enabled
disable_langsmith_if_unconfigured()

# -----------------------------
# Optional Google client hardening
# -----------------------------
try:
    import google.genai.client as _ggc  # type: ignore

    def _safe_client_del(self):
        try:
            close = getattr(self, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass
        except Exception:
            pass

    if hasattr(_ggc, "Client") and hasattr(_ggc.Client, "__del__"):
        _ggc.Client.__del__ = _safe_client_del  # type: ignore
except Exception:
    pass

try:
    from google.genai._api_client import BaseApiClient  # type: ignore

    async def _safe_aclose(self):
        cli = getattr(self, "_async_httpx_client", None)
        if cli is not None:
            try:
                await cli.aclose()
            except Exception:
                pass

    if hasattr(BaseApiClient, "aclose"):
        BaseApiClient.aclose = _safe_aclose  # type: ignore
except Exception:
    pass


# -----------------------------
# Schemas (lightweight)
# -----------------------------
class ChatInput(BaseModel):
    message: str
    thread_id: Optional[str] = None  # optional, we’ll generate if missing


class ChatResponse(BaseModel):
    """Canonical response schema for clients.

    Primary Fields:
    - `response_text`: The AI assistant's response message
    - `suggestions`: Array of follow-up conversation starters (use this instead of prompt_suggestion)
    - All other fields provide context, metadata, and structured travel data
    
    Note: Duplicate fields (`response`, `text`, `prompt_suggestion`) removed to save bandwidth.
    """

    user_id: str
    thread_id: str

    response_text: str
    
    # Error information (populated when issues occur)
    error: Optional[Dict[str, Any]] = None

    # Optional structured payloads
    travel_data_objects: List[Any] = []
    follow_up_questions: List[str] = []
    trip_context: Optional[str] = None
    trip_context_complete: bool = False
    completion_percentage: float = 0.0

    # Conversation suggestions
    suggestions: List[Any] = []  # Array of conversation starters / next steps
    plan: Optional[Any] = None
    meta: Dict[str, Any] = {}


# -----------------------------
# Orchestrator fallback
# -----------------------------
try:
    from multi_agents import invoke_agent as _base_invoke_agent
    
    async def _invoke_agent(user_id: str, message: str, state: Dict[str, Any], planner_call):
        """Wrapper to match the multi_agents.invoke_agent signature."""
        config_for_this_user = {
            "user_id": user_id,
            "thread_id": state.get("current_thread_id"),
            "experiences": None,  # Travel plan data (to be fetched from planner service)
            "itinerary": None,    # Itinerary data (to be fetched from planner service)
            **state.get("user_config", {})
        }
        
        # ✅ CONTEXT FIX: Inject trip context into message so agent maintains awareness
        # Build context summary from trip_context
        trip_context = state.get("trip_context")
        context_prefix = ""
        trip_context_summary = None  # For follow-up query generation
        
        if trip_context and (trip_context.destination or trip_context.duration_days or trip_context.interests):
            context_parts = []
            if trip_context.destination:
                context_parts.append(f"Destination: {trip_context.destination}")
            if trip_context.duration_days:
                context_parts.append(f"Duration: {trip_context.duration_days} days")
            
            # Add dates if available
            if trip_context.start_date or trip_context.end_date:
                if trip_context.start_date and trip_context.end_date:
                    context_parts.append(f"Dates: {trip_context.start_date} to {trip_context.end_date}")
                elif trip_context.start_date:
                    context_parts.append(f"Start date: {trip_context.start_date}")
            
            # Add budget if available
            if trip_context.budget and trip_context.budget.total:
                context_parts.append(f"Budget: {trip_context.budget.currency} {trip_context.budget.total}")
            
            # Add interests if available
            if trip_context.interests:
                context_parts.append(f"Interests: {', '.join(trip_context.interests[:3])}")  # First 3 interests
            
            if context_parts:
                context_prefix = f"[TRIP CONTEXT: {' | '.join(context_parts)}]\n\n"
                trip_context_summary = ', '.join(context_parts)
        
        # Prepend context to user message
        enhanced_message = context_prefix + message
        
        # Call the real multi-agent system with context-aware message
        raw_llm_response, prompt_list = await _base_invoke_agent(enhanced_message, config_for_this_user, trip_context_summary)
        
        # Return in the format main.py expects
        return {
            "text": raw_llm_response,
            "reply": raw_llm_response,
            "suggestions": prompt_list or [],
            "meta": {}
        }
        
except Exception as e:
    print(f"Failed to import multi_agents: {e}")
    async def _invoke_agent(user_id: str, message: str, state: Dict[str, Any], planner_call):
        """Very small stub if your multi-agent import fails."""
        today = _dt.date.today()
        depart = today + _dt.timedelta(days=7)
        ret = depart + _dt.timedelta(days=3)
        try:
            plan = await planner_call(
                {
                    "user_id": user_id,
                    "origin": state.get("origin"),
                    "destination": state.get("last_city") or "Anuradhapura",
                    "depart_date": depart.isoformat(),
                    "return_date": ret.isoformat(),
                    "pax": 1,
                    "budget": None,
                    "prefs": {},
                    "experience_queries": [],
                }
            )
        except Exception:
            plan = None
        return {"text": "Okay.", "plan": plan, "suggestions": ["Add Nuwara Eliya?", "Show a day-wise plan?"]}


# -----------------------------
# Utility funcs (safe fallbacks)
# -----------------------------
try:
    from utility_funcs import (
        call_get_updated_state,
        save_conversation_thread_to_db,
        fetch_conversation_thread_from_db,
        search_memory_fun,
        add_to_memory_fun,
    )
except Exception:
    async def call_get_updated_state(**kw):
        return kw

    def save_conversation_thread_to_db(**kw):
        pass

    def fetch_conversation_thread_from_db(user_id, thread_id):
        return None

    async def search_memory_fun(queries, user_id, thread_id, top_k=8):
        return {"results": []}

    async def add_to_memory_fun(model_response, user_response, user_id, thread_id, meta=None):
        return {"status": "skipped"}


# -----------------------------
# Downstream Service Client
# -----------------------------
class ServiceClient:
    def __init__(self, base_url: str, default_headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url.rstrip("/")
        self.default_headers = default_headers or {}

    async def post_json(
        self,
        path: str,
        json: Dict[str, Any],
        extra_headers: Optional[Dict[str, str]] = None,
        timeout: Optional[httpx.Timeout] = None,
        retries: int = 2,
        backoff: float = 0.4,
    ):
        url = f"{self.base_url}{path}"
        headers = {**self.default_headers, **(extra_headers or {})}
        timeout = timeout or httpx.Timeout(8.0, connect=2.0)
        last_err: Optional[Exception] = None
        async with httpx.AsyncClient(timeout=timeout) as cli:
            for attempt in range(retries + 1):
                try:
                    r = await cli.post(url, json=json, headers=headers)
                    r.raise_for_status()
                    return r.json()
                except Exception as e:
                    last_err = e
                    await asyncio.sleep(backoff * (2 ** attempt))
        raise HTTPException(
            502, f"downstream_error:{type(last_err).__name__}:{last_err}"
        )


# -----------------------------
# DB layer
# -----------------------------
from db import get_session, ensure_schema  # from your db/session.py
from repo import upsert_conversation, insert_message

# -----------------------------
# Config
# -----------------------------
SERVICE_TOKEN = os.getenv("SERVICE_TOKEN", "internal")

PLANNER_URL = os.getenv("PLANNER_URL", "http://localhost:8005")
planner_client = ServiceClient(
    PLANNER_URL, default_headers={"X-Service-Auth": SERVICE_TOKEN}
)

cache = Cache()

SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "3600"))

ENABLE_MEMORY = (os.getenv("ENABLE_MEMORY", "true").lower() == "true")
MEMORY_TOP_K = int(os.getenv("MEMORY_TOP_K", "8"))

# Optional: run planner calls in background for latency reduction (feature flag)
ENABLE_ASYNC_PLANNER = os.getenv("ENABLE_ASYNC_PLANNER", "false").lower() == "true"

# Database persistence (disabled for now - using in-memory sessions only)
ENABLE_DB_PERSISTENCE = False  # Set to True to enable PostgreSQL persistence

# -----------------------------
# In-memory session state
# -----------------------------
session_states: Dict[str, Dict[str, Any]] = {}
_seen_at: Dict[str, float] = {}


def _touch(uid: str) -> None:
    _seen_at[uid] = asyncio.get_event_loop().time()


def _gc_sessions() -> None:
    now = asyncio.get_event_loop().time()
    expired = [uid for uid, ts in _seen_at.items() if now - ts > SESSION_TTL_SECONDS]
    for uid in expired:
        session_states.pop(uid, None)
        _seen_at.pop(uid, None)


def _ensure_user_session(user_id: str) -> None:
    if user_id not in session_states:
        from conversational_flow import ConversationalFlowManager
        from trip_context import ComprehensiveTripContext
        
        # Create trip_context first
        trip_context = ComprehensiveTripContext()
        
        # Pass the SAME trip_context instance to flow_manager so they share the same object
        session_states[user_id] = {
            "current_thread_id": None,
            "conversation_thread_history": [],
            "user_config": {},
            "parsed": {},
            "trip_context": trip_context,  # Comprehensive trip planning context
            "flow_manager": ConversationalFlowManager(trip_context=trip_context),  # ✅ PASS SAME INSTANCE
        }


def _user_from_auth(authorization: Optional[str]) -> str:
    # swap to real auth mapping later
    return "demo_user" if not authorization else "user_001"


def _merge_structured_fields(
    target: Dict[str, Any], override: Dict[str, Any]
) -> Dict[str, Any]:
    out = dict(target)
    for k in ("origin", "destination", "depart_date", "return_date", "pax", "budget", "prefs"):
        v = (override or {}).get(k)
        if v not in (None, "", {}):
            out[k] = v
    return out


def _format_memory_context(memory_rows: List[Dict[str, Any]], max_chars: int = 2200) -> str:
    """
    Turn vector-search hits into a compact text block the agent can consume.
    Keeps it small to avoid token bloat.
    """
    if not memory_rows:
        return ""

    lines: List[str] = []
    for r in memory_rows:
        role = (r.get("role") or "unknown").strip()
        txt = (r.get("text") or "").strip()
        score = r.get("score")
        if not txt:
            continue
        # keep each hit short
        if len(txt) > 280:
            txt = txt[:280] + "…"
        if isinstance(score, (int, float)):
            lines.append(f"- [{role}] (score={score:.3f}) {txt}")
        else:
            lines.append(f"- [{role}] {txt}")

    block = "Relevant memory (semantic search):\n" + "\n".join(lines)
    if len(block) > max_chars:
        block = block[:max_chars] + "…"
    return block


async def _extract_trip_entities(message: str) -> Dict[str, Any]:
    """
    Extract comprehensive trip planning entities from user message using LLM.
    Returns structured data compatible with ComprehensiveTripContext.
    
    OPTIMIZED: 
    - Caches results to reduce API calls for similar messages (~30% reduction)
    - Uses circuit breaker to prevent quota exhaustion cascades
    """
    # Try cache first (reduces API calls by ~30%)
    # Version 2: Added strict interest validation (only explicit statements)
    cache_key = make_cache_key("entity_extraction_v2", {"msg": message[:200]})  # First 200 chars
    cached = cache.get_json(cache_key)
    if cached is not None:
        logger.debug(f"✅ Entity extraction cache hit (saved 1 API call)")
        return cached
    
    # Check circuit breaker before making API call
    breaker = get_circuit_breaker("entity_extraction")
    if not breaker.can_execute():
        logger.warning(f"⚠️  Circuit breaker open, skipping entity extraction")
        return {}
    
    try:
        from multi_agents import model_chat
    except:
        # If model_chat is not available, skip extraction
        logger.warning("model_chat not available, skipping entity extraction")
        return {}
    
    from datetime import date, datetime
    import json
    
    # Get current date context for accurate date extraction
    current_year = datetime.now().year
    current_month = datetime.now().month
    current_date_str = datetime.now().strftime("%B %d, %Y")
    
    extraction_prompt = f"""Extract trip planning information from this message. Return ONLY valid JSON.

⚠️ IMPORTANT DATE CONTEXT:
- Current date: {current_date_str}
- Current year: {current_year}
- When user mentions months without years (e.g., "April", "Summer"), assume year {current_year} or next occurrence
- NEVER extract dates from past years (e.g., 2024, 2025 when current year is {current_year})

⚠️ CRITICAL DATE EXTRACTION RULES - READ CAREFULLY:
- start_date MUST be null unless the user provides a SPECIFIC DAY NUMBER
- A specific date requires BOTH a month AND a day number (e.g., "May 15", "April 10th", "the 20th")
- DO NOT extract start_date if ONLY a month/season is mentioned
- DO NOT assume the 1st of the month if no day is given
- DO NOT extract dates from exploratory/uncertain language

⚠️ SPECIAL CASE - User Accepting Recommended Dates:
- If user says "I'll go with your primary recommendation", "I'll go with your Primary", "That sounds good", "I'll take that", etc.
- LOOK at the conversation history to find what dates were recommended
- If multiple options (Primary/Alternative), extract the one user selected
- EXTRACT those specific dates as start_date and end_date
- Example 1: Assistant said "🌟 Primary: May 2-5, 2026" and user says "I'll go with your primary recommendation"
  → Extract start_date: "2026-05-02", end_date: "2026-05-05"
- Example 2: Assistant said "Primary: May 2-5, Alternative: May 12-15" and user says "I'll take the alternative"
  → Extract start_date: "2026-05-12", end_date: "2026-05-15"

🚨 CRITICAL: When user says "primary recommendation", look for "Primary recommendation:" in conversation history
- Find the line like "🌟 **Primary recommendation: May 2-5, 2026**"
- Extract THOSE dates (May 2-5), NOT any other dates
- DO NOT make up random dates like April 15-18 if they were never mentioned

✅ EXTRACT start_date (specific dates):
  * "On May 15th" → start_date: "2026-05-15"
  * "Starting April 10" → start_date: "2026-04-10"
  * "I want to travel on the 20th" → start_date: "2026-XX-20" (use context for month)
  * "I'll go with your primary recommendation" (if May 2-5 was recommended) → start_date: "2026-05-02", end_date: "2026-05-05"

❌ DO NOT extract start_date (no specific day):
  * "I'm thinking of May" → start_date: null
  * "Maybe in April" → start_date: null
  * "Planning for summer" → start_date: null
  * "Is May a good time?" → start_date: null
  * "Travelling in May" → start_date: null

⚠️ CRITICAL INTERESTS EXTRACTION RULES - DO NOT INFER:
- ONLY extract interests when user EXPLICITLY states them
- DO NOT infer interests from questions or exploratory messages
- Questions about a topic DO NOT mean interest in that topic

✅ EXTRACT interests (explicit statements):
  * "I'm interested in culture and temples" → interests: ["culture", "history"]
  * "I love wildlife and nature" → interests: ["wildlife", "nature"]
  * "We want adventure activities" → interests: ["adventure"]
  * "Looking for relaxing beach vacation" → interests: ["relaxation", "beach"]

❌ DO NOT extract interests (questions/exploration):
  * "Are there any festivals in May?" → interests: null (just asking, not stating interest)
  * "What's the weather like?" → interests: null (informational question)
  * "Any good restaurants?" → interests: null (unless they say "I love food" or "interested in dining")
  * "Tell me about temples" → interests: null (exploring options, not confirming interest)

Message: "{message}"

Extract any of these fields if mentioned (use null for missing):
{{
  "destination": "city/country name or null",
  "origin": "departure city or null",
  "start_date": "YYYY-MM-DD or null (ONLY if SPECIFIC DATE mentioned, NOT just a month)",
  "end_date": "YYYY-MM-DD or null (ONLY if SPECIFIC DATE mentioned)",
  "duration_days": number or null,
  "budget": number or null,
  "budget_currency": "USD/EUR/GBP/etc or null",
  "num_travelers": number or null,
  "accommodation_type": ["hotel", "boutique", "hostel", "airbnb", "resort", "guesthouse", "homestay"] or null,
  "interests": [
    "nature", "culture", "relaxation", "adventure", "food", "photography", 
    "art", "nightlife", "shopping", "wellness", "sports", "family", 
    "scenic", "local_transport", "meeting_locals", "history", "wildlife", "beach"
  ] or null (⚠️ CRITICAL: ONLY extract if user EXPLICITLY states interest. DO NOT infer from questions like "Are there festivals?" or "What's the weather?". Only extract if user says "I'm interested in...", "I love...", "I want to do..."),
  "dietary_restrictions": ["vegetarian", "vegan", "gluten-free", "halal", "kosher", "nut_allergy", "seafood_allergy", "lactose_intolerant"] or null,
  "activity_pace": "relaxed/moderate/packed or null",
  "must_visit_places": ["place1", "place2"] or null,
  "avoid_places": ["place1"] or null,
  "special_occasion_type": "birthday/anniversary/honeymoon/graduation/reunion or null",
  "activities_per_day": number (1-6) or null
}}

Return ONLY the JSON object, no explanation."""

    try:
        response = await model_chat.ainvoke(extraction_prompt)
        content = response.content if hasattr(response, 'content') else str(response)
        
        # Extract JSON from markdown code blocks
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()
        
        entities = json.loads(content)
        
        # Clean up and validate extracted data
        cleaned = {}
        
        # Simple fields
        for field in ['destination', 'origin', 'budget', 'budget_currency', 
                     'num_travelers', 'duration_days', 'activity_pace',
                     'special_occasion_type', 'activities_per_day']:
            val = entities.get(field)
            if val not in (None, "", "null"):
                cleaned[field] = val
        
        # Date fields - convert to date objects and validate year
        current_year = datetime.now().year
        for date_field in ['start_date', 'end_date']:
            date_str = entities.get(date_field)
            if date_str and date_str != "null":
                try:
                    parsed_date = date.fromisoformat(str(date_str))
                    
                    # ⚠️ VALIDATION: Reject dates that are 1st of the month if message doesn't contain day number
                    # This catches cases where LLM defaulted to 1st when only month was mentioned
                    if parsed_date.day == 1:
                        logger.info(f"🔍 DEBUG: Date is 1st of month, checking message: '{message}'")
                        # Check if message contains any day number references (excluding context words)
                        import re
                        # Look for standalone numbers 1-31 that could be days
                        # Exclude numbers that are clearly years (e.g., 2026)
                        day_pattern = r'\b(1st|first|one|[1-9]|[12][0-9]|3[01])(st|nd|rd|th)?\s*(of)?\s*(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)?'
                        matches = re.findall(day_pattern, message.lower(), re.IGNORECASE)
                        logger.info(f"🔍 DEBUG: Regex matches found: {matches}")
                        
                        # Filter out matches that are years or unrelated numbers
                        has_day_in_message = False
                        for match in matches:
                            number_part = match[0]
                            logger.info(f"🔍 DEBUG: Checking match {match}, number_part={number_part}, has_ordinal={bool(match[1])}, has_month={bool(match[3])}")
                            # If number is followed by a month name or ordinal suffix, it's likely a day
                            if match[1] or match[3]:  # has ordinal (st/nd/rd/th) or month name
                                has_day_in_message = True
                                logger.info(f"🔍 DEBUG: Found valid day reference in match: {match}")
                                break
                        
                        logger.info(f"🔍 DEBUG: has_day_in_message = {has_day_in_message}")
                        if not has_day_in_message:
                            logger.warning(f"⚠️ Rejected date {parsed_date} - defaulted to 1st but no specific day mentioned in message: '{message}'")
                            logger.info(f"🔍 Date field '{date_field}' skipped due to validation")
                            continue  # Skip this date, don't add it to cleaned
                    
                    # ⚠️ CRITICAL: Validate year - must be current year or later
                    if parsed_date.year < current_year:
                        logger.warning(f"⚠️ Extracted date {parsed_date} is in the past (year {parsed_date.year} < {current_year})")
                        logger.warning(f"🔧 Auto-correcting to year {current_year}")
                        # Replace year with current year
                        parsed_date = parsed_date.replace(year=current_year)
                    
                    cleaned[date_field] = parsed_date
                except Exception as e:
                    logger.warning(f"Failed to parse date: {date_str} - {e}")
        
        # List fields - ensure they're lists
        for list_field in ['interests', 'dietary_restrictions', 
                          'must_visit_places', 'avoid_places']:
            val = entities.get(list_field)
            if val and isinstance(val, list) and len(val) > 0:
                # ⚠️ CRITICAL: Validate interests - ONLY add if explicitly stated
                if list_field == 'interests':
                    # Check if message contains explicit interest indicators
                    message_lower = message.lower()
                    explicit_indicators = [
                        "interested in", "interest in", "i love", "i like", "i enjoy",
                        "we love", "we like", "we enjoy", "i want to", "we want to",
                        "looking for", "prefer", "passionate about", "into",
                        "my interest", "our interest", "my passion", "our passion"
                    ]
                    
                    # Check if message is asking a question (indicating exploration, not commitment)
                    question_indicators = ["?", "are there", "is there", "what", "when", "where", "how", "can you", "could you", "tell me", "show me"]
                    is_question = any(indicator in message_lower for indicator in question_indicators)
                    is_explicit_interest = any(indicator in message_lower for indicator in explicit_indicators)
                    
                    if is_question and not is_explicit_interest:
                        # This is a question about something, not an explicit interest statement
                        logger.warning(f"⚠️ Rejected interests {val} - message appears to be a question, not explicit interest statement")
                        logger.info(f"💡 User message: '{message}'")
                        logger.info(f"🔍 is_question={is_question}, is_explicit_interest={is_explicit_interest}")
                        continue  # Skip adding interests
                    
                    if not is_explicit_interest:
                        # No explicit interest indicators found
                        logger.warning(f"⚠️ Rejected interests {val} - no explicit interest indicators found in message")
                        logger.info(f"💡 User message: '{message}'")
                        logger.info(f"🔍 Checked for indicators: {explicit_indicators}")
                        continue  # Skip adding interests
                    
                    logger.info(f"✅ Interests validated: {val} (explicit indicators found)")
                
                cleaned[list_field] = val
        
        # Accommodation type - can be string or list
        acc_type = entities.get('accommodation_type')
        if acc_type:
            if isinstance(acc_type, str):
                cleaned['accommodation_type'] = [acc_type]
            elif isinstance(acc_type, list):
                cleaned['accommodation_type'] = acc_type
        
        logger.info(f"🔍 Extracted entities: {cleaned}")
        
        # Cache the result for 1 hour (reduces repeat API calls)
        cache.set_json(cache_key, cleaned, ttl_seconds=3600)
        logger.debug(f"✅ Entity extraction cached for reuse")
        
        # Record success in circuit breaker
        breaker.record_success()
        
        return cleaned
        
    except Exception as e:
        # Record failure in circuit breaker
        breaker.record_failure(e)
        
        if is_quota_error(e):
            logger.error(f"❌ Quota error in entity extraction: {e}")
        else:
            logger.error(f"Entity extraction failed: {e}")
        
        # Return empty dict if extraction fails
        return {}


# -----------------------------
# FastAPI app (with lifespan)
# -----------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=" * 60)
    logger.info("🚀 Chat Service Starting Up")
    logger.info("=" * 60)
    
    # Initialize PostgreSQL checkpointer for conversation persistence
    logger.info("🔧 Initializing PostgreSQL checkpointer...")
    try:
        from multi_agents import get_checkpointer
        checkpointer = await get_checkpointer()
        logger.info("✅ PostgreSQL checkpointer initialized")
        logger.info("   → Conversations will persist across restarts")
    except Exception as e:
        logger.error(f"❌ Failed to initialize checkpointer: {e}")
        logger.warning("⚠️  Falling back to in-memory storage (data will be lost on restart)")
    
    # Database schema initialization disabled (using in-memory sessions)
    if ENABLE_DB_PERSISTENCE:
        logger.info("📊 Database persistence: ENABLED")
        try:
            await ensure_schema()
            logger.info("✅ Database schema initialized")
        except Exception as e:
            logger.error(f"❌ Database schema initialization failed: {e}")
    else:
        logger.info("📊 Database persistence: DISABLED (using in-memory sessions)")
    
    logger.info(f"💾 Memory service: {'ENABLED' if ENABLE_MEMORY else 'DISABLED'}")
    logger.info(f"⏱️  Session TTL: {SESSION_TTL_SECONDS} seconds")
    logger.info(f"🔗 Planner service: {PLANNER_URL}")
    logger.info("=" * 60)
    logger.info("✅ Chat Service Ready")
    logger.info("=" * 60)
    
    yield
    
    # Graceful shutdown
    logger.info("🛑 Chat Service Shutting Down")
    try:
        from multi_agents import checkpointer
        if checkpointer is not None:
            await checkpointer.aclose()
            logger.info("✅ Database connections closed")
    except Exception as e:
        logger.error(f"⚠️  Error during shutdown: {e}")
    logger.info("✅ Graceful shutdown complete")


app = FastAPI(title="chat-service", version="3.1.0", docs_url="/docs", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/message", response_model=ChatResponse)
async def message(
    payload: ChatInput,
    authorization: Optional[str] = Header(default=None),
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    request: Request = None,
):
    user_id = _user_from_auth(authorization)
    budget = budget_from_env()
    
    logger.info("=" * 60)
    logger.info(f"📨 New Message Request")
    logger.info(f"👤 User: {user_id}")
    logger.info(f"💬 Message: {payload.message[:100]}{'...' if len(payload.message) > 100 else ''}")
    logger.info(f"🔖 Thread ID: {payload.thread_id or 'new'}")
    
    _gc_sessions()
    _touch(user_id)
    _ensure_user_session(user_id)

    # ---- Thread handling: generate if missing
    incoming_thread_id = (payload.thread_id or "").strip()
    current_thread = session_states[user_id]["current_thread_id"]
    thread_id = incoming_thread_id or current_thread or str(uuid.uuid4())
    
    if not incoming_thread_id and not current_thread:
        logger.info(f"🆕 Generated new thread ID: {thread_id}")

    # If switching threads, flush previous in-memory history to your persistence hook (optional)
    if current_thread and thread_id != current_thread:
        logger.info(f"🔄 Switching threads: {current_thread} → {thread_id}")
        try:
            save_conversation_thread_to_db(
                user_id=user_id,
                thread_id=current_thread,
                conversation_history=session_states[user_id]["conversation_thread_history"],
                user_config=session_states[user_id]["user_config"],
            )
        except Exception:
            pass
        
        # ✅ CRITICAL FIX: Reset trip context and flow manager for new thread
        # Each thread represents a separate trip planning conversation
        logger.info(f"🔄 Resetting trip context for new thread")
        from conversational_flow import ConversationalFlowManager
        from trip_context import ComprehensiveTripContext
        
        trip_context = ComprehensiveTripContext()
        session_states[user_id]["trip_context"] = trip_context
        session_states[user_id]["flow_manager"] = ConversationalFlowManager(trip_context=trip_context)
        session_states[user_id]["conversation_thread_history"] = []  # Clear history for new thread
        session_states[user_id]["parsed"] = {}  # Clear parsed data
        logger.info(f"✅ Trip context reset complete for new thread")

    # Bind new current thread and log user message in memory
    session_states[user_id]["current_thread_id"] = thread_id
    session_states[user_id]["conversation_thread_history"].append(
        {"role": "user", "message": payload.message}
    )
    
    logger.info(f"📝 Message added to in-memory history (total: {len(session_states[user_id]['conversation_thread_history'])} messages)")

    # 🚨 CRITICAL FIX: Force date extraction when user accepts recommendation
    # This prevents AI hallucination by extracting dates from conversation history BEFORE invoking AI
    trip_context = session_states[user_id]["trip_context"]
    message_lower = payload.message.lower()
    acceptance_phrases = [
        "i'll go with your primary",
        "i'll go with primary",
        "i'll take your primary",
        "i'll take primary",
        "primary recommendation",
        "go with the primary",
        "choose primary",
        "pick primary",
    ]
    
    if any(phrase in message_lower for phrase in acceptance_phrases):
        logger.warning("🚨 DETECTED: User accepting PRIMARY recommendation - forcing date extraction from history")
        
        # Search conversation history for assistant's primary recommendation
        import re
        from datetime import date as dt_date
        
        for msg in reversed(session_states[user_id]["conversation_thread_history"]):
            if msg.get("role") == "assistant":
                msg_text = msg.get("message", "")
                
                # Look for "Primary recommendation: May 2-5, 2026" or similar patterns
                patterns = [
                    r'(?:🌟\s*)?(?:\*\*)?Primary\s+recommendation:\s*(?:\*\*)?\s*([A-Za-z]+)\s+(\d{1,2})-(\d{1,2}),?\s+(\d{4})',
                    r'(?:🌟\s*)?(?:\*\*)?Primary:\s*(?:\*\*)?\s*([A-Za-z]+)\s+(\d{1,2})-(\d{1,2}),?\s+(\d{4})',
                ]
                
                for pattern in patterns:
                    match = re.search(pattern, msg_text, re.IGNORECASE)
                    if match:
                        month_name, start_day, end_day, year = match.groups()
                        logger.info(f"✅ FOUND Primary recommendation in history: {month_name} {start_day}-{end_day}, {year}")
                        
                        # Parse month name
                        try:
                            from datetime import datetime
                            month_num = datetime.strptime(month_name, "%B").month
                        except:
                            try:
                                month_num = datetime.strptime(month_name, "%b").month
                            except:
                                logger.error(f"❌ Failed to parse month: {month_name}")
                                break
                        
                        # Create date objects
                        try:
                            start_date = dt_date(int(year), month_num, int(start_day))
                            end_date = dt_date(int(year), month_num, int(end_day))
                            
                            # FORCE set these dates in trip_context
                            trip_context.start_date = start_date
                            trip_context.end_date = end_date
                            
                            # Also calculate duration
                            duration = (end_date - start_date).days + 1
                            if not trip_context.duration_days:
                                trip_context.duration_days = duration
                            
                            logger.warning(f"🚨 FORCED dates into trip_context: {start_date} to {end_date}")
                            logger.warning(f"🚨 This ensures AI cannot hallucinate different dates!")
                            
                            # Break after finding and setting dates
                            break
                        except Exception as e:
                            logger.error(f"❌ Failed to create date objects: {e}")
                            break
                
                # If we found and set dates, break the outer loop
                if trip_context.start_date and trip_context.end_date:
                    break

    # ---- Persist USER message to DB (disabled - using in-memory only)
    if ENABLE_DB_PERSISTENCE:
        logger.debug("💾 Persisting user message to database")
        try:
            async with get_session() as s:
                await upsert_conversation(s, thread_id, user_id)
                await insert_message(
                    s,
                    thread_id,
                    "user",
                    payload.message,
                    {"idempotency_key": idempotency_key or "", "source": "api"},
                )
                await s.commit()
                logger.debug("✅ User message persisted to database")
        except Exception as e:
            logger.error(f"❌ Database error (user msg): {e}")

    # ---- Pull semantic memory BEFORE invoking agent
    memory_results: List[Dict[str, Any]] = []
    memory_context_text: str = ""
    if ENABLE_MEMORY:
        logger.info("🧠 Searching semantic memory...")
        try:
            mem_cache_key = make_cache_key(
                "memory_search",
                {"user_id": user_id, "thread_id": thread_id, "q": payload.message, "top_k": MEMORY_TOP_K},
            )
            mem = cache.get_json(mem_cache_key)
            if mem is None:
                mem = await search_memory_fun([payload.message], user_id, thread_id, top_k=MEMORY_TOP_K)
                cache.set_json(mem_cache_key, mem, ttl_seconds=180)
            memory_results = (mem or {}).get("results", []) or []
            memory_context_text = _format_memory_context(memory_results)
            logger.info(f"✅ Found {len(memory_results)} relevant memories")
        except Exception as e:
            logger.warning(f"⚠️  Memory search failed: {e}")
            memory_results = []
            memory_context_text = ""
            memory_results = []
            memory_context_text = ""

    # ---- Extract trip entities and update comprehensive trip context
    flow_manager = session_states[user_id].get("flow_manager")
    trip_context = session_states[user_id].get("trip_context")
    
    if flow_manager and trip_context:
        logger.info("🎯 Extracting trip entities and updating context...")
        try:
            # Count entity extraction as a budgeted LLM call (it may call LLM internally).
            if budget.allow(1):
                budget.consume(1)
                entities = await _extract_trip_entities(payload.message)
                logger.info(f"🔍 Entities extracted: {entities}")
            else:
                logger.warning("⚠️  Budget exceeded: skipping entity extraction")
                entities = {}
            
            # Process user message and update context
            update_result = flow_manager.process_user_message(payload.message, entities)
            
            if update_result['updated_fields']:
                logger.info(f"✅ Updated fields: {', '.join(update_result['updated_fields'])}")
                logger.info(f"📊 Trip completion: {update_result['completion']:.1f}%")
                # Log current trip_context values
                logger.info(f"🔍 trip_context.destination: {trip_context.destination}")
                logger.info(f"🔍 trip_context.duration_days: {trip_context.duration_days}")
                logger.info(f"🔍 trip_context.completion_percentage: {trip_context.completion_percentage}")
            else:
                logger.debug("ℹ️  No new trip information extracted")
                
        except Exception as e:
            logger.warning(f"⚠️  Entity extraction/context update failed: {e}")

    # ---- Define planner call wrapper
    async def _planner_call(planner_payload: Dict[str, Any]) -> Dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        plan_cache_key = make_cache_key(
            "planner_plan_experience",
            {"user_id": user_id, "thread_id": thread_id, "payload": planner_payload},
        )
        cached_plan = cache.get_json(plan_cache_key)
        if cached_plan is not None:
            return cached_plan

        plan = await planner_client.post_json(
            "/plan_experience", planner_payload, extra_headers=headers
        )
        cache.set_json(plan_cache_key, plan, ttl_seconds=300)
        return plan

    # ---- Build updated state for agent
    logger.info("🤖 Invoking multi-agent system...")
    updated_state = {
        "user_id": user_id,
        "current_thread_id": thread_id,
        "user_config": session_states[user_id]["user_config"],
        "history": session_states[user_id]["conversation_thread_history"],
        "trip_context": session_states[user_id]["trip_context"],  # Include trip context for continuity
        # memory payload (structured + compact text)
        "memory_context": memory_results,
        "memory_context_text": memory_context_text,
    }

    # ---- Invoke agent with error handling
    error_info = None
    try:
        agent_result: Dict[str, Any] = await _invoke_agent(
            user_id=user_id, message=payload.message, state=updated_state, planner_call=_planner_call
        )
        logger.info(f"✅ Agent response received")
        logger.debug(f"Agent result keys: {list(agent_result.keys())}")
    except Exception as e:
        logger.error(f"❌ Agent invocation failed: {e}", exc_info=True)
        
        # Provide friendly fallback response
        agent_result = {
            "text": "I apologize, but I encountered an issue processing your request. Could you please try rephrasing your question or provide more details about your travel plans?",
            "suggestions": [
                "Where would you like to go? 🌍",
                "How many days do you have for your trip? 📅",
                "What are your main interests? (beaches, culture, adventure, etc.)",
                "What's your approximate budget? 💰"
            ]
        }
        
        # Capture error details for debugging
        error_info = {
            "type": "agent_error",
            "message": str(e),
            "code": "AGENT_INVOCATION_FAILED",
            "timestamp": _dt.datetime.utcnow().isoformat()
        }

    # Merge parsed structured fields (if present)
    if "parsed" in agent_result:
        session_states[user_id]["parsed"] = _merge_structured_fields(
            session_states[user_id]["parsed"], agent_result["parsed"]
        )
        logger.debug(f"📋 Merged parsed fields: {list(agent_result['parsed'].keys())}")

    # If agent returned a planner request, call planner and attach
    if "planner_request" in agent_result and isinstance(agent_result["planner_request"], dict):
        logger.info(f"📞 Agent requested planner call")
        try:
            if ENABLE_ASYNC_PLANNER:
                req_payload = agent_result["planner_request"]
                logger.info("⏳ Async planner enabled: scheduling background planner call")

                async def _bg() -> None:
                    try:
                        plan = await _planner_call(req_payload)
                        agent_result["plan"] = plan
                        logger.info("✅ Background planner call successful")
                    except Exception as e:
                        logger.warning(f"⚠️  Background planner call failed: {e}")

                asyncio.create_task(_bg())
                agent_result["plan"] = {
                    "status": "pending",
                    "message": "Planner is generating results asynchronously.",
                }
            else:
                plan = await _planner_call(agent_result["planner_request"])
                agent_result["plan"] = plan
                logger.info(f"✅ Planner call successful")
        except Exception as e:
            logger.warning(f"⚠️  Planner call failed: {e}")
            pass

    # Compose assistant text
    text = agent_result.get("text") or agent_result.get("reply") or "Okay."
    session_states[user_id]["conversation_thread_history"].append(
        {"role": "assistant", "message": text}
    )
    logger.info(f"💬 Assistant response: {text[:100]}{'...' if len(text) > 100 else ''}")

    # ⚠️ CRITICAL FIX: Extract dates from AI's own response when confirming user acceptance
    # This handles cases like "I'll go with your primary recommendation"
    # where the user message doesn't contain dates, but the AI response does
    try:
        import re
        from datetime import datetime as dt
        
        # Check if this is a date confirmation response
        confirmation_patterns = [
            r"Let's proceed with \*\*(.+?)\*\*",  # "Let's proceed with **May 2-5, 2026**"
            r"Perfect! .+?with \*\*(.+?)\*\*",    # "Perfect! ... with **May 2-5, 2026**"
            r"Excellent! .+?with \*\*(.+?)\*\*",  # "Excellent! ... with **May 2-5, 2026**"
        ]
        
        date_text = None
        for pattern in confirmation_patterns:
            match = re.search(pattern, text)
            if match:
                date_text = match.group(1)
                break
        
        if date_text:
            # Try to parse date range like "May 2-5, 2026" or "April 15-18, 2026"
            date_range_pattern = r'([A-Za-z]+)\s+(\d{1,2})-(\d{1,2}),?\s+(\d{4})'
            range_match = re.search(date_range_pattern, date_text)
            
            if range_match:
                month_name, start_day, end_day, year = range_match.groups()
                
                # Parse month name to number
                try:
                    month_num = dt.strptime(month_name, "%B").month
                except:
                    try:
                        month_num = dt.strptime(month_name, "%b").month
                    except:
                        month_num = None
                
                if month_num:
                    start_date_str = f"{year}-{month_num:02d}-{int(start_day):02d}"
                    end_date_str = f"{year}-{month_num:02d}-{int(end_day):02d}"
                    
                    # Update trip context if dates not already set
                    if not trip_context.start_date or not trip_context.end_date:
                        from datetime import date
                        trip_context.start_date = date.fromisoformat(start_date_str)
                        trip_context.end_date = date.fromisoformat(end_date_str)
                        
                        # Also calculate duration
                        duration = (trip_context.end_date - trip_context.start_date).days + 1
                        if not trip_context.duration_days:
                            trip_context.duration_days = duration
                        
                        logger.info(f"✅ Extracted dates from AI response: {start_date_str} to {end_date_str}")
                        logger.info(f"📅 Trip context updated with confirmed dates")
    except Exception as e:
        logger.warning(f"⚠️ Date extraction from AI response failed: {e}")
        # Don't fail the request if date extraction fails
        pass

    # ---- Persist ASSISTANT message to DB (disabled - using in-memory only)
    if ENABLE_DB_PERSISTENCE:
        try:
            logger.debug(f"💾 Persisting assistant message to database...")
            async with get_session() as s:
                await upsert_conversation(s, thread_id, user_id)
                await insert_message(
                    s,
                    thread_id,
                    "assistant",
                    text,
                    {
                        "plan": bool(agent_result.get("plan")),
                        "idempotency_key": idempotency_key or "",
                        "source": "api",
                    },
                )
                await s.commit()
            logger.debug(f"✅ Assistant message persisted")
        except Exception as e:
            logger.error(f"❌ Database error (assistant msg): {e}")

    # ---- Store this turn into Memory DB (async best-effort)
    if ENABLE_MEMORY:
        try:
            logger.info(f"💾 Storing conversation turn to memory service...")
            await add_to_memory_fun(
                model_response=text,
                user_response=payload.message,
                user_id=user_id,
                thread_id=thread_id,
                meta={"source": "chat-service", "idempotency_key": idempotency_key or ""},
            )
            logger.info(f"✅ Memory stored successfully")
        except Exception as e:
            logger.warning(f"⚠️  Memory storage failed: {e}")
            pass

    # Shape response (plain dict)
    _meta = agent_result.get("meta", {}) or {}
    _suggestions = agent_result.get("suggestions", []) or []
    _objs = _meta.get("travel_data_objects") or []
    logger.debug(f"📦 Response metadata: suggestions={len(_suggestions)}, data_objects={len(_objs)}")

    # ---- Generate follow-up questions if trip planning
    follow_up_questions = []
    trip_context_summary = None
    completion_percentage = 0.0
    ready_for_planning = False
    
    # Re-fetch trip_context and flow_manager to get updated values after entity extraction
    flow_manager = session_states[user_id].get("flow_manager")
    trip_context = session_states[user_id].get("trip_context")
    
    if flow_manager:
        # Check if this is a trip planning conversation
        message_lower = payload.message.lower()
        is_trip_planning = any(kw in message_lower for kw in 
            ['trip', 'travel', 'plan', 'visit', 'vacation', 'holiday', 
             'itinerary', 'destination', 'book', 'fly', 'tour'])
        
        if is_trip_planning or trip_context.completion_percentage > 0:
            logger.info(f"🗺️  Trip planning mode active")
            completion_percentage = trip_context.completion_percentage
            can_plan, reason = flow_manager.should_trigger_planning()
            ready_for_planning = can_plan
            logger.info(f"📊 Trip completion: {completion_percentage:.1f}% (ready: {ready_for_planning})")
            
            # Generate follow-up questions if not ready
            if not ready_for_planning:
                logger.info(f"❓ Generating follow-up questions (not ready for planning)...")
                # ✅ CRITICAL FIX: Ask for ALL missing essential fields, not just 2
                # Count missing essential fields to determine max_questions
                missing_essential = trip_context.get_missing_essential_fields()
                num_missing = len(missing_essential)
                
                if num_missing > 0:
                    # Ask for ALL missing essentials (no limit)
                    logger.info(f"📋 Missing {num_missing} essential fields - asking for ALL")
                    follow_up_questions = flow_manager.generate_follow_up_questions(
                        max_questions=num_missing  # Ask for ALL missing essentials
                    )
                else:
                    # No missing essentials, ask for core preferences
                    follow_up_questions = flow_manager.generate_follow_up_questions(max_questions=2)
                
                logger.info(f"✅ Generated {len(follow_up_questions)} follow-up questions")
            elif completion_percentage < 70:
                # Have required but missing recommended
                logger.info(f"❓ Generating follow-up questions (below 70% completion)...")
                follow_up_questions = flow_manager.generate_follow_up_questions(
                    max_questions=1,
                    include_optional=True
                )
                logger.info(f"✅ Generated {len(follow_up_questions)} follow-up question")
            
            # Generate trip summary if we have some info
            if completion_percentage > 20:
                logger.debug(f"📝 Generating trip context summary...")
                # Treat summary generation as budgeted (could become LLM-backed later).
                if budget.allow(1):
                    budget.consume(1)
                    trip_context_summary = flow_manager.format_trip_context_for_display()
                else:
                    logger.warning("⚠️  Budget exceeded: skipping trip context summary")
                logger.debug(f"✅ Trip context generated")

    logger.info("=" * 60)
    logger.info(f"✅ Request completed successfully")
    logger.info(f"📤 Response: {len(text)} chars, {len(follow_up_questions)} follow-ups, {len(_suggestions)} suggestions")
    logger.info("=" * 60)
    
    response_meta = {
        **_meta,
        # optional: expose whether memory was used (helpful for debugging)
        "memory_used": bool(memory_results),
        "memory_hits": len(memory_results),
        "budget": {
            "max_llm_calls": budget.max_llm_calls,
            "llm_calls_used": budget.llm_calls_used,
        },
        "flags": {
            "ENABLE_ASYNC_PLANNER": ENABLE_ASYNC_PLANNER,
            "ENABLE_CACHE": cache.enabled,
        },
    }

    return ChatResponse(
        user_id=user_id,
        thread_id=thread_id,
        response_text=text,
        error=error_info,  # Include error information if present
        travel_data_objects=_objs,
        follow_up_questions=follow_up_questions,
        trip_context=trip_context_summary,
        trip_context_complete=ready_for_planning,
        completion_percentage=completion_percentage,
        plan=agent_result.get("plan"),
        suggestions=_suggestions,
        meta=response_meta,
        # Duplicate fields removed - only response_text now
        # This saves ~200-500 bytes per response while maintaining all functionality
    )


# -------------------------------
# STREAMING MESSAGE ENDPOINT (OPTIMIZATION)
# -------------------------------
@app.post("/message/stream")
async def message_stream(
    payload: ChatInput,
    authorization: Optional[str] = Header(default=None),
    request: Request = None,
):
    """
    OPTIMIZATION: Streaming endpoint for real-time response generation.
    
    This endpoint streams responses as they're generated, providing better
    user experience with immediate feedback instead of waiting for complete response.
    
    Usage:
        POST /message/stream
        Content-Type: application/json
        
    Response:
        Content-Type: text/event-stream
        Format: Server-Sent Events (SSE)
        
    Example:
        data: {"type": "start", "user_id": "user123", "thread_id": "abc-123"}
        data: {"type": "chunk", "content": "I'd be"}
        data: {"type": "chunk", "content": " happy to"}
        data: {"type": "chunk", "content": " help plan"}
        data: {"type": "end", "suggestions": [...]}
    """
    import json
    from multi_agents import app as agent_app
    
    user_id = _user_from_auth(authorization)
    
    logger.info("=" * 60)
    logger.info(f"📡 New Streaming Request")
    logger.info(f"👤 User: {user_id}")
    logger.info(f"💬 Message: {payload.message[:100]}{'...' if len(payload.message) > 100 else ''}")
    
    _gc_sessions()
    _touch(user_id)
    _ensure_user_session(user_id)

    # Thread handling
    incoming_thread_id = (payload.thread_id or "").strip()
    current_thread = session_states[user_id]["current_thread_id"]
    thread_id = incoming_thread_id or current_thread or str(uuid.uuid4())
    
    if not incoming_thread_id and not current_thread:
        logger.info(f"🆕 Generated new thread ID: {thread_id}")

    session_states[user_id]["current_thread_id"] = thread_id
    
    async def generate():
        """Generator function that yields SSE-formatted chunks."""
        try:
            # Send start event
            yield f"data: {json.dumps({'type': 'start', 'user_id': user_id, 'thread_id': thread_id})}\n\n"
            
            # Stream from LangGraph agent
            config = {
                "configurable": {
                    "user_id": user_id,
                    "thread_id": thread_id,
                    "user_config": session_states[user_id]["user_config"],
                    "history": session_states[user_id]["conversation_thread_history"],
                }
            }
            
            full_response = ""
            async for chunk in agent_app.astream(
                {"messages": [{"role": "user", "content": payload.message}]},
                config=config
            ):
                # Extract content from chunk
                if "chat_agent" in chunk:
                    messages = chunk["chat_agent"].get("messages", [])
                    if messages:
                        content = messages[-1].content
                        if content and content != full_response:
                            # Send only the new part
                            new_content = content[len(full_response):]
                            full_response = content
                            yield f"data: {json.dumps({'type': 'chunk', 'content': new_content})}\n\n"
            
            # Generate follow-ups (non-streaming)
            from utility_funcs import generate_follow_up_queries
            try:
                suggestions = await generate_follow_up_queries(
                    payload.message,
                    last_reply=full_response,
                    user_profile="Prefers calm, natural, and relaxing places."
                )
            except Exception as e:
                logger.warning(f"⚠️ Failed to generate suggestions: {e}")
                suggestions = []
            
            # Send end event with metadata
            yield f"data: {json.dumps({'type': 'end', 'suggestions': suggestions, 'thread_id': thread_id})}\n\n"
            
            logger.info(f"✅ Streaming completed: {len(full_response)} chars")
            
        except Exception as e:
            logger.error(f"❌ Streaming error: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
