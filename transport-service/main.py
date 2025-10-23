from __future__ import annotations
import os, time, asyncio, math, json
from typing import List, Dict, Any, Optional, Tuple

import httpx
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field, field_validator

ROUTING_PROVIDER = os.getenv("ROUTING_PROVIDER", "google").lower()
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

app = FastAPI(title="transport-service", version="3.0.0")

@app.get("/health")
async def health(): return {"status":"ok"}

def _parse_hhmm(s: Optional[str], default: str) -> Tuple[int,int]:
    s = (s or default).strip()
    try:
        hh, mm = s.split(":"); return int(hh), int(mm)
    except Exception: return (9, 0)

def _fmt_hhmm(h: int, m: int) -> str: return f"{h:02d}:{m:02d}"

def _add_minutes(h: int, m: int, add: int) -> Tuple[int,int]:
    total = h*60 + m + add
    return (max(0,total)//60, max(0,total)%60)

def _haversine_m(a_lat, a_lng, b_lat, b_lng) -> float:
    R=6371000; p=math.pi/180
    x = 0.5 - math.cos((b_lat-a_lat)*p)/2 + math.cos(a_lat*p)*math.cos(b_lat*p)*(1-math.cos((b_lng-a_lng)*p))/2
    return 2*R*math.asin(math.sqrt(x))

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

def _dense_or_fallback(coords: List[Tuple[float,float]],
                       dur: Optional[List[List[Optional[float]]]],
                       dist: Optional[List[List[Optional[float]]]]) -> Tuple[List[List[int]], List[List[int]]]:
    n = len(coords)
    if not dur or not dist:
        return _haversine_matrix(coords)
    out_dur = [[0]*n for _ in range(n)]
    out_dist = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j: continue
            dsec = dur[i][j] if i < len(dur) and j < len(dur[i]) else None
            dmet = dist[i][j] if i < len(dist) and j < len(dist[i]) else None
            if dsec is None or dmet is None:
                hav = _haversine_m(*coords[i], *coords[j])
                out_dist[i][j] = int(hav)
                out_dur[i][j] = int((hav/1000) / 4.5 * 3600)
            else:
                out_dur[i][j] = int(round(float(dsec)))
                out_dist[i][j] = int(round(float(dmet)))
    return out_dur, out_dist

async def google_matrix(coords: List[Tuple[float,float]], mode: str) -> Tuple[List[List[int]], List[List[int]]]:
    if not GOOGLE_MAPS_API_KEY:
        return _haversine_matrix(coords)
    points = [f"{lat},{lng}" for (lat,lng) in coords]; pipe = "|".join(points)
    params = {"origins": pipe, "destinations": pipe, "mode": mode, "key": GOOGLE_MAPS_API_KEY}
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECS) as cli:
        r = await cli.get(GOOGLE_MATRIX_URL, params=params); r.raise_for_status()
        data = r.json()
    if data.get("status") not in ("OK",): return _haversine_matrix(coords)
    rows = data.get("rows", []); n = len(coords)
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
    locations = [[lng, lat] for (lat,lng) in coords]
    payload = {"locations": locations, "metrics": ["duration","distance"]}
    headers = {"Authorization": OPENROUTESERVICE_API_KEY, "Content-Type":"application/json"}
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECS) as cli:
        r = await cli.post(ORS_MATRIX_URL, json=payload, headers=headers)
        if r.status_code != 200: return _haversine_matrix(coords)
        data = r.json()
    dur = data.get("durations"); dist = data.get("distances")
    return _dense_or_fallback(coords, dur, dist)

def _haversine_matrix(coords: List[Tuple[float,float]]) -> Tuple[List[List[int]], List[List[int]]]:
    n = len(coords); dur=[[0]*n for _ in range(n)]; dist=[[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j: continue
            d = _haversine_m(*coords[i], *coords[j]); dist[i][j]=int(d); dur[i][j]=int((d/1000)/4.5*3600)
    return dur, dist

def nearest_neighbor(duration: List[List[int]]) -> List[int]:
    n=len(duration); path=[0]; unused=set(range(1,n))
    INF=10**12
    while unused:
        last=path[-1]; nxt=min(unused, key=lambda j: duration[last][j] if duration[last][j] is not None else INF)
        path.append(nxt); unused.remove(nxt)
    return path

def two_opt(path: List[int], duration: List[List[int]]) -> List[int]:
    improved=True
    while improved:
        improved=False
        for i in range(1,len(path)-2):
            for k in range(i+1,len(path)-1):
                a,b=path[i-1],path[i]; c,d=path[k],path[k+1]
                if duration[a][b]+duration[c][d] > duration[a][c]+duration[b][d]:
                    path[i:k+1] = reversed(path[i:k+1]); improved=True
    return path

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
    frm: str; to: str; mode: str; distance_m: int; duration_sec: int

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

@app.post("/manage_day_wise_itinerary", response_model=TransportResponse)
async def manage_day_wise_itinerary(
    p: TransportPayload, idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    mode = (p.mode or DEFAULT_MODE).lower()
    if mode not in ("walking","driving","transit"): mode = DEFAULT_MODE
    if not p.items: raise HTTPException(400, "no_items")

    try:
        day = min(i.day for i in p.items if isinstance(i.day,int))
    except ValueError:
        day = 1
    day_items = [i for i in p.items if i.day == day]
    if not day_items: raise HTTPException(400, "no_items_for_day")

    if len(day_items) + (1 if p.start_coord else 0) > MATRIX_MAX_SIZE:
        raise HTTPException(400, f"too_many_stops (>{MATRIX_MAX_SIZE})")

    day_items = await asyncio.gather(*[resolve_coords_if_needed(i) for i in day_items])
    for it in day_items:
        if it.lat is None or it.lng is None:
            raise HTTPException(400, f"missing_coords_for_item:{it.title}")

    coords: List[Tuple[float,float]] = []
    labels: List[str] = []
    if p.start_coord:
        coords.append((float(p.start_coord[0]), float(p.start_coord[1]))); labels.append("__start__")
    for it in day_items:
        coords.append((it.lat, it.lng)); labels.append(it.id or it.title)

    duration, distance = await (google_matrix(coords, "walking" if mode=="transit" else mode) if ROUTING_PROVIDER=="google" else ors_matrix(coords, mode))

    path = two_opt(nearest_neighbor(duration), duration)
    if p.start_coord:
        if path[0] != 0:
            i0 = path.index(0); path = path[i0:] + path[:i0]
        ordered_abs = [idx for idx in path if idx != 0]
        ordered = [day_items[idx-1] for idx in ordered_abs]
        prev_abs = 0
    else:
        ordered = [day_items[idx] for idx in path]
        prev_abs = path[0]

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

    return TransportResponse(
        day=day,
        ordered_items=out,
        legs=legs,
        totals={"distance_m": total_m, "duration_sec": total_s, "stops": len(out)},
        errors={}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8007)