# transport-service/main.py
from __future__ import annotations

import os
import time
import math
import asyncio
from typing import List, Dict, Any, Optional, Tuple

import httpx
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

# ──────────────────────────────────────────────────────────────────────────────
# Configuration (via .env)
# ──────────────────────────────────────────────────────────────────────────────
ROUTING_PROVIDER = os.getenv("ROUTING_PROVIDER", "google").lower()  # google|ors
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
OPENROUTESERVICE_API_KEY = os.getenv("OPENROUTESERVICE_API_KEY", "")

REQUEST_TIMEOUT_SECS = float(os.getenv("REQUEST_TIMEOUT_SECS", "10"))
CACHE_TTL_SEC = int(os.getenv("CACHE_TTL_SEC", "1800"))  # 30 min matrix/idempotency cache

# Guardrails / defaults
MATRIX_MAX_SIZE = int(os.getenv("MATRIX_MAX_SIZE", "25"))  # max points per day (including start)
DEFAULT_MODE = os.getenv("ROUTING_MODE", "walking")  # walking|driving|transit
DEFAULT_DAY_START = os.getenv("DAY_START", "09:00")
DEFAULT_DAY_END = os.getenv("DAY_END", "18:00")
DEFAULT_DWELL_MIN_SIGHT = int(os.getenv("DWELL_MIN_SIGHT", "90"))
DEFAULT_DWELL_MIN_DINING = int(os.getenv("DWELL_MIN_DINING", "60"))

# ──────────────────────────────────────────────────────────────────────────────
# Models
# ──────────────────────────────────────────────────────────────────────────────
class Item(BaseModel):
    id: Optional[str] = None
    title: str
    place_id: Optional[str] = None   # Google place_id (optional)
    lat: Optional[float] = None
    lng: Optional[float] = None
    day: int = 1
    dwell_min: Optional[int] = None
    tags: List[str] = Field(default_factory=list)

    @field_validator("tags", mode="before")
    @classmethod
    def _coerce_tags(cls, v):
        return v or []

class TransportPayload(BaseModel):
    user_id: str
    city: Optional[str] = None
    mode: Optional[str] = None              # walking|driving|transit
    start_coord: Optional[Tuple[float,float]] = None  # (lat, lng)
    day_start: Optional[str] = None         # "HH:MM"
    day_end: Optional[str] = None           # "HH:MM"
    items: List[Item] = Field(default_factory=list)

class Leg(BaseModel):
    frm: str
    to: str
    mode: str
    distance_m: int
    duration_sec: int

class OrderedItem(BaseModel):
    id: Optional[str] = None
    title: str
    lat: float
    lng: float
    eta_start: str
    eta_end: str
    dwell_min: int
    tags: List[str] = Field(default_factory=list)

class TransportResponse(BaseModel):
    status: str = "ok"
    day: int
    ordered_items: List[OrderedItem]
    legs: List[Leg]
    totals: Dict[str, Any]
    errors: Dict[str, str] = Field(default_factory=dict)

# ──────────────────────────────────────────────────────────────────────────────
# App
# ──────────────────────────────────────────────────────────────────────────────
app = FastAPI(title="transport-service", version="2.1.0")

# (Optional) CORS for local debugging behind the gateway
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost", "http://localhost:8080", "http://127.0.0.1:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health():
    return {"status": "ok"}

# ──────────────────────────────────────────────────────────────────────────────
# Utilities: time & math
# ──────────────────────────────────────────────────────────────────────────────
def _parse_hhmm(s: Optional[str], default: str) -> Tuple[int, int]:
    s = (s or default).strip()
    try:
        hh, mm = s.split(":")
        return int(hh), int(mm)
    except Exception:
        return (9, 0)

def _fmt_hhmm(h: int, m: int) -> str:
    return f"{h:02d}:{m:02d}"

def _add_minutes(h: int, m: int, add: int) -> Tuple[int,int]:
    total = h*60 + m + add
    if total < 0: total = 0
    return (total // 60, total % 60)

def _haversine_m(lat1, lon1, lat2, lon2) -> float:
    R = 6371000
    p = math.pi / 180
    a = (
        0.5 - math.cos((lat2 - lat1) * p)/2
        + math.cos(lat1 * p) * math.cos(lat2 * p) * (1 - math.cos((lon2 - lon1) * p)) / 2
    )
    return 2 * R * math.asin(math.sqrt(a))

# ──────────────────────────────────────────────────────────────────────────────
# Lightweight in-memory cache for Distance Matrix + Idempotency
# (For production, prefer Redis; this is fine for single-instance demos.)
# ──────────────────────────────────────────────────────────────────────────────
_cache: Dict[str, Any] = {}  # key -> {"ts": float, "data": Any}

def cache_get(key: str):
    ent = _cache.get(key)
    if not ent:
        return None
    if time.time() - ent["ts"] > CACHE_TTL_SEC:
        _cache.pop(key, None)
        return None
    return ent["data"]

def cache_set(key: str, data: Any):
    _cache[key] = {"ts": time.time(), "data": data}

# ──────────────────────────────────────────────────────────────────────────────
# Google Place Details (resolve coords if missing and place_id provided)
# ──────────────────────────────────────────────────────────────────────────────
GOOGLE_DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"

async def resolve_coords_if_needed(item: Item) -> Item:
    if item.lat is not None and item.lng is not None:
        return item
    if not item.place_id or not GOOGLE_MAPS_API_KEY:
        return item

    params = {
        "place_id": item.place_id,
        "fields": "geometry/location",
        "key": GOOGLE_MAPS_API_KEY
    }
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECS) as cli:
        r = await cli.get(GOOGLE_DETAILS_URL, params=params)
        r.raise_for_status()
        data = r.json()
        if data.get("status") == "OK":
            loc = data.get("result", {}).get("geometry", {}).get("location", {})
            item.lat = loc.get("lat")
            item.lng = loc.get("lng")
    return item

# ──────────────────────────────────────────────────────────────────────────────
# Distance Matrix providers
# ──────────────────────────────────────────────────────────────────────────────
GOOGLE_MATRIX_URL = "https://maps.googleapis.com/maps/api/distancematrix/json"
ORS_MATRIX_URL = "https://api.openrouteservice.org/v2/matrix/driving-car"

def _dense_or_fallback(coords: List[Tuple[float,float]],
                       dur: Optional[List[List[Optional[float]]]],
                       dist: Optional[List[List[Optional[float]]]]) -> Tuple[List[List[int]], List[List[int]]]:
    """Ensure we have dense NxN int matrices; fallback to haversine for any missing cell."""
    n = len(coords)
    if not dur or not dist:
        return _haversine_matrix(coords)

    out_dur = [[0]*n for _ in range(n)]
    out_dist = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                out_dur[i][j] = 0
                out_dist[i][j] = 0
                continue
            dsec = dur[i][j] if i < len(dur) and j < len(dur[i]) else None
            dmet = dist[i][j] if i < len(dist) and j < len(dist[i]) else None
            if dsec is None or dmet is None:
                # fallback per-cell
                hav = _haversine_m(*coords[i], *coords[j])
                out_dist[i][j] = int(hav)
                out_dur[i][j] = int((hav/1000) / 4.5 * 3600)  # 4.5 km/h walking
            else:
                out_dur[i][j] = int(round(float(dsec)))
                out_dist[i][j] = int(round(float(dmet)))
    return out_dur, out_dist

async def google_matrix(coords: List[Tuple[float,float]], mode: str) -> Tuple[List[List[int]], List[List[int]]]:
    if not GOOGLE_MAPS_API_KEY:
        raise HTTPException(500, "missing_google_maps_api_key")

    points = [f"{lat},{lng}" for (lat,lng) in coords]
    pipe = "|".join(points)
    params = {
        "origins": pipe,
        "destinations": pipe,
        "mode": mode,
        "key": GOOGLE_MAPS_API_KEY
    }
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECS) as cli:
        r = await cli.get(GOOGLE_MATRIX_URL, params=params)
        r.raise_for_status()
        data = r.json()

    if data.get("status") not in ("OK",):
        # full fallback
        return _haversine_matrix(coords)

    rows = data.get("rows", [])
    n = len(coords)
    dur: List[List[Optional[float]]] = [[None]*n for _ in range(n)]
    dist: List[List[Optional[float]]] = [[None]*n for _ in range(n)]
    for i, row in enumerate(rows):
        for j, el in enumerate(row.get("elements", [])):
            if el.get("status") == "OK":
                dur[i][j] = float(el["duration"]["value"])
                dist[i][j] = float(el["distance"]["value"])
    return _dense_or_fallback(coords, dur, dist)

async def ors_matrix(coords: List[Tuple[float,float]], mode: str) -> Tuple[List[List[int]], List[List[int]]]:
    if not OPENROUTESERVICE_API_KEY:
        return _haversine_matrix(coords)

    # (This demo uses driving-car profile regardless of `mode`; adjust if needed.)
    locations = [[lng, lat] for (lat,lng) in coords]  # ORS expects [lng,lat]
    payload = {"locations": locations, "metrics": ["duration","distance"]}
    headers = {"Authorization": OPENROUTESERVICE_API_KEY, "Content-Type":"application/json"}

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECS) as cli:
        r = await cli.post(ORS_MATRIX_URL, json=payload, headers=headers)
        if r.status_code != 200:
            return _haversine_matrix(coords)
        data = r.json()

    dur = data.get("durations")
    dist = data.get("distances")
    return _dense_or_fallback(coords, dur, dist)

def _haversine_matrix(coords: List[Tuple[float,float]]) -> Tuple[List[List[int]], List[List[int]]]:
    n = len(coords)
    dur = [[0]*n for _ in range(n)]
    dist = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            d = _haversine_m(*coords[i], *coords[j])
            dist[i][j] = int(d)
            dur[i][j] = int((d/1000) / 4.5 * 3600)  # 4.5 km/h
    return dur, dist

# ──────────────────────────────────────────────────────────────────────────────
# Ordering: Nearest-Neighbor + 2-opt
# ──────────────────────────────────────────────────────────────────────────────
def nearest_neighbor(duration: List[List[int]]) -> List[int]:
    n = len(duration)
    path = [0]
    unused = set(range(1, n))
    INF = 10**12
    while unused:
        last = path[-1]
        nxt = min(unused, key=lambda j: duration[last][j] if duration[last][j] is not None else INF)
        path.append(nxt)
        unused.remove(nxt)
    return path

def two_opt(path: List[int], duration: List[List[int]]) -> List[int]:
    improved = True
    while improved:
        improved = False
        for i in range(1, len(path)-2):
            for k in range(i+1, len(path)-1):
                a, b = path[i-1], path[i]
                c, d = path[k], path[k+1]
                if duration[a][b] + duration[c][d] > duration[a][c] + duration[b][d]:
                    path[i:k+1] = reversed(path[i:k+1])
                    improved = True
    return path

# ──────────────────────────────────────────────────────────────────────────────
# Main endpoint
# ──────────────────────────────────────────────────────────────────────────────
@app.post("/manage_day_wise_itinerary", response_model=TransportResponse)
async def manage_day_wise_itinerary(
    p: TransportPayload,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    # Mode cleanup
    mode = (p.mode or DEFAULT_MODE).lower()
    if mode not in ("walking", "driving", "transit"):
        mode = DEFAULT_MODE

    # Group items by earliest day present
    if not p.items:
        raise HTTPException(400, "no_items")
    try:
        day = min(i.day for i in p.items if isinstance(i.day, int))
    except ValueError:
        day = 1
    day_items = [i for i in p.items if i.day == day]
    if not day_items:
        raise HTTPException(400, "no_items_for_day")

    # Cap to guard matrix cost (count start if provided)
    cap_count = len(day_items) + (1 if p.start_coord else 0)
    if cap_count > MATRIX_MAX_SIZE:
        raise HTTPException(400, f"too_many_stops (>{MATRIX_MAX_SIZE})")

    # Resolve coordinates where needed
    day_items = await asyncio.gather(*[resolve_coords_if_needed(i) for i in day_items])
    for i in day_items:
        if i.lat is None or i.lng is None:
            raise HTTPException(400, f"missing_coords_for_item:{i.title}")

    # Build coordinate list (start first if provided), plus stable labels
    coords: List[Tuple[float,float]] = []
    labels: List[str] = []

    if p.start_coord:
        coords.append((float(p.start_coord[0]), float(p.start_coord[1])))
        labels.append("__start__")

    for i in day_items:
        coords.append((i.lat, i.lng))
        # Prefer a stable unique label: id if present else title with index fallback
        labels.append(i.id or i.title)

    # Build absolute index map for O(1) lookups and to handle duplicates safely
    # If duplicates appear, suffix with a running counter to keep labels unique.
    label_to_abs: Dict[str, int] = {}
    dup_count: Dict[str, int] = {}
    for idx, raw in enumerate(labels):
        key = raw
        if key in label_to_abs:
            dup_count[key] = dup_count.get(key, 0) + 1
            key = f"{raw}#{dup_count[raw]}"
            labels[idx] = key
        label_to_abs[key] = idx

    # Idempotency cache key: compact & deterministic
    # (round coords to 5dp to avoid tiny float diffs)
    round5 = lambda x: round(float(x), 5)
    key_parts = [mode, str(len(coords))]
    for (la, lo) in coords:
        key_parts.append(f"{round5(la)},{round5(lo)}")
    if p.day_start: key_parts.append(f"ds={p.day_start}")
    if p.day_end:   key_parts.append(f"de={p.day_end}")
    if idempotency_key: key_parts.append(f"idem={idempotency_key}")
    cache_key = "mx:" + "|".join(key_parts)

    # Distance Matrix
    mx = cache_get(cache_key)
    if mx is None:
        if ROUTING_PROVIDER == "google":
            dm_mode = "walking" if mode == "transit" else mode
            duration, distance = await google_matrix(coords, dm_mode)
        else:
            duration, distance = await ors_matrix(coords, mode)
        cache_set(cache_key, (duration, distance))
    else:
        duration, distance = mx

    # Start anchor index (absolute index in coords)
    start_idx = 0 if p.start_coord else None

    # Build path
    path = nearest_neighbor(duration)
    path = two_opt(path, duration)

    if start_idx is not None and path[0] != start_idx:
        i0 = path.index(start_idx)
        path = path[i0:] + path[:i0]

    # Convert path indices back to items, skipping start anchor
    ordered: List[Item] = []
    ordered_label_keys: List[str] = []
    if start_idx is not None:
        for idx in path:
            if idx == start_idx:
                continue
            # map absolute idx back to the corresponding item (shift by 1 because of anchor)
            ordered.append(day_items[idx-1])
            ordered_label_keys.append(labels[idx])
    else:
        for idx in path:
            ordered.append(day_items[idx])
            ordered_label_keys.append(labels[idx])

    # Schedule the day
    day_start_h, day_start_m = _parse_hhmm(p.day_start, DEFAULT_DAY_START)
    day_end_h, day_end_m = _parse_hhmm(p.day_end, DEFAULT_DAY_END)
    cur_h, cur_m = day_start_h, day_start_m

    legs: List[Leg] = []
    ordered_out: List[OrderedItem] = []

    def _mx(a: int, b: int) -> Tuple[int,int]:
        # duration and distance are dense ints by construction
        return duration[a][b], distance[a][b]

    prev_abs = start_idx if start_idx is not None else path[0]

    for i, item in enumerate(ordered):
        # get the absolute index of this item in coords using our stable label
        abs_key = ordered_label_keys[i]
        cur_abs = label_to_abs[abs_key]

        # Travel time from prev to current
        if i == 0 and start_idx is None:
            travel_sec = 0
            travel_m = 0
        else:
            travel_sec, travel_m = _mx(prev_abs, cur_abs)
            cur_h, cur_m = _add_minutes(cur_h, cur_m, max(0, travel_sec // 60))

        # Dwell
        dwell = item.dwell_min
        if dwell is None:
            tagset = {t.lower() for t in (item.tags or [])}
            dwell = DEFAULT_DWELL_MIN_DINING if ("dining" in tagset or "food" in tagset) else DEFAULT_DWELL_MIN_SIGHT

        eta_start = _fmt_hhmm(cur_h, cur_m)
        cur_h, cur_m = _add_minutes(cur_h, cur_m, dwell)
        eta_end = _fmt_hhmm(cur_h, cur_m)

        # Record leg (skip zero-leg at very start without anchor)
        if i > 0 or (i == 0 and start_idx is not None):
            legs.append(Leg(
                frm=labels[prev_abs],
                to=labels[cur_abs],
                mode=mode,
                distance_m=int(travel_m),
                duration_sec=int(travel_sec),
            ))

        ordered_out.append(OrderedItem(
            id=item.id,
            title=item.title,
            lat=float(item.lat or 0.0),
            lng=float(item.lng or 0.0),
            eta_start=eta_start,
            eta_end=eta_end,
            dwell_min=int(dwell),
            tags=item.tags or []
        ))
        prev_abs = cur_abs

        # stop if beyond day_end
        if (cur_h*60 + cur_m) > (day_end_h*60 + day_end_m):
            break

    # Totals
    total_m = sum(l.distance_m for l in legs)
    total_s = sum(l.duration_sec for l in legs)

    return TransportResponse(
        day=day,
        ordered_items=ordered_out,
        legs=legs,
        totals={"distance_m": total_m, "duration_sec": total_s, "stops": len(ordered_out)},
        errors={}
    )
