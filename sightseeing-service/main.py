from __future__ import annotations
import os, time, json, asyncio
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from utils import (
    Item,
    stable_json,
    google_search,
    normalize_items,
    resolve_text_to_coords,
    strip_ids_and_coordinates,
    diff_experiences_data,
    PlacesAPIError,  # surfaced from utils for clear mapping
)

app = FastAPI(title="sightseeing-service", version="1.2.1", root_path="/sightseeing")

# -------- Env (no hardcoded keys here ideally)
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "AIzaSyCDXOmCn15dQA3DJjub7acGtNFVrPcQVDo")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECS", "12"))
CACHE_TTL_SEC = int(os.getenv("CACHE_TTL_SEC", "300"))
PAGINATION_DELAY_S = float(os.getenv("GOOGLE_PAGINATION_DELAY_SECS", "1.2"))

GEMINI_GENERATE_KEY = os.getenv("GEMINI_GENERATE_KEY", "")
GEMINI_SUGGEST_KEY  = os.getenv("GEMINI_SUGGEST_KEY", "")

# -------- Cache (search fanout)
_cache: Dict[str, Dict[str, Any]] = {}
def cache_get(k: str) -> Optional[Any]:
    ent = _cache.get(k)
    if not ent:
        return None
    if time.time() - ent["ts"] > CACHE_TTL_SEC:
        _cache.pop(k, None)
        return None
    return ent["data"]

def cache_set(k: str, v: Any) -> None:
    _cache[k] = {"ts": time.time(), "data": v}

# -------- Schemas for endpoints
class SuggestExperienceRequest(BaseModel):
    user_id: str
    queries: List[str]

class SuggestExperienceResponse(BaseModel):
    user_id: str
    results: Dict[str, Any]

class DetailedExperiencesRequest(BaseModel):
    user_id: str
    user_preferences: List[str] = Field(default_factory=list)
    considerations: Optional[List[str]] = None
    add_experiences: Optional[List[str]] = None
    remove_experiences_ids: Optional[List[str]] = None
    add_countries: Optional[List[str]] = None
    remove_countries_ids: Optional[List[str]] = None
    add_regions: Optional[List[str]] = None
    remove_regions_ids: Optional[List[str]] = None
    add_cities: Optional[List[str]] = None
    remove_cities_ids: Optional[List[str]] = None

class DetailedExperiencesAgentResponse(BaseModel):
    user_id: str
    raw_response: Any
    summarized_response: Any
    updates: Any

class SearchRequest(BaseModel):
    city: str
    prefs: Dict[str, Any] = Field(default_factory=dict)
    limit: int = Field(default=12, ge=1, le=25)

class SearchResponse(BaseModel):
    items: List[Item] = Field(default_factory=list)

@app.get("/health")
async def health():
    return {"status": "ok"}

# -------- Prompt loader (defensive)
def load_prompt(name: str) -> str:
    base = Path(__file__).parent / "prompts"
    path = base / f"{name}.txt"
    if not path.exists():
        raise HTTPException(
            status_code=500,
            detail={"error": "prompt_missing", "file": str(path)}
        )
    try:
        return path.read_text(encoding="utf-8")
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={"error": "prompt_read_error", "file": str(path), "message": str(e)}
        )

# Initialize prompts once (fail-fast if missing)
SYSTEM_PROMPT = load_prompt("structured_gen")
SUGGEST_PROMPT = load_prompt("suggest")

# -------- Gemini clients (lazy, with errors mapped)
_gemini_generate_client = None
_gemini_suggest_client = None

def _get_gemini_generate():
    global _gemini_generate_client
    if _gemini_generate_client is None:
        if not GEMINI_GENERATE_KEY:
            raise HTTPException(500, {"error": "gemini_generate_key_missing"})
        try:
            from google import genai
        except Exception as e:
            raise HTTPException(500, {"error": "gemini_sdk_import_error", "message": str(e)})
        try:
            _gemini_generate_client = genai.Client(api_key=GEMINI_GENERATE_KEY)
        except Exception as e:
            raise HTTPException(500, {"error": "gemini_client_init_failed", "message": str(e)})
    return _gemini_generate_client

def _get_gemini_suggest():
    global _gemini_suggest_client
    if _gemini_suggest_client is None:
        if not GEMINI_SUGGEST_KEY:
            raise HTTPException(500, {"error": "gemini_suggest_key_missing"})
        try:
            from google import genai
        except Exception as e:
            raise HTTPException(500, {"error": "gemini_sdk_import_error", "message": str(e)})
        try:
            _gemini_suggest_client = genai.Client(api_key=GEMINI_SUGGEST_KEY)
        except Exception as e:
            raise HTTPException(500, {"error": "gemini_client_init_failed", "message": str(e)})
    return _gemini_suggest_client

# -------- LLM calls (with structured failures)
async def _gemini_generate_dataset(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    client = _get_gemini_generate()
    try:
        from google.genai import types
        inputs = [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}]
        resp = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
            ),
        )
        raw = resp.candidates[0].content.parts[0].text
        return json.loads(raw)
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail={"error": "gemini_generate_failed", "message": str(e)}
        )

async def _gemini_suggest(queries: List[str]) -> Dict[str, str]:
    client = _get_gemini_suggest()
    try:
        from google.genai import types
        inputs = [{"role": "user", "parts": [{"text": str(queries)}]}]
        resp = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=SUGGEST_PROMPT,
                response_mime_type="application/json",
            ),
        )
        raw = resp.candidates[0].content.parts[0].text
        return json.loads(raw)
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail={"error": "gemini_suggest_failed", "message": str(e)}
        )

# -------- Old endpoints (stateful behavior preserved; robust error handling)
_user_state: Dict[str, Dict[str, Any]] = {}
_user_locks: Dict[str, asyncio.Lock] = {}
def _lock(user_id: str) -> asyncio.Lock:
    if user_id not in _user_locks:
        _user_locks[user_id] = asyncio.Lock()
    return _user_locks[user_id]

@app.post("/suggest_experiences", response_model=SuggestExperienceResponse)
async def suggest_experiences(req: SuggestExperienceRequest) -> SuggestExperienceResponse:
    data = await _gemini_suggest(req.queries)
    return SuggestExperienceResponse(user_id=req.user_id, results=data)

@app.post("/plan_experiences", response_model=DetailedExperiencesAgentResponse)
async def plan_experiences(request: DetailedExperiencesRequest) -> DetailedExperiencesAgentResponse:
    uid = request.user_id
    async with _lock(uid):
        state = _user_state.get(uid) or {"sample_experience_data": []}
        sample = state["sample_experience_data"]

        payload = {
            "sample_experience_data": sample,
            "user_preferences": request.user_preferences,
            "considerations": request.considerations,
            "add_experiences": request.add_experiences,
            "remove_experiences_ids": request.remove_experiences_ids,
            "add_countries": request.add_countries,
            "remove_countries_ids": request.remove_countries_ids,
            "add_regions": request.add_regions,
            "remove_regions_ids": request.remove_regions_ids,
            "add_cities": request.add_cities,
            "remove_cities_ids": request.remove_cities_ids,
        }

        updated = await _gemini_generate_dataset(payload)

        # Enrich verified fixed-location experiences with real coords via Places
        q_texts: List[str] = []
        exp_ids: List[str] = []
        for country in updated or []:
            for region in country.get("regions", []) or []:
                for city in region.get("cities", []) or []:
                    city_name = city.get("name")
                    for exp in city.get("experiences", []) or []:
                        if exp.get("fixed_location") is True:
                            name = exp.get("name")
                            if name and city_name:
                                q_texts.append(
                                    f"{name}, {city_name}, {region.get('name')}, {country.get('name')}"
                                )
                                exp_ids.append(exp.get("id"))

        async def _fetch(q: str):
            try:
                return await resolve_text_to_coords(q, GOOGLE_MAPS_API_KEY, REQUEST_TIMEOUT)
            except PlacesAPIError:
                return None
            except Exception:
                return None

        coords: List[Optional[Tuple[float, float]]] = []
        if q_texts:
            coords = await asyncio.gather(*[_fetch(q) for q in q_texts])

        id_to_coords: Dict[str, Optional[Tuple[float, float]]] = {eid: c for eid, c in zip(exp_ids, coords)}

        for country in updated or []:
            for region in country.get("regions", []) or []:
                for city in region.get("cities", []) or []:
                    for exp in city.get("experiences", []) or []:
                        eid = exp.get("id")
                        if not eid:
                            continue
                        c = id_to_coords.get(eid)
                        if c is None:
                            exp["fixed_location"] = False
                        else:
                            exp["coordinates"] = [float(c[0]), float(c[1])]

        summarized = strip_ids_and_coordinates(updated or [])
        updates = diff_experiences_data(sample or [], updated or [])

        state["sample_experience_data"] = updated
        _user_state[uid] = state

        return DetailedExperiencesAgentResponse(
            user_id=uid,
            raw_response=updated,
            summarized_response=summarized,
            updates=updates,
        )

# -------- New /search (real Places) with clean error mapping
@app.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest) -> SearchResponse:
    city = (req.city or "").strip()
    if not city:
        raise HTTPException(400, {"error": "missing_city"})
    if not GOOGLE_MAPS_API_KEY:
        raise HTTPException(500, {"error": "missing_google_maps_api_key"})

    ck = f"sights:{city}:{req.limit}:{stable_json(req.prefs)}"
    cached = cache_get(ck)
    if cached:
        return SearchResponse(items=[Item(**x) for x in cached])

    try:
        raw = await google_search(
            city=city,
            limit=req.limit,
            prefs=req.prefs,
            api_key=GOOGLE_MAPS_API_KEY,
            timeout_secs=REQUEST_TIMEOUT,
            pagination_delay_s=PAGINATION_DELAY_S,
        )
    except PlacesAPIError as e:
        raise HTTPException(
            status_code=502,
            detail={
                "error": "places_upstream_failed",
                "upstream_status": e.status_code,
                "detail": e.detail,
            },
        )
    except Exception as e:
        raise HTTPException(500, {"error": "search_unexpected_failure", "message": str(e)})

    items = normalize_items(raw or [])
    cache_set(ck, [x.model_dump() for x in items])
    print('================print sightseeing service search response==================',items)
    return SearchResponse(items=items)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8004)
