# admin_client.py
import os, httpx
from typing import Optional, Dict, Any

ADMIN_BASE_URL = os.getenv("ADMIN_BASE_URL", "http://localhost:5209")

def _auth_headers(bearer_token: Optional[str]) -> Dict[str, str]:
    return {"Authorization": f"Bearer {bearer_token}"} if bearer_token else {}

async def get_preferences(user_id: str, bearer_token: Optional[str]) -> Dict[str, Any]:
    url = f"{ADMIN_BASE_URL}/api/admin/users/{user_id}/preferences"
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(url, headers=_auth_headers(bearer_token))
        if r.status_code == 404:
            # not set in .NET yet -> return empty defaults
            return {
                "user_id": user_id,
                "walking_level": None,
                "diet": None,
                "hotel_stars_min": None,
                "per_day_budget": None,
                "favourite_country": None,
                "favourite_food": None,
                "updated_at": None
            }
        r.raise_for_status()
        data = r.json()
        # map .NET -> our schema keys
        return {
            "user_id": user_id,
            "walking_level": data.get("walkingLevel"),
            "diet": data.get("diet"),
            "hotel_stars_min": data.get("hotelStarsMin"),
            "per_day_budget": data.get("perDayBudget"),
            "favourite_country": data.get("favouriteCountry"),
            "favourite_food": data.get("favouriteFood"),
            "updated_at": data.get("updatedAt")
        }

async def put_preferences(
    user_id: str,
    payload: Dict[str, Any],
    bearer_token: Optional[str]
) -> Dict[str, Any]:
    url = f"{ADMIN_BASE_URL}/api/admin/users/{user_id}/preferences"
    body = {
        "walkingLevel": payload.get("walking_level"),
        "diet": payload.get("diet"),
        "hotelStarsMin": payload.get("hotel_stars_min"),
        "perDayBudget": payload.get("per_day_budget"),
        "favouriteCountry": payload.get("favourite_country"),
        "favouriteFood": payload.get("favourite_food")
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.put(url, json=body, headers=_auth_headers(bearer_token))
        r.raise_for_status()
        data = r.json()
        return {
            "user_id": user_id,
            "walking_level": data.get("walkingLevel"),
            "diet": data.get("diet"),
            "hotel_stars_min": data.get("hotelStarsMin"),
            "per_day_budget": data.get("perDayBudget"),
            "favourite_country": data.get("favouriteCountry"),
            "favourite_food": data.get("favouriteFood"),
            "updated_at": data.get("updatedAt")
        }
