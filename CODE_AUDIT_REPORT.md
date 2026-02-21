# Full Codebase Audit Report — AI Travel Agent

**Date**: February 21, 2026  
**Scope**: All 10 services, shared library, infrastructure, Docker, Nginx  
**Total Findings**: 157  

---

## Executive Summary

| Severity | Count | Description |
|----------|-------|-------------|
| **Critical** | 27 | Runtime crashes, data corruption, security bypasses, infrastructure won't start |
| **High** | 42 | Memory leaks, broken inter-service auth, dead features, significant logic errors |
| **Medium** | 50 | Performance waste, code duplication, inconsistencies, poor observability |
| **Low** | 38 | Style issues, typos, deprecated APIs, dead imports |

### Top 10 Must-Fix Issues

| # | Service | Issue | Impact |
|---|---------|-------|--------|
| 1 | **api-gateway** | Nginx config uses `resolve` (Nginx Plus-only) — **nginx won't start** | Entire system unreachable |
| 2 | **accommodation-service** | Dockerfile runs on port 8006, healthcheck expects 8000 — **always unhealthy** | Service never starts |
| 3 | **transport-service** | `repo.py` uses wrong table names + missing `text()` — **all DB writes crash** | No itineraries persisted |
| 4 | **chat-service** | `user_preferences` overwritten by `considerations` in `agent_tools.py` — **user prefs silently lost** | Plans ignore user preferences |
| 5 | **auth ↔ user-service** | JWT secret mismatch + missing aud/iss claims — **tokens never validate** | Auth is completely broken cross-service |
| 6 | **user-service** | IDOR on all endpoints — **any user can access any user's data** | Full data breach |
| 7 | **chat-service** | `model_factory.py` rate limiting only runs at startup, not per-invocation — **quota management is non-functional** | Key rotation doesn't work |
| 8 | **sightseeing-service** | `resolve_text_to_coords()` called with wrong arg count — **every uncached search crashes** | Search feature broken |
| 9 | **chat-service** | `NameError` on `is_accepting_recommendation` when no conversation history | First message of new conversations can crash |
| 10 | **docker-compose** | auth, user, flight services missing from compose — **cannot be started** | 3 services are phantom |

---

## Table of Contents

1. [Chat Service (35 findings + 32 module findings)](#1-chat-service)
2. [Travel Planner Service (24 findings)](#2-travel-planner-service)
3. [Transport Service (28 findings)](#3-transport-service)
4. [Sightseeing Service (16 findings)](#4-sightseeing-service)
5. [Dining Service (10 findings)](#5-dining-service)
6. [Accommodation Service (7 findings)](#6-accommodation-service)
7. [Flight Service (6 findings)](#7-flight-service)
8. [Auth Service (15 findings)](#8-auth-service)
9. [User Service (14 findings)](#9-user-service)
10. [Memory Service (16 findings)](#10-memory-service)
11. [Shared Library (21 findings)](#11-shared-library)
12. [Infrastructure — Docker & Nginx (13 + 12 findings)](#12-infrastructure)
13. [Architecture-Level Feedback](#13-architecture-level-feedback)
14. [Recommended Fix Priority](#14-recommended-fix-priority)

---

## 1. Chat Service

### 1.1 main.py (35 findings)

#### Critical

| # | Lines | Category | Description | Fix |
|---|-------|----------|-------------|-----|
| 1 | ~L508–648 | Bug | `is_accepting_recommendation` and `extracted_dates_override` defined only inside `if conversation_history` block but used unconditionally at L648. **NameError crash** on first message of a new conversation. | Initialize both variables before the conditional block. |
| 2 | ~L1069 | Bug | Writes to `trip_context.validation_errors` — field doesn't exist on `ComprehensiveTripContext`. Pydantic raises `ValueError` or silently ignores. | Add `validation_errors: List[str] = Field(default_factory=list)` to the model. |
| 3 | ~L1277 | Concurrency | Async planner background task mutates `agent_result["plan"]` after HTTP response is already sent. Client always gets `{"status": "pending"}` with no retrieval mechanism. | Implement polling endpoint or deliver via SSE. |
| 4 | ~L393 | Security | `_user_from_auth()` returns hardcoded `"demo_user"` or `"user_001"`. All users share state and conversation history — **data cross-contamination**. | Implement real JWT/OAuth validation. |
| 5 | ~L240 | Bug | Fallback `add_to_memory_fun` tries to re-import from the module that already failed. Always raises `ImportError` at runtime. | Make fallback genuinely standalone (no-op async function). |

#### High

| # | Lines | Category | Description | Fix |
|---|-------|----------|-------------|-----|
| 6 | L938–1571 | Quality | `/message` handler is ~630 lines. Does session management, entity extraction, memory search, agent invocation, planner calls, date parsing, planning-offer blocking, DB persistence, memory storage, follow-up generation, and response assembly in one function. | Extract into 5+ composed helper functions. |
| 7 | L436–879 | Quality | `_extract_trip_entities` is ~440 lines combining LLM prompts, regex, caching, JSON cleanup. | Split into dedicated functions. |
| 8 | L264–270 | Performance | `ServiceClient.post_json` creates a **new `httpx.AsyncClient` per call** — destroys connection pooling. | Use a persistent client. |
| 9 | L124–127 | Bug | Both `multi_agents` and `agent_tools` imports in same try block. If only one fails, the **real agent is replaced by stub**. | Separate into independent try/except blocks. |
| 10 | L359–360 | Concurrency | `session_states` and `_seen_at` are plain dicts, unsafe for multi-worker deployments. Async code yields between read and write. | Use Redis or add `asyncio.Lock`. |
| 11 | L1576–1685 | API Design | `/message/stream` skips entity extraction, memory search/storage, trip context updates, thread-switch context, planning-offer enforcement. **Fundamentally different behavior** from `/message`. | Extract shared logic into reusable helpers. |
| 12 | L275, L1672 | Security | Internal exception details leaked to clients in error responses and SSE error events. | Return generic messages; log full details server-side. |
| 13 | L296 | Security | `SERVICE_TOKEN` defaults to `"internal"` — trivially guessable. | Require env var or generate random default. |

#### Medium

| # | Lines | Category | Description | Fix |
|---|-------|----------|-------------|-----|
| 14 | L462 | Error Handling | Bare `except:` catches `SystemExit`, `KeyboardInterrupt`. | Use `except Exception:`. |
| 15 | L1107 | Dead Code | `memory_results = []; memory_context_text = ""` duplicated twice in same except block. | Remove duplicate lines. |
| 16 | L449 | Performance | Entity extraction cache key uses only `message[:200]`. Different messages with same prefix return stale results. | Hash full message + include thread_id. |
| 17 | L379, L469, L988 | Performance | Module-level imports (`conversational_flow`, `trip_context`, `json`, `re`, `datetime`) repeated inside frequently-called functions. | Move to top-level imports. |
| 18 | L267 | Bug | Retries non-retryable 4xx errors, adding pointless latency. | Only retry on 5xx or connection errors. |
| 19 | L289 | Dead Code | Duplicate import of `get_and_clear_plan_data` — second always overwrites first. | Remove the first import. |
| 20 | L363 | Deprecation | `asyncio.get_event_loop()` deprecated in Python 3.10+. | Use `asyncio.get_running_loop()`. |
| 21 | L1287 | Error Handling | Planner failure silently swallowed — user gets empty plan with no error indication. | Set plan to error object or notify client. |
| 22 | L1651 | Bug | Follow-up suggestions use hardcoded `user_profile="Prefers calm, natural, and relaxing places"` for every user. | Use actual user preferences. |
| 23 | L85 | API Design | No `max_length` on `ChatInput.message`. Clients can send megabytes. | Add `Field(max_length=10000)`. |
| 24 | L938, L1576 | API Design | No rate limiting on either chat endpoint. | Add slowapi or custom per-user limiter. |
| 25 | L1449 | Concurrency | Fire-and-forget background tasks lost on shutdown. | Track tasks; await during graceful shutdown. |
| 26 | L1619 | Bug | Streaming endpoint doesn't save messages to session history. | Append user/assistant messages to `conversation_thread_history`. |

#### Low

| # | Lines | Category | Description |
|---|-------|----------|-------------|
| 27 | Various | Quality | Magic numbers: `interests[:3]`, `max_chars=2200`, `len(txt) > 280`, `message[:200]`, `content[:300]` — unexplained. |
| 28 | Throughout | Quality | Excessive emoji-laden logging (PII logged at INFO level). |
| 29 | L511 vs L1001 | Dead Code | Two separate, inconsistent lists of acceptance phrases. |
| 30 | L196 | Quality | Critical import failure logged via `print()` instead of `logger`. |
| 31 | L1227 | API Design | `ChatResponse.error` is `Optional[Dict[str, Any]]` — no schema for error shape. |
| 32 | L44–79 | Quality | Monkey-patching Google client internals — fragile, will break on library updates. |
| 33 | L935 | API Design | `/health` returns `{"status": "ok"}` without checking DB or downstream dependencies. |
| 34 | L1240 | Deprecation | `datetime.utcnow()` deprecated. |
| 35 | L1691 | Security | Dev server binds to `0.0.0.0` without TLS (acceptable for Docker, should document). |

---

### 1.2 multi_agents.py (14 findings)

| # | Lines | Sev. | Category | Description | Fix |
|---|-------|------|----------|-------------|-----|
| 36 | L168 | **Crit** | Bug | `summarization_model.bind(max_tokens=...)` result **discarded** — model is never constrained. | Assign: `summarization_model = summarization_model.bind(...)`. |
| 37 | L57 | **High** | Concurrency | `get_checkpointer()` reads/writes globals without lock. Concurrent startup causes race. | Add `asyncio.Lock`. |
| 38 | L62 | **High** | Error | `POSTGRES_URI.split('@')[1]` crashes if URI lacks `@`. | Use `split('@')[-1]` or wrap in try/except. |
| 39 | L63 | **Med** | Bug | `global app` referenced before definition (L347). Early call = `NameError`. | Add `app = None` at module level. |
| 40 | L100 | **Med** | Bug | Logger name overwritten from `"chat-service.agents"` to `"chat-service.multi_agents"` inside try blocks. | Use single logger name. |
| 41 | L473 | **Med** | Perf | Iterates ALL checkpoints (`alist`) just to get latest. O(n) for long conversations. | Use `aget()` or `alist(limit=1)`. |
| 42 | L631 | **Med** | Quality | Filters messages via fragile string matching (`'supervisor requested a task'`). | Use message metadata/type field. |
| 43 | L10 | **Med** | Dead Code | `ChatGoogleGenerativeAI` imported but never used directly. | Remove. |
| 44 | L377 | **Low** | Perf | `import re` inside `invoke_agent()` on every call. | Move to module level. |
| 45–49 | Various | **Low** | Quality | Typos: `suer`, `summury`, `meseges`, `casues`. Magic number 500. Long single-line import. | Fix typos, extract constants. |

---

### 1.3 agent_tools.py (13 findings)

| # | Lines | Sev. | Category | Description | Fix |
|---|-------|------|----------|-------------|-----|
| 50 | L605 | **Crit** | Bug | `user_preferences = considerations or []` **overwrites** the LLM-provided `user_preferences`. Plans ignore what the user asked for. | Use `user_preferences = user_preferences or []`. |
| 51 | L621 | **Crit** | Bug | `resposne = {" An error occured"}` creates a **set** (not a dict). Subsequent `.get()` call raises `AttributeError`. | Change to `resposne = {"error": "An error occurred"}`. |
| 52 | L15 | **High** | Concurrency | `_plan_storage` is unprotected global dict. No locking, no TTL, grows unboundedly. | Add `asyncio.Lock` + TTL eviction, or use Redis. |
| 53 | L20–162 | **High** | Duplication | 3 nearly identical handoff tool factory functions (~150 lines copy-paste). | Merge into single parameterized factory. |
| 54 | L314 | **Med** | Dead Code | `internet_access` tool returns "Not implemented" — wastes LLM tool calls. | Remove from tool list or implement. |
| 55 | L3 | **Med** | Dead Code | Multiple schema classes imported but never used. | Remove unused imports. |
| 56 | L5 | **Low** | Dead Code | `Send` imported but never used. | Remove. |
| 57 | L240 | **Low** | Quality | `config = config["configurable"]` shadows parameter. | Use distinct variable name. |
| 58 | L546+ | **Low** | Quality | Consistent typo `resposne` throughout file. | Rename to `response`. |
| 59 | L612 | **Low** | Dead Code | `import logging` inside function — already at module top. | Remove. |

---

### 1.4 agent_prompts_schemas.py (6 findings)

| # | Lines | Sev. | Category | Description | Fix |
|---|-------|------|----------|-------------|-----|
| 60 | L470–1690 | **High** | Performance | Chat agent prompt is **~1,200 lines** with extreme repetition (same rules restated 5–10x). Bloats every API call's token count, increasing cost and latency. | Deduplicate; compose from sections. |
| 61 | L1695 | **Low** | Dead Code | Large commented-out prompt templates. | Remove. |
| 62 | L41–55 | **Med** | Dead Code | `ManageDayWiseItinerarySchema` for deprecated tool. | Remove. |
| 63 | L4–29 | **Med** | Dead Code | 5 schema classes defined but never used as tool schemas. | Audit and remove. |
| 64 | All prompts | **Med** | Quality | No validation that all `{placeholders}` are filled. | Use `PromptTemplate` with input validation. |
| 65 | L470 | **Med** | Performance | Massive prompt sent every call — could use Gemini's context caching. | Implement as a code TODO already suggests. |

---

### 1.5 model_factory.py (6 findings)

| # | Lines | Sev. | Category | Description | Fix |
|---|-------|------|----------|-------------|-----|
| 66 | L209 | **Crit** | Perf | `time.sleep(2)` — **synchronous blocking** in async server. Freezes entire event loop. | Use `await asyncio.sleep(2)` (requires making `create_model` async). |
| 67 | L193–231 | **High** | Design | Rate limiting applies at **model creation time** only. Keys are baked in at startup. The entire round-robin/rate-limiting mechanism is **non-functional** at runtime. | Implement per-invocation key rotation wrapper. |
| 68 | L52 | **High** | Concurrency | `request_history`, `cooldowns`, `current_key_index` unprotected by locks. | Add `asyncio.Lock`. |
| 69 | L98 | **Med** | Security | Logs first 10 chars of API keys. | Log only key count or hash. |
| 70 | L65 | **Low** | Perf | Env vars re-read on every `create_model()` call. | Cache on first load. |
| 71 | L270 | **Low** | Quality | ~100 lines test code in `__main__` block. | Move to test file. |

---

### 1.6 circuit_breaker.py (5 findings)

| # | Lines | Sev. | Category | Description | Fix |
|---|-------|------|----------|-------------|-----|
| 72 | L56–68 | **High** | Concurrency | All state fields mutated without synchronization. Concurrent async calls corrupt state. | Add `asyncio.Lock`. |
| 73 | L140 | **Med** | Concurrency | TOCTOU gap between `can_execute()` and `record_success/failure()`. | Atomic check-and-execute under one lock. |
| 74 | Entire | **High** | Design | Duplicate of circuit breaker in `enhanced_service_client.py` with different behavior. | Consolidate into one shared implementation. |
| 75 | L148 | **Low** | Quality | No runtime check that wrapped function is async. | Add type hint or runtime check. |
| 76 | L162 | **Low** | Quality | `time_until_retry` calculation confusing when `last_failure_time` is None. | Handle None explicitly. |

---

### 1.7 enhanced_service_client.py (7 findings)

| # | Lines | Sev. | Category | Description | Fix |
|---|-------|------|----------|-------------|-----|
| 77 | L236 | **High** | Perf | New `httpx.AsyncClient` per retry attempt — kills connection pooling. | Create once per call or at class level. |
| 78 | L220–399 | **High** | Duplication | `get_json()` copy-pastes 80 lines from `post_json()`. | Extract `_request_with_retry(method, url, **kwargs)`. |
| 79 | L25–114 | **High** | Design | Defines its own `CircuitBreaker` duplicating `circuit_breaker.py`. | Import and reuse existing. |
| 80 | L65+ | **High** | Quality | Uses `print()` for logging throughout. | Replace with `logger.*()`. |
| 81 | L147 | **Med** | Concurrency | `self.stats` mutated without locks. | Add `asyncio.Lock` or atomic counters. |
| 82 | L228 | **Med** | Error | `raise httpx.HTTPError(...)` without `request` arg. | Use custom exception. |
| 83 | L421 | **Low** | Quality | Test code in `__main__` block. | Move to test file. |

---

### 1.8 Chat Service Supporting Modules (32 findings)

| # | File | Sev. | Description |
|---|------|------|-------------|
| 84 | cache_layer.py L43 | **Med** | Eviction is arbitrary (`next(iter(...))`), not LRU. |
| 85 | cache_layer.py L70 | **Med** | Redis connection failure silently swallowed — no log. |
| 86 | context_enrichment.py L53 | **Low** | `'park'` keyword matches substrings like "parking". Use `\bpark\b`. |
| 87 | conversational_flow.py L88 | **Med** | `interest_keywords` duplicates `INTEREST_KEYWORDS` from context_enrichment.py. |
| 88 | follow_up_generator.py L14 | **Med** | `TripPlanningContext` duplicates `ComprehensiveTripContext`. Drift-prone. |
| 89 | follow_up_generator.py L37 | **Med** | Pydantic v1 `class Config` — should use `model_config = ConfigDict(...)`. |
| 90 | production_middleware.py L3 | **High** | `bleach` library is **archived/deprecated** since Jan 2023. | Migrate to `nh3`. |
| 91 | production_middleware.py L91 | **Med** | `@validator` is Pydantic v1 — use `@field_validator`. |
| 92 | production_middleware.py L151 | **Med** | `PLANNER_SERVICE_URL` defaults to `localhost:8001` — wrong for Docker. |
| 93 | utility_funcs.py L34 | **Med** | `get_http_session()` race condition — no lock on global init. |
| 94 | utility_funcs.py L97 | **Med** | Fire-and-forget tasks not tracked — lost on shutdown. |
| 95 | utility_funcs.py L155 | **Low** | 4 stub functions (`pass` bodies) — dead code. |
| 96 | utility_funcs.py L178 | **Low** | Typo: `user_messge` throughout. |
| 97 | utility_funcs.py L470 | **Low** | `call_plan_experience` has 12 positional params. Use a request object. |
| 98 | memory_enrichment.py L12 | **Med** | `DESTINATION_PATTERNS` limited to ~20 Asian destinations. |
| 99 | memory_enrichment.py L131 | **Low** | `Dict[str, any]` — lowercase `any` is the builtin function, not `typing.Any`. |
| 100 | festival_calendar.py L63 | **Med** | Returns empty for any year ≠ 2026. Feature silently dies in 2027. |
| 101 | festival_calendar.py L35 | **Low** | Islamic dates presented as exact but are actually approximate (lunar). |
| 102 | trip_context.py L85 | **Low** | Budget percentages not validated to sum ~100%. |
| 103 | ids.py L2 | **Low** | `os` imported but unused. |
| 104–115 | Various | **Low** | Additional style, type hint, and minor quality issues. |

---

## 2. Travel Planner Service

| # | File | Sev. | Description | Fix |
|---|------|------|-------------|-----|
| 116 | main.py L267 | **High** | `_redis.close()` not awaited — connection pool leaks. | `await _redis.close()`. |
| 117 | main.py L142 | **Med** | `r.json()` can raise `JSONDecodeError` on non-JSON response — unhandled. | Wrap in try/except. |
| 118 | main.py L488 | **Med** | Cache key uses `hash()` which is randomized per-process. Keys change on restart. | Use `hashlib.md5(...).hexdigest()`. |
| 119 | main.py L734 | **Med** | `selected = ranked[:min(RESULT_LIMIT, 12)]` computed but never used. Dead code. | Remove. |
| 120 | models.py L14 | **High** | ORM models define table schema that **doesn't match** actual DDL. Completely unused. Misleads developers. | Delete or update to match DDL. |
| 121 | models.py L42 | **Med** | 6 Pydantic request/response models defined but never imported anywhere. | Remove dead models. |
| 122 | utils.py L28 | **High** | `user_states`/`user_locks` unbounded in-memory dicts — **memory leak**. | Add LRU eviction or use Redis. |
| 123 | utils.py L107 | **High** | `call_microservice` creates new `aiohttp.ClientSession` per call — destroys pooling. | Use shared session. |
| 124 | utils.py L107 | **High** | `call_microservice` has **no timeout** — stalled downstream blocks forever. | Add `ClientTimeout(total=30)`. |
| 125 | utils.py L107 | **Med** | `call_microservice` sends no auth headers (unlike `ServiceClient` in main.py). | Add `X-Service-Auth` header. |
| 126 | accommodation_suggester.py L123, L143 | **Med** | Bare `except:` catches SystemExit/KeyboardInterrupt. | Use `except Exception:`. |
| 127 | accommodation_suggester.py L363 | **Med** | f-string format spec with ternary on `budget_per_night` crashes if `None`. | Guard before formatting. |
| 128 | accommodation_suggester.py L245 | **Med** | httpx.AsyncClient per call. | Share client instance. |
| 129 | db_bootstrap.py L29 | **Med** | DDL executed without commit — tables may not actually be created. | Add `await session.commit()`. |
| 130 | requirements.txt | **Med** | No version pins. Both httpx and aiohttp listed. | Pin versions; consolidate HTTP client. |

---

## 3. Transport Service

| # | File | Sev. | Description | Fix |
|---|------|------|-------------|-----|
| 131 | repo.py L6 | **Crit** | Raw SQL without `text()` — SQLAlchemy 2.0 raises `ObjectNotExecutableError`. | Wrap in `text(...)`. |
| 132 | repo.py L12 | **Crit** | References table `route_legs` — models.py defines `legs`. **INSERT fails**. | Align table names. |
| 133 | repo.py L13 | **Crit** | Column `to` is a **SQL reserved keyword** — parse error. | Quote as `"to"`. |
| 134 | repo.py L6 | **High** | SQL references `day_routes` without `transport.` schema prefix (model defines schema). | Add `transport.day_routes`. |
| 135 | repo.py L14 | **High** | Passes Python list to `::jsonb` cast without `json.dumps()`. | Serialize first. |
| 136 | models.py L17+repo L12 | **Crit** | Table name mismatch between model (`legs`) and repo (`route_legs`). | Align both. |
| 137 | models.py L19 | **Med** | `Leg.route_id` has no `ForeignKey` constraint. | Add FK. |
| 138 | utilities.py L33 | **Crit** | **Prints first 20 chars of API keys to stdout**. Credentials leak. | Remove print or mask. |
| 139 | utilities.py L20 | **High** | `ACCESS_TOKEN = "ACCESS_TOKEN"` placeholder used as real bearer token if env unset. | Load from env, fail fast if missing. |
| 140 | main.py L82 | **High** | `_global_user_states` unbounded — memory leak. | Add TTL eviction. |
| 141 | main.py L540 | **Med** | Buffer days hardcode `country_01`, `region_01`, `city_01` IDs. | Pass actual IDs. |
| 142 | main.py L854 | **Med** | `plan_from_candidates` never passes `thread_id` — loses thread isolation. | Add `thread_id`. |
| 143 | utilities.py L52 | **Med** | Fallback model list has `gemini-2.0-flash` duplicated (same model = no real fallback). | Use distinct models. |
| 144 | utilities.py L1073 | **Med** | Missing `\n` between two f-strings — garbled LLM prompt. | Add newline. |
| 145 | utilities.py L414 | **Med** | `day_key.split(' ')[1]` with no error handling. Crashes on non-standard day keys. | Add regex or try/except. |
| 146 | utilities.py L1726 | **Med** | Functions duplicated from `restaurant_enrichment.py`. | Remove duplicates. |
| 147 | restaurant_enrichment.py | **Med** | Entire file duplicated in utilities.py — dead code. | Delete file. |
| 148 | utilities.py | **Med** | 50+ `print()` statements — should be `logger.*()`. | Replace all. |
| 149 | utilit_*.py L38 | **Low** | Typos preserved: `accomodations`, `dinning`, `flightis`. | Add `Field(alias=...)` for compat. |
| 150 | main.py L233 | **Low** | Duplicate `return idx` — dead code. | Remove second return. |

---

## 4. Sightseeing Service

| # | File | Sev. | Description | Fix |
|---|------|------|-------------|-----|
| 151 | main.py L369 | **Crit** | `resolve_text_to_coords(city, GOOGLE_MAPS_API_KEY)` — **missing 3rd argument** (`timeout_secs`). TypeError on every uncached `/search`. | Add `REQUEST_TIMEOUT` argument. |
| 152 | main.py L445 | **Crit** | Same missing argument in `_search_single_city` — `/search_bulk` also crashes. | Same fix. |
| 153 | utils.py L578 | **Crit** | `diff_experiences_data` indentation bug — region/city loops outside parent country loop. Multi-country diffs silently wrong. `upd_regions` undefined if `upd_countries` empty. | Fix indentation to nest correctly. |
| 154 | main.py L374 | **Med** | `validate_place_accuracy` compares city name vs place name — similarity always ~0%. Valid results filtered out. | Pass attraction name, not city. |
| 155 | main.py L112 | **Med** | In-memory cache `_memory_cache` has no size limit. | Add LRU/max-size. |
| 156 | main.py L244 | **Med** | `_user_state`/`_user_locks` grow unboundedly. | Add TTL eviction. |
| 157 | main.py L367 | **Med** | Validation block (~30 lines) duplicated verbatim between `/search` and `_search_single_city`. | Extract shared helper. |
| 158 | main.py L493 | **Med** | `datetime.strptime` with no try/except — invalid date = 500 error. | Catch ValueError, return 400. |
| 159 | main.py L210 | **Med** | `load_prompt()` raises `HTTPException` at import time — wrong exception type. | Use `RuntimeError`. |
| 160 | utils.py L136 | **Med** | httpx.AsyncClient created inside retry loop. | Create once before loop. |
| 161 | requirements.txt | **Low** | `python-dotenv` listed twice. SQLAlchemy/asyncpg/alembic unused. | Remove duplicates/unused. |

---

## 5. Dining Service

| # | File | Sev. | Description | Fix |
|---|------|------|-------------|-----|
| 162 | main.py L244 | **High** | `norm["images"]` set but `RestaurantDetails` has no `images` field. Pydantic silently drops all photo URLs — **clients never receive restaurant images**. | Add `images: List[str]` to model. |
| 163 | models.py | **High** | Same — `RestaurantDetails` missing `images` field. | Add field. |
| 164 | main.py L260 | **Med** | Breakfast classification checks joined 2-element `type` string instead of full Google `types` list. Breakfast often empty, triggering fallback. | Check against full `types` list. |
| 165 | main.py L302 | **Med** | Failed cities silently skipped. No error info in response. | Include per-city error field. |
| 166 | main.py L62 | **Low** | `DINING_LIMIT` defined but never used. | Remove or use it. |
| 167 | main.py L192 | **Low** | `build_photo_urls` defined as nested function — recreated every call, duplicated from sightseeing. | Move to module level or shared util. |
| 168 | requirements.txt | **Low** | `redis` listed twice. SQLAlchemy/asyncpg/alembic unused. | Remove duplicates/unused. |

---

## 6. Accommodation Service

| # | Sev. | Description | Fix |
|---|------|-------------|-----|
| 169 | **High** | Cache key omits `checkin_date`, `checkout_date`, `guests`, `stars_min`. Different queries return **stale results**. | Include all params in cache key. |
| 170 | **Med** | `if (lat and lng)` — 0.0 is falsy. Hotels at equator/prime meridian lose coordinates. | Use `is not None`. |
| 171 | **Med** | In-memory cache has no size limit or cleanup. | Add max-size + eviction. |
| 172 | **Med** | httpx.AsyncClient created fresh per request. | Use persistent client. |
| 173 | **Med** | No retry logic — single timeout kills the request. | Add retry with backoff. |
| 174 | **High** | Dockerfile uses port 8006, but compose healthcheck and nginx expect 8000. **Service always unhealthy, never reachable.** | Use port 8000. |
| 175 | **High** | Dockerfile uses Python 3.9-slim-buster (EOL). | Upgrade to 3.11-slim. |

---

## 7. Flight Service

| # | Sev. | Description | Fix |
|---|------|-------------|-----|
| 176 | **Med** | Entirely mock — returns hardcoded flights. Non-mock mode raises 501. | Implement or clearly document as stub. |
| 177 | **Med** | Zero logging in entire service. | Add logging setup. |
| 178 | **Med** | `.env` file committed with credential placeholders. | Add to `.gitignore`. |
| 179 | **High** | Dockerfile `COPY shared` assumes project-root build context. Compose uses `./flight-service` context — **build will fail**. | Fix context or COPY paths. |
| 180 | **High** | Dockerfile uses Python 3.9-slim-buster. | Upgrade. |
| 181 | **Low** | In-memory cache has no size limit. | Add eviction. |

---

## 8. Auth Service

| # | Sev. | Description | Fix |
|---|------|-------------|-----|
| 182 | **Crit** | Hardcoded JWT secret `"super-secret-..."`. Tokens trivially forgeable if env var unset. | Crash if no secret set. |
| 183 | **Crit** | Social login "verifies" by `user.id == request.token`. Anyone knowing a user ID can log in. | Validate token against provider API. |
| 184 | **Crit** | In-memory `fake_users_db` — all data lost on restart. | Migrate to PostgreSQL. |
| 185 | **High** | `JWT_ALGORITHM` from env with no validation. `none` algorithm disables signatures. | Whitelist acceptable algorithms. |
| 186 | **High** | `Union[RegisterRequestEmail, RegisterRequestSocial]` without discriminator. Wrong type parsed silently. | Add `Field(discriminator="method")`. |
| 187 | **High** | No password strength validation. | Enforce minimum length/complexity. |
| 188 | **High** | Social login dedup uses `name + provider` — different users with same name rejected. | Use provider's unique sub/ID. |
| 189 | **High** | No rate limiting on `/login` — vulnerable to brute force. | Add rate limiter. |
| 190 | **High** | Dockerfile uses Python 3.9, `COPY auth-service/` assumes root context. | Fix both. |
| 191 | **Med** | PII (email) logged in user update. | Log only user ID. |
| 192 | **Med** | Missing `pydantic`/`passlib[bcrypt]` in requirements.txt. | Add. |
| 193 | **Low** | `datetime.utcnow()` deprecated. Stray `[cite: 854]` in code. JWTError silently swallowed. | Fix each. |

---

## 9. User Service

| # | Sev. | Description | Fix |
|---|------|-------------|-----|
| 194 | **Crit** | `JWT_SECRET` defaults to `"dev-secret-change-me"` while auth-service uses `JWT_SECRET_KEY` with different default. **Tokens never validate cross-service.** | Align env var names. |
| 195 | **Crit** | `jwt.decode()` requires `audience`/`issuer` that auth-service never sets. **Every token rejected.** | Add claims in auth-service or remove validation. |
| 196 | **Crit** | **IDOR on ALL endpoints** — `user_id` from query string never checked against JWT subject. Any authenticated user accesses any user's data. | Assert `user_id == _uid` everywhere. |
| 197 | **High** | Import style mismatch: models.py uses `from .database` (relative), main.py uses `from database` (absolute). Runtime ImportError. | Standardize import style. |
| 198 | **High** | Duplicate DB modules: `database.py` (used) and `db.py` (unused). | Delete `db.py`. |
| 199 | **Med** | Uses `PyJWT` while auth-service uses `python-jose`. Subtle differences possible. | Standardize on one. |
| 200 | **Med** | Default DB credentials `app:app` with no production guard. | Fail if env unset in production. |
| 201 | **Low** | `@app.on_event("startup")` deprecated. `datetime.utcnow()` deprecated. `declarative_base` import deprecated. | Update all. |

---

## 10. Memory Service

| # | File | Sev. | Description | Fix |
|---|------|------|-------------|-----|
| 202 | main.py L12 | **High** | `SERVICE_TOKEN` defaults to `"internal"`. | Require strong secret. |
| 203 | main.py L43 | **Med** | Auth is function call, not `Depends()`. Easy to forget on new endpoints. | Make a `Depends`. |
| 204 | main.py L56 | **Med** | f-string SQL (`CAST(:emb AS vector({VECTOR_DIM}))`) — fragile pattern. | Define SQL as constant. |
| 205 | main.py L49 | **Med** | No content length validation on stored strings. | Add `Field(max_length=...)`. |
| 206 | db.py L48 | **Med** | IVFFlat index with `lists=100` — underperforms on small datasets (<10k rows). | Use HNSW for small tables. |
| 207 | embeddings.py L34 | **Med** | `asyncio.get_event_loop()` deprecated. | Use `get_running_loop()`. |
| 208 | embeddings.py L13 | **Low** | `text_hash` parameter redundant in `@lru_cache` — `text` alone suffices. | Simplify. |
| 209 | schemas.py | **High** | Duplicate, incompatible schemas — different fields than main.py. **Unused file.** | Delete or consolidate. |
| 210 | memory.py | **Med** | Legacy Mem0-based implementation — never called. Different API than main.py. | Delete. |
| 211 | memory.py L62 | **Med** | Returns `dict` on success, `list` on error. Type mismatch for callers. | Return `{}` on error. |
| 212 | memory.py | **Med** | Uses `print()` instead of logging. | Replace. |

---

## 11. Shared Library

| # | File | Sev. | Description | Fix |
|---|------|------|-------------|-----|
| 213 | cache/redis_cache.py L5 | **Med** | Uses deprecated `aioredis` package. | Migrate to `redis.asyncio`. |
| 214 | cache/redis_cache.py L10 | **Med** | `get_client()` TOCTOU race — two clients created. | Add `asyncio.Lock`. |
| 215 | cache/redis_cache.py L34 | **High** | Distributed lock uses static value `"1"` — any caller can release another's lock. Lock-delete race after expiry. | Use UUID value + Lua CAS release script. |
| 216 | clients/http_client.py L47 | **High** | `httpx.AsyncClient` created & destroyed per request. | Create once and reuse. |
| 217 | clients/http_client.py L8 | **Med** | Circuit breaker has no half-open state. | Add gradual recovery probe. |
| 218 | clients/gemini_client.py L8 | **Crit** | Missing `GOOGLE_GEMINI_API_KEY` **crashes at import** — even for services that don't use Gemini. | Lazy-init the client. |
| 219 | clients/gemini_client.py L29 | **High** | `parse_user_intent` is `async` but calls **synchronous** `generate_content()` — blocks event loop. | Use `run_in_executor` or async API. |
| 220 | clients/gemini_client.py L25 | **Med** | `_coerce_json` doesn't catch `JSONDecodeError`. | Add try/except. |
| 221 | clients/http.py L14 | **High** | `httpx.AsyncClient` created but never closed — leaks connections. | Add `async close()`. |
| 222 | clients/http.py L14 | **Med** | No timeout configured — hangs indefinitely. | Add `Timeout(10.0)`. |
| 223 | clients/http.py | **Med** | Entire file is a placeholder duplicating `http_client.py`. | Delete or merge. |
| 224 | utils/planner.py L11 | **High** | In-memory `user_states`/`user_locks` — lost on restart. | Move to Redis. |
| 225 | utils/planner.py L22 | **Med** | 15+ `print("DEBUG: ...")` statements. | Replace with `logger`. |
| 226 | utils/planner.py L99 | **Med** | New aiohttp session per call. | Reuse shared session. |
| 227 | utils/transport.py L13 | **Crit** | Hardcoded `ACCESS_TOKEN = "ACCESS_TOKEN"` placeholder in source. | Load from env, fail if missing. |
| 228 | utils/transport.py L20 | **High** | API keys loaded with no validation — `None` causes cryptic downstream failures. | Validate on startup. |
| 229 | utils/transport.py L2340 | **High** | LLM functions return `None` on exception. Caller unpacks as tuple → `TypeError`. | Return sentinel tuple. |
| 230 | utils/transport.py L1 | **Med** | Wildcard import `from utilit_system_instructions_schemas import *`. | Use explicit imports. |
| 231 | schemas/itinerary.py | **Med** | `FlightOption` duplicated here and in `domain.py` with different fields. | Consolidate. |

---

## 12. Infrastructure

### 12.1 Docker Compose (13 findings)

| # | Sev. | Description | Fix |
|---|------|-------------|-----|
| 232 | **Crit** | Default healthcheck hits port 8000 but accommodation-service runs 8006. Always unhealthy. | Fix port or add override. |
| 233 | **High** | `api-gateway` proxies to `memory-service` but doesn't `depends_on` it. | Add dependency. |
| 234 | **High** | `dining-service` connects to `user-db` but doesn't `depends_on` it. | Add dependency. |
| 235 | **High** | `auth-service`, `user-service`, `flight-service` have Dockerfiles but **aren't in docker-compose**. Can never start. | Add service definitions. |
| 236 | **Med** | `sightseeing-service` uses `service_started` while all others use `service_healthy`. Gateway may proxy to unready service. | Change to `service_healthy`. |
| 237 | **Med** | Chat-service has both `restart: unless-stopped` (inherited) and `deploy.restart_policy` (Swarm-only). | Remove `deploy.restart_policy`. |
| 238 | **Low** | `MEMORY_SERVICE_URL` and `MEMO_BASE_URL` duplicate. | Consolidate. |
| 239 | **Low** | Inconsistent `container_name` usage (some set, most don't). | Standardize. |
| 240 | **Low** | `GOOGLE_MAPS_API_KEY` vs `GOOGLE_API_KEY` inconsistency. | Standardize naming. |

### 12.2 Dockerfiles (14 findings)

| # | Sev. | Description | Fix |
|---|------|-------------|-----|
| 241 | **Crit** | accommodation-service uses port 8006; compose/nginx expect 8000. | Change to 8000. |
| 242 | **Crit** | flight-service and auth-service `COPY shared` assumes project-root context — **build fails** with compose config. | Fix context or COPY paths. |
| 243 | **High** | accommodation, flight, auth Dockerfiles use **Python 3.9-slim-buster** (EOL). | Upgrade to 3.11-slim. |
| 244 | **Med** | memory-service installs torch 2.5.1 (~700MB). Huge image. | Consider ONNX runtime or lighter model. |
| 245 | **Med** | 3 different base image patterns across services. | Standardize. |
| 246 | **Med** | accommodation Dockerfile only COPYs main.py — misses other files. | Use `COPY . .`. |
| 247 | **Low** | memory-service Dockerfile defines HEALTHCHECK overridden by compose. Redundant. | Remove. |

### 12.3 Nginx (12 findings)

| # | Sev. | Description | Fix |
|---|------|-------------|-----|
| 248 | **Crit** | `resolve` parameter is **Nginx Plus-only**. Open-source nginx **fails to start**. | Remove `resolve` from all upstreams. |
| 249 | **Crit** | `zone` directive combined with `resolve` also fails in open-source. | Remove or test independently. |
| 250 | **High** | `conf.d/default.conf` defines conflicting duplicate upstreams but is never copied to image. Dead, misleading config. | Delete or COPY if intended. |
| 251 | **High** | `default.conf` references phantom services (auth, user, flight) not in compose. | Remove unused upstreams. |
| 252 | **Med** | No CORS `OPTIONS` preflight handler — browsers hit backends instead. | Add `if ($request_method = 'OPTIONS') { return 204; }`. |
| 253 | **Med** | Security headers set at server level are overridden by location `add_header`. | Add security headers per-location or use `more_set_headers`. |
| 254 | **Med** | `/openapi.json` routes only to chat_service. Other services' docs inaccessible. | Use per-service OpenAPI paths. |
| 255 | **Med** | `accommodation` route is blocked (404) but service exists. | Document or unblock. |
| 256 | **Low** | `default.conf` and `nginx.conf` have incompatible routing behaviors (path stripping). | Align or delete one. |

---

## 13. Architecture-Level Feedback

### What's Done Well

1. **Multi-agent orchestration via LangGraph** is architecturally sound — deterministic graph + PostgreSQL checkpointing is significantly better than autonomous agent loops for production use.

2. **Progressive disclosure (3-phase trip info collection)** is excellent UX design. The hard safety net blocking premature planning at the code level (not just prompt level) is a smart pattern.

3. **Graceful degradation philosophy** — Redis fallback to in-memory, memory-service optional, partial responses when services are down — shows production thinking.

4. **Docker Compose resource limits** with health checks and dependency ordering is uncommon in MVP-stage projects and shows infrastructure maturity.

5. **Conversation memory compression** via langmem RunningSummary keeps token costs bounded regardless of conversation length.

### Systemic Issues

1. **In-memory global state is pervasive** — `session_states`, `_user_state`, `user_states`, `_plan_storage`, `_memory_cache` exist across 6+ services. This makes horizontal scaling impossible without a complete rewrite to Redis/DB-backed state. Every `dict` is a memory leak (no eviction), unsafe under concurrent access, and lost on restart.

2. **HTTP client creation per-request** is repeated in 8+ locations across 5 services. Every call opens and tears down a TCP connection pool. This wastes connections, adds latency (~50ms per TLS handshake), and defeats keepalive. A module-level or lifespan-managed `httpx.AsyncClient` with connection pooling should be the standard pattern.

3. **No service actually authenticates users.** Auth-service is a scaffold with in-memory storage. User-service JWT validation is broken (mismatched secrets/claims). Chat-service hardcodes `"demo_user"`. Memory-service uses a guessable token. In a multi-user deployment, every user sees every other user's data.

4. **Duplicate implementations** are everywhere — 2 circuit breakers (different behavior), 3 `ChatResponse` definitions (different fields), 2 DB modules in user-service, 2 memory implementations, duplicate restaurant enrichment code, duplicate interest keyword lists, duplicate schemas across shared/service boundaries. This makes maintenance error-prone.

5. **The rate-limited model factory doesn't work at runtime.** Keys are baked into models at construction time (module load). The round-robin, cooldown, and per-key RPM tracking are executed once at startup, then never again. This is the most architecturally consequential bug — the entire quota management story is non-functional.

6. **Dead code volume is significant** — empty test files (20+), stub functions, unused schemas, stale memory.py, unused ORM models, commented-out Pydantic prompts, a never-referenced `schemas.py` in chat-service. Estimate ~15-20% of the codebase is dead.

7. **Inconsistent tech choices create maintenance burden** — Python 3.9 vs 3.11, httpx vs aiohttp, python-jose vs PyJWT, aioredis (deprecated) vs redis.asyncio, Pydantic v1 patterns mixed with v2, `print()` vs `logger`, relative vs absolute imports.

### What the Codebase Needs Most

| Priority | Action | Why |
|----------|--------|-----|
| **P0** | Fix nginx `resolve` — system literally can't start | Blocker |
| **P0** | Fix accommodation port mismatch | Blocker |
| **P0** | Fix transport repo.py table/column errors | Core feature broken |
| **P0** | Fix sightseeing `resolve_text_to_coords` arg count | Core feature broken |
| **P1** | Fix `user_preferences` overwrite in agent_tools.py | Plans ignore user input |
| **P1** | Make model_factory rate limiting work at invocation time | Quota management fiction |
| **P1** | Fix JWT alignment between auth ↔ user services | Auth is broken |
| **P1** | Add IDOR checks to user-service | Security breach |
| **P2** | Replace all per-request httpx.AsyncClient with persistent clients | ~50ms wasted per call |
| **P2** | Migrate in-memory global state to Redis | Unscalable + memory leak |
| **P2** | Remove dead code (~15-20% of codebase) | Maintenance burden |
| **P2** | Consolidate duplicates (circuit breaker, schemas, HTTP clients) | Error-prone |
| **P3** | Add real test coverage (currently ~5%) | Quality assurance |
| **P3** | Standardize tech stack (Python version, JWT lib, HTTP client) | Reduce cognitive load |

---

## 14. Recommended Fix Priority

### Sprint 1: System Boots & Core Works (1 week)

- [ ] Remove `resolve` and `zone` from nginx upstream blocks
- [ ] Fix accommodation-service port to 8000
- [ ] Fix transport-service repo.py (table names, `text()`, reserved keyword, schema prefix)
- [ ] Fix sightseeing `resolve_text_to_coords` missing argument (2 call sites)
- [ ] Fix `user_preferences = considerations or []` → `user_preferences = user_preferences or []`
- [ ] Fix `resposne = {" An error occured"}` → proper error dict
- [ ] Fix `summarization_model.bind()` — assign result
- [ ] Initialize `is_accepting_recommendation = False` before conditional block
- [ ] Fix dining `RestaurantDetails` — add `images` field

### Sprint 2: Security & Auth (1 week)

- [ ] Implement real JWT flow — align secret names, add aud/iss claims
- [ ] Add IDOR checks to all user-service endpoints
- [ ] Require strong secrets (crash if defaults used in production)
- [ ] Remove API key printing from transport utilities
- [ ] Fix Google API key leakage in photo URLs (server-side proxy)
- [ ] Lazy-init gemini_client to avoid import-time crashes
- [ ] Add rate limiting on auth and chat endpoints

### Sprint 3: Performance & Reliability (1–2 weeks)

- [ ] Replace per-request httpx.AsyncClient with persistent clients (8+ locations)
- [ ] Fix model_factory to rotate keys at invocation time, not construction time
- [ ] Replace `time.sleep(2)` with async sleep in model_factory
- [ ] Add `asyncio.Lock` to all unprotected global state (6+ locations)
- [ ] Fix Redis distributed lock (UUID value + Lua CAS release)
- [ ] Await `_redis.close()` in travel-planner shutdown
- [ ] Add timeouts to `call_microservice` in utils.py

### Sprint 4: Cleanup & Consistency (1–2 weeks)

- [ ] Remove dead code: empty test files, unused schemas, stub functions, stale modules
- [ ] Consolidate circuit breakers into one implementation
- [ ] Consolidate `ChatResponse` definitions
- [ ] Delete `user-service/db.py`, `memory-service/memory.py`, `memory-service/schemas.py`
- [ ] Standardize all Dockerfiles to Python 3.11-slim
- [ ] Standardize on httpx (remove aiohttp), PyJWT (remove python-jose)
- [ ] Replace `print()` with structured logging everywhere
- [ ] Add auth/user/flight services to docker-compose (or remove Dockerfiles)
- [ ] Deduplicate agent prompt (~1,200 lines → ~400)

---

*Report generated February 21, 2026. All line references are approximate and may shift with code changes.*
