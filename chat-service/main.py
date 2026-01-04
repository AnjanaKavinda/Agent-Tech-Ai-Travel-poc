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

    Notes:
    - Keep `response_text` stable as a plain string.
    - Keep legacy fields for backward compatibility (`response`, `text`, etc.).
    """

    user_id: str
    thread_id: str

    response_text: str

    # Optional structured payloads
    travel_data_objects: List[Any] = []
    follow_up_questions: List[str] = []
    trip_context: Optional[str] = None
    trip_context_complete: bool = False
    completion_percentage: float = 0.0

    # Optional agent metadata
    prompt_suggestion: str = ""
    suggestions: List[Any] = []
    plan: Optional[Any] = None
    meta: Dict[str, Any] = {}

    # Legacy aliases
    response: str
    text: str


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
        
        # Call the real multi-agent system
        raw_llm_response, prompt_list = await _base_invoke_agent(message, config_for_this_user)
        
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
        
        session_states[user_id] = {
            "current_thread_id": None,
            "conversation_thread_history": [],
            "user_config": {},
            "parsed": {},
            "trip_context": ComprehensiveTripContext(),  # Comprehensive trip planning context
            "flow_manager": ConversationalFlowManager(),  # Progressive disclosure manager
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
    cache_key = make_cache_key("entity_extraction", {"msg": message[:200]})  # First 200 chars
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
    
    from datetime import date
    import json
    
    extraction_prompt = f"""Extract trip planning information from this message. Return ONLY valid JSON.

Message: "{message}"

Extract any of these fields if mentioned (use null for missing):
{{
  "destination": "city/country name or null",
  "origin": "departure city or null",
  "start_date": "YYYY-MM-DD or null",
  "end_date": "YYYY-MM-DD or null",
  "duration_days": number or null,
  "budget": number or null,
  "budget_currency": "USD/EUR/GBP/etc or null",
  "num_travelers": number or null,
  "accommodation_type": ["hotel", "boutique", "hostel", "airbnb", "resort", "guesthouse", "homestay"] or null,
  "interests": [
    "nature", "culture", "relaxation", "adventure", "food", "photography", 
    "art", "nightlife", "shopping", "wellness", "sports", "family", 
    "scenic", "local_transport", "meeting_locals", "history", "wildlife", "beach"
  ] or null (select any that apply),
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
        
        # Date fields - convert to date objects
        for date_field in ['start_date', 'end_date']:
            date_str = entities.get(date_field)
            if date_str and date_str != "null":
                try:
                    cleaned[date_field] = date.fromisoformat(str(date_str))
                except:
                    logger.warning(f"Failed to parse date: {date_str}")
        
        # List fields - ensure they're lists
        for list_field in ['interests', 'dietary_restrictions', 
                          'must_visit_places', 'avoid_places']:
            val = entities.get(list_field)
            if val and isinstance(val, list) and len(val) > 0:
                cleaned[list_field] = val
        
        # Accommodation type - can be string or list
        acc_type = entities.get('accommodation_type')
        if acc_type:
            if isinstance(acc_type, str):
                cleaned['accommodation_type'] = [acc_type]
            elif isinstance(acc_type, list):
                cleaned['accommodation_type'] = acc_type
        
        logger.debug(f"Extracted entities: {list(cleaned.keys())}")
        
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
    
    logger.info("🛑 Chat Service Shutting Down")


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

    # Bind new current thread and log user message in memory
    session_states[user_id]["current_thread_id"] = thread_id
    session_states[user_id]["conversation_thread_history"].append(
        {"role": "user", "message": payload.message}
    )
    
    logger.info(f"📝 Message added to in-memory history (total: {len(session_states[user_id]['conversation_thread_history'])} messages)")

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
            else:
                logger.warning("⚠️  Budget exceeded: skipping entity extraction")
                entities = {}
            
            # Process user message and update context
            update_result = flow_manager.process_user_message(payload.message, entities)
            
            if update_result['updated_fields']:
                logger.info(f"✅ Updated fields: {', '.join(update_result['updated_fields'])}")
                logger.info(f"📊 Trip completion: {update_result['completion']:.1f}%")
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
        # memory payload (structured + compact text)
        "memory_context": memory_results,
        "memory_context_text": memory_context_text,
    }

    # ---- Invoke agent
    agent_result: Dict[str, Any] = await _invoke_agent(
        user_id=user_id, message=payload.message, state=updated_state, planner_call=_planner_call
    )
    logger.info(f"✅ Agent response received")
    logger.debug(f"Agent result keys: {list(agent_result.keys())}")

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
        travel_data_objects=_objs,
        follow_up_questions=follow_up_questions,
        trip_context=trip_context_summary,
        trip_context_complete=ready_for_planning,
        completion_percentage=completion_percentage,
        prompt_suggestion=(_suggestions[0] if _suggestions else ""),
        plan=agent_result.get("plan"),
        suggestions=_suggestions,
        meta=response_meta,
        # legacy
        response=text,
        text=text,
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
