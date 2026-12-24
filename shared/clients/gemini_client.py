# shared/clients/gemini_client.py
from __future__ import annotations
import os
from typing import Dict, Any, Optional, List
import google.generativeai as genai

_API_KEY = os.getenv("GOOGLE_GEMINI_API_KEY")
_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

if not _API_KEY:
    raise RuntimeError("Missing GOOGLE_GEMINI_API_KEY")

genai.configure(api_key=_API_KEY)
_model = genai.GenerativeModel(_MODEL)

SYSTEM_HINT = (
    "You are an expert travel planner. Convert vague user intents into structured JSON "
    "fields: origin, destination, depart_date, return_date, pax, budget, prefs (diet, walking_level, "
    "hotel_stars_min, interests), and a short experience_queries list. If unknown, leave null or []. "
    "Respond ONLY with JSON."
)

def _coerce_json(txt: str) -> Dict[str, Any]:
    import json, re
    j = txt.strip()
    # Try to salvage JSON if the model includes code fences
    j = re.sub(r"^```json|```$", "", j, flags=re.MULTILINE).strip()
    return json.loads(j)

async def parse_user_intent(message: str, prior: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    prompt = f"{SYSTEM_HINT}\nUser: {message}\nPrior: {prior or {}}\nReturn JSON:"
    resp = _model.generate_content(prompt)
    return _coerce_json(resp.text)

def summarize_day_one(itinerary: List[Dict[str, Any]], destination: str) -> str:
    if not itinerary:
        return f"I prepared the plan for {destination}. Want me to add activities?"
    first = itinerary[0]
    title = first.get("title", "a city highlight")
    loc = first.get("location", destination)
    return f"Day 1 starts with {title} in {loc}. I can add dining suggestions or routing next."
