
from __future__ import annotations

from typing import Dict, Any, List, Tuple, Optional
from copy import deepcopy
import logging

import httpx

logger = logging.getLogger("transport-service")


def _to_float(v: Any) -> Optional[float]:
    try:
        if v is None:
            return None
        return float(v)
    except Exception:
        return None


def _extract_exp_coords(exp: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    """
    Supports:
      - location_latitude / location_longitude
      - lat/lng
      - latitude/longitude
      - coordinates: [lat, lng]
    """
    lat = _to_float(exp.get("location_latitude") or exp.get("lat") or exp.get("latitude"))
    lng = _to_float(exp.get("location_longitude") or exp.get("lng") or exp.get("lon") or exp.get("longitude"))

    if lat is not None and lng is not None:
        return (lat, lng)

    coords = exp.get("coordinates")
    if isinstance(coords, (list, tuple)) and len(coords) == 2:
        lat2 = _to_float(coords[0])
        lng2 = _to_float(coords[1])
        if lat2 is not None and lng2 is not None:
            return (lat2, lng2)

    return None


def _day_centroid(day_obj: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    """
    Compute centroid using all experience coordinates in the day blocks.
    Returns None if no usable coordinates found.
    """
    pts: List[Tuple[float, float]] = []

    for blk in (day_obj.get("blocks") or []):
        for exp in (blk.get("experiences") or []):
            coords = _extract_exp_coords(exp)
            if coords:
                pts.append(coords)

    if not pts:
        return None

    lat_avg = sum(p[0] for p in pts) / len(pts)
    lng_avg = sum(p[1] for p in pts) / len(pts)
    return (lat_avg, lng_avg)


async def enrich_itinerary_with_closest_restaurants(
    itinerary: Dict[str, Any],
    dining_service_base_url: str,
    limit: int = 6,
) -> Dict[str, Any]:
    """
    Adds day['closest_restaurants'] using DINING service results based on that day's centroid.
    If a day has no coordinate data, removes closest_restaurants for that day (no reuse).
    """
    if not itinerary:
        return itinerary

    base = dining_service_base_url.rstrip("/")

    async with httpx.AsyncClient(timeout=12) as client:
        for day_key, day in itinerary.items():
            centroid = _day_centroid(day)

            # IMPORTANT: if we can't compute coords for THIS day, don't reuse old data
            if not centroid:
                if "closest_restaurants" in day:
                    day.pop("closest_restaurants", None)
                logger.info("restaurants: %s -> no centroid (removed closest_restaurants)", day_key)
                continue

            lat, lng = centroid

            try:

                url = f"{base}/restaurants/nearby"
                params = {"lat": lat, "lng": lng, "limit": limit}

                logger.info("restaurants: %s -> calling %s params=%s", day_key, url, params)

                r = await client.get(url, params=params)
                r.raise_for_status()
                payload = r.json()

                # accept different response shapes
                restaurants = payload.get("restaurants") or payload.get("data") or payload

                if isinstance(restaurants, list):
                    day["closest_restaurants"] = deepcopy(restaurants)
                else:
                    day["closest_restaurants"] = []

                logger.info(
                    "restaurants: %s -> set %s restaurants (lat=%s lng=%s)",
                    day_key,
                    len(day["closest_restaurants"]),
                    lat,
                    lng,
                )

            except Exception as e:
                logger.exception("restaurants: %s -> failed: %s", day_key, e)
                day["closest_restaurants"] = []

    return itinerary
