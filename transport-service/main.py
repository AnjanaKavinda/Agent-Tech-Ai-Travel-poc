# transport-service/main.py
from __future__ import annotations
import os, time, asyncio, math, json
from typing import List, Dict, Any, Optional, Tuple

import httpx
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field, field_validator

# ── Use your local utilities in this service if present ──────────────────────
try:
    import utilities as tutils  # transport-service/utilities.py
except Exception:
    tutils = None

# ── Config ───────────────────────────────────────────────────────────────────
ROUTING_PROVIDER = os.getenv("ROUTING_PROVIDER", "google").lower()  # google|ors
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
OPENROUTESERVICE_API_KEY = os.getenv("OPENROUTESERVICE_API_KEY", "")

REQUEST_TIMEOUT_SECS = float(os.getenv("REQUEST_TIMEOUT_SECS", "10"))
CACHE_TTL_SEC = int(os.getenv("CACHE_TTL_SEC", "1800"))
MATRIX_MAX_SIZE = int(os.getenv("MATRIX_MAX_SIZE", "25"))
DEFAULT_MODE = os.getenv("ROUTING_MODE", "walking")
DEFAULT_DAY_START = os.getenv("DAY_START", "09:00")
DEFAULT_DAY_END = os.getenv("DAY_END", "18:00")
DEFAULT_DWELL_MIN_SIGHT = int(os.getenv("DWELL_MIN_SIGHT", "90"))
DEFAULT_DWELL_MIN_DINING = int(os.getenv("DWELL_MIN_DINING", "60"))

# Optional Redis cache
REDIS_URL = os.getenv("REDIS_URL", "")
_redis = None
async def _get_redis():
    global _redis
    if REDIS_URL and _redis is None:
        import aioredis
        _redis = await aioredis.from_url(REDIS_URL, decode_responses=True)
    return _redis
async def cache_get(k: str) -> Optional[str]:
    r = await _get_redis()
    return await r.get(k) if r else None
async def cache_set(k: str, v: str, ttl: int):
    r = await _get_redis()
    if r: await r.set(k, v, ex=ttl)

# ── DB layer (this service) ──────────────────────────────────────────────────
try:
    from db.session import get_db as get_session, AsyncSessionLocal, engine
    from repo import insert_day_route, bulk_insert_legs
except Exception:
    from db.session import get_db as get_session, AsyncSessionLocal, engine                 # type: ignore
    from repo import insert_day_route, bulk_insert_legs  # type: ignore

# ── Helpers (use your utilities when available) ──────────────────────────────
def _parse_hhmm(s: Optional[str], default: str) -> Tuple[int,int]:
    if tutils and hasattr(tutils, "parse_hhmm"): return tutils.parse_hhmm(s, default)
    s = (s or default).strip()
    try:
        hh, mm = s.split(":"); return int(hh), int(mm)
    except Exception: return (9, 0)

def _fmt_hhmm(h: int, m: int) -> str:
    if tutils and hasattr(tutils, "fmt_hhmm"): return tutils.fmt_hhmm(h,m)
    return f"{h:02d}:{m:02d}"

def _add_minutes(h: int, m: int, add: int) -> Tuple[int,int]:
    if tutils and hasattr(tutils, "add_minutes"): return tutils.add_minutes(h,m,add)
    total = h*60 + m + add
    return (max(0,total)//60, max(0,total)%60)

def _haversine_m(a_lat, a_lng, b_lat, b_lng) -> float:
    if tutils and hasattr(tutils, "haversine_m"): return tutils.haversine_m(a_lat, a_lng, b_lat, b_lng)
    R=6371000; p=math.pi/180
    x = 0.5 - math.cos((b_lat-a_lat)*p)/2 + math.cos(a_lat*p)*math.cos(b_lat*p)*(1-math.cos((b_lng-a_lng)*p))/2
    return 2*R*math.asin(math.sqrt(x))

def _nn(duration: List[List[int]]) -> List[int]:
    if tutils and hasattr(tutils, "nearest_neighbor"): return tutils.nearest_neighbor(duration)
    n=len(duration); path=[0]; unused=set(range(1,n))
    while unused:
        last=path[-1]; nxt=min(unused, key=lambda j: duration[last][j] if duration[last][j] is not None else 10**12)
        path.append(nxt); unused.remove(nxt)
    return path

def _two_opt(path: List[int], duration: List[List[int]]) -> List[int]:
    if tutils and hasattr(tutils, "two_opt"): return tutils.two_opt(path, duration)
    improved=True
    while improved:
        improved=False
        for i in range(1,len(path)-2):
            for k in range(i+1,len(path)-1):
                a,b=path[i-1],path[i]; c,d=path[k],path[k+1]
                if duration[a][b]+duration[c][d] > duration[a][c]+duration[b][d]:
                    path[i:k+1] = reversed(path[i:k+1]); improved=True
    return path

# ── Google helpers ───────────────────────────────────────────────────────────
GOOGLE_DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"
GOOGLE_MATRIX_URL  = "https://maps.googleapis.com/maps/api/distancematrix/json"
ORS_MATRIX_URL     = "https://api.openrouteservice.org/v2/matrix/driving-car"

async def resolve_coords_if_needed(item: "Item") -> "Item":
    if item.lat is not None and item.lng is not None: return item
    if not item.place_id or not GOOGLE_MAPS_API_KEY: return item
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECS) as cli:
        r = await cli.get(GOOGLE_DETAILS_URL, params={
            "place_id": item.place_id, "fields": "geometry/location", "key": GOOGLE_MAPS_API_KEY
        })
        data = r.json()
        if data.get("status") == "OK":
            loc = data.get("result",{}).get("geometry",{}).get("location",{})
            item.lat, item.lng = loc.get("lat"), loc.get("lng")
    return item

async def google_matrix(coords: List[Tuple[float,float]], mode: str):
    if not GOOGLE_MAPS_API_KEY:
        return haversine_matrix(coords)
    points = [f"{lat},{lng}" for (lat,lng) in coords]
    params = {"origins":"|".join(points), "destinations":"|".join(points), "mode":mode, "key":GOOGLE_MAPS_API_KEY}
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECS) as cli:
        r = await cli.get(GOOGLE_MATRIX_URL, params=params)
        r.raise_for_status()
        data = r.json()
    if data.get("status") != "OK":
        return haversine_matrix(coords)
    n=len(coords); dur=[[0]*n for _ in range(n)]; dist=[[0]*n for _ in range(n)]
    rows = data.get("rows", [])
    for i,row in enumerate(rows):
        els=row.get("elements",[])
        for j,el in enumerate(els):
            if el.get("status")=="OK":
                dur[i][j]=int(el["duration"]["value"]); dist[i][j]=int(el["distance"]["value"])
            else:
                d=_haversine_m(*coords[i],*coords[j]); dist[i][j]=int(d); dur[i][j]=int((d/1000)/4.5*3600)
    return dur, dist

async def ors_matrix(coords: List[Tuple[float,float]], mode: str):
    if not OPENROUTESERVICE_API_KEY:
        return haversine_matrix(coords)
    locations = [[lng,lat] for (lat,lng) in coords]
    payload={"locations":locations,"metrics":["duration","distance"]}
    headers={"Authorization":OPENROUTESERVICE_API_KEY,"Content-Type":"application/json"}
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECS) as cli:
        r = await cli.post(ORS_MATRIX_URL, json=payload, headers=headers)
        if r.status_code != 200: return haversine_matrix(coords)
        data = r.json()
    dur = data.get("durations") or []; dist = data.get("distances") or []
    if not dur or not dist: return haversine_matrix(coords)
    return dur, dist

def haversine_matrix(coords: List[Tuple[float,float]]):
    n=len(coords); dur=[[0]*n for _ in range(n)]; dist=[[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i==j: continue
            d=_haversine_m(*coords[i],*coords[j]); dist[i][j]=int(d); dur[i][j]=int((d/1000)/4.5*3600)
    return dur, dist

# ── Schemas ──────────────────────────────────────────────────────────────────
class Item(BaseModel):
    id: Optional[str] = None
    title: str
    place_id: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    day: int = 1
    dwell_min: Optional[int] = None
    tags: List[str] = Field(default_factory=list)

    @field_validator("tags", mode="before")
    @classmethod
    def _coerce_tags(cls, v): return v or []

class TransportPayload(BaseModel):
    user_id: str
    city: Optional[str] = None
    mode: Optional[str] = None
    start_coord: Optional[Tuple[float,float]] = None
    day_start: Optional[str] = None
    day_end: Optional[str] = None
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

# ── App ──────────────────────────────────────────────────────────────────────
app = FastAPI(title="transport-service", version="3.0.0")

@app.get("/health")
async def health(): return {"status":"ok"}

# ── Endpoint ─────────────────────────────────────────────────────────────────
@app.post("/manage_day_wise_itinerary", response_model=TransportResponse)
async def manage_day_wise_itinerary(
    p: TransportPayload,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    mode = (p.mode or DEFAULT_MODE).lower()
    if mode not in ("walking","driving","transit"): mode = DEFAULT_MODE
    if not p.items: raise HTTPException(400, "no_items")

    day = min(i.day for i in p.items if isinstance(i.day,int)) or 1
    day_items = [i for i in p.items if i.day == day]
    if not day_items: raise HTTPException(400, "no_items_for_day")
    if len(day_items) + (1 if p.start_coord else 0) > MATRIX_MAX_SIZE:
        raise HTTPException(400, f"too_many_stops (>{MATRIX_MAX_SIZE})")

    # Resolve coordinates
    day_items = await asyncio.gather(*[resolve_coords_if_needed(i) for i in day_items])
    for it in day_items:
        if it.lat is None or it.lng is None:
            raise HTTPException(400, f"missing_coords_for_item:{it.title}")

    # Coordinates & labels
    coords: List[Tuple[float,float]] = []
    labels: List[str] = []
    if p.start_coord:
        coords.append((float(p.start_coord[0]), float(p.start_coord[1])))
        labels.append("__start__")
    for it in day_items:
        coords.append((it.lat, it.lng))
        labels.append(it.id or it.title)

    # Matrix (with Redis cache)
    cache_key = f"mx:{ROUTING_PROVIDER}:{mode}:{len(coords)}:{hash(str(coords))}:{p.day_start}:{p.day_end}"
    if idempotency_key: cache_key += f":idem:{idempotency_key}"

    cached = await cache_get(cache_key) if REDIS_URL else None
    if cached:
        duration, distance = json.loads(cached)
    else:
        if ROUTING_PROVIDER == "google":
            duration, distance = await google_matrix(coords, "walking" if mode=="transit" else mode)
        else:
            duration, distance = await ors_matrix(coords, mode)
        if REDIS_URL:
            await cache_set(cache_key, json.dumps([duration, distance]), ttl=CACHE_TTL_SEC)

    # Ordering
    path = _two_opt(_nn(duration), duration)
    if p.start_coord:
        if path[0] != 0:
            i0 = path.index(0)
            path = path[i0:] + path[:i0]
        ordered_abs = [idx for idx in path if idx != 0]
        ordered = [day_items[idx-1] for idx in ordered_abs]
        prev_abs = 0
    else:
        ordered = [day_items[idx] for idx in path]
        prev_abs = path[0]

    # Schedule
    day_start_h, day_start_m = _parse_hhmm(p.day_start, DEFAULT_DAY_START)
    day_end_h, day_end_m = _parse_hhmm(p.day_end, DEFAULT_DAY_END)
    cur_h, cur_m = day_start_h, day_start_m

    legs: List[Leg] = []
    out: List[OrderedItem] = []

    def _mx(a: int, b: int) -> Tuple[int,int]:
        return duration[a][b], distance[a][b]

    for i, it in enumerate(ordered):
        cur_abs = labels.index(it.id or it.title)

        if i == 0 and not p.start_coord:
            travel_sec = 0; travel_m = 0
        else:
            travel_sec, travel_m = _mx(prev_abs, cur_abs)
            cur_h, cur_m = _add_minutes(cur_h, cur_m, max(0, travel_sec // 60))

        dwell = it.dwell_min
        if dwell is None:
            is_dining = any(t.lower()=="dining" for t in (it.tags or []))
            dwell = DEFAULT_DWELL_MIN_DINING if is_dining else DEFAULT_DWELL_MIN_SIGHT

        eta_start = _fmt_hhmm(cur_h, cur_m)
        cur_h, cur_m = _add_minutes(cur_h, cur_m, dwell)
        eta_end = _fmt_hhmm(cur_h, cur_m)

        if i > 0 or p.start_coord:
            legs.append(Leg(frm=labels[prev_abs], to=labels[cur_abs], mode=mode,
                            distance_m=int(travel_m), duration_sec=int(travel_sec)))

        out.append(OrderedItem(
            id=it.id, title=it.title, lat=it.lat or 0.0, lng=it.lng or 0.0,
            eta_start=eta_start, eta_end=eta_end, dwell_min=dwell, tags=it.tags or []
        ))
        prev_abs = cur_abs

        if (cur_h*60 + cur_m) > (day_end_h*60 + day_end_m):
            break

    total_m = sum(l.distance_m for l in legs)
    total_s = sum(l.duration_sec for l in legs)

    # Persist route + legs
    try:
        async with get_session() as s:
            rid = await insert_day_route(s, p.user_id, p.city, day, mode,
                                         {"distance_m": total_m, "duration_sec": total_s, "stops": len(out)})
            await bulk_insert_legs(s, rid, [l.model_dump() for l in legs])
            await s.commit()
    except Exception as e:
        print("transport db error:", e)

    return TransportResponse(
        day=day,
        ordered_items=out,
        legs=legs,
        totals={"distance_m": total_m, "duration_sec": total_s, "stops": len(out)},
        errors={}
    )
