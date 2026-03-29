from __future__ import annotations

import os
import json
import logging
import asyncio
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiohttp
from dotenv import load_dotenv
from google.genai import types
from google import genai

from agent_prompts_schemas import FollowUpQueryList, query_generte_system_instructions
from cache_layer import Cache, make_cache_key

# Setup logger
logger = logging.getLogger("chat-service.utility")

# Load environment variables with explicit path (avoid import-time surprises)
_env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=_env_path)

# Cache (Redis if configured, otherwise in-memory)
_cache = Cache()

# 🚀 OPTIMIZATION: Global HTTP session for connection pooling
_http_session: Optional[aiohttp.ClientSession] = None

async def get_http_session() -> aiohttp.ClientSession:
    """Get or create a shared HTTP session for connection pooling."""
    global _http_session
    if _http_session is None or _http_session.closed:
        connector = aiohttp.TCPConnector(
            limit=100,  # Max 100 concurrent connections
            limit_per_host=30,  # Max 30 per service
            ttl_dns_cache=300,  # Cache DNS for 5 minutes
            enable_cleanup_closed=True
        )
        timeout = aiohttp.ClientTimeout(total=120, connect=10)
        _http_session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={"User-Agent": "TravelPlannerAgent/1.0"}
        )
        logger.info("✅ HTTP connection pool initialized")
    return _http_session

async def close_http_session():
    """Close the shared HTTP session on shutdown."""
    global _http_session
    if _http_session and not _http_session.closed:
        await _http_session.close()
        logger.info("✅ HTTP connections closed")

# Lazy client initialization to avoid import errors if key is missing
_client_qry = None

def get_query_client():
    """Get or create the genai client for query generation."""
    global _client_qry
    if _client_qry is None:
        qry_key = os.getenv('qry') or os.getenv('GOOGLE_GEMINI_API_KEY')
        if not qry_key:
            logger.error("❌ Missing API key for query generation")
            raise ValueError("Missing API key: set 'qry' or 'GOOGLE_GEMINI_API_KEY' in .env")
        _client_qry = genai.Client(api_key=qry_key)
        logger.debug("✅ Query client initialized")
    return _client_qry

from db.session import ensure_schema, get_session

async def connect_database() -> None:
    # Ensure tables exist (no-op after first time)
    await ensure_schema()

# Memory service URL (Docker internal networking)
MEMO_BASE_URL = os.getenv("MEMORY_SERVICE_URL", "http://memory-service:8000")
SERVICE_TOKEN = os.getenv("SERVICE_TOKEN", "internal")

async def add_to_memory_fun(
    model_response: str,
    user_response: str,
    user_id,
    thread_id: str,
    meta: Optional[Dict[str, Any]] = None,
):
    """
    Store conversation turn in memory (fire-and-forget, non-blocking).
    Returns immediately, memory storage happens in background.
    
    🚀 OPTIMIZATION: This function returns instantly without waiting for embeddings.
    Memory storage completes in the background (typically 10-60 seconds).
    """
    endpoint = f"{MEMO_BASE_URL}/add_to_memory"
    
    payload = {
        "model_response": model_response,
        "user_response": user_response,
        "user_id": user_id,
        "thread_id": thread_id,
        "meta": meta or {},
    }
    
    headers = {"X-Service-Auth": SERVICE_TOKEN}

    try:
        # 🚀 Fire-and-forget: Don't wait for response
        asyncio.create_task(_background_memory_store(endpoint, payload, headers))
        logger.info(f"💾 Memory storage queued (background task)")
        # Return immediately
        return {"status": "queued", "background_task": True}
    except Exception as e:
        logger.error(f"❌ Error queueing memory storage: {e}")
        return {"error": str(e)}

async def _background_memory_store(endpoint: str, payload: Dict, headers: Dict):
    """Background task for memory storage (doesn't block main flow)."""
    try:
        session = await get_http_session()
        async with session.post(
            endpoint, 
            json=payload, 
            headers=headers, 
            timeout=aiohttp.ClientTimeout(total=60)
        ) as response:
            if response.status == 200:
                result = await response.json()
                logger.info(f"✅ Memory stored in background: {result.get('status')}")
            else:
                logger.warning(f"⚠️ Memory storage returned {response.status}")
    except asyncio.TimeoutError:
        logger.error("❌ Background memory storage timed out (60s)")
    except Exception as e:
        logger.error(f"❌ Background memory storage failed: {e}", exc_info=True)

async def search_memory_fun(queries, user_id, thread_id, top_k: int = 8):
    """
    Search memory with fast timeout (don't slow down responses).
    
    🚀 OPTIMIZATION: 3-second timeout with graceful degradation.
    If memory search times out, continues without memories rather than failing.
    """
    endpoint = f"{MEMO_BASE_URL}/search_memory"
    payload = {
        "query": queries,
        "user_id": user_id,
        "thread_id": thread_id,
        "top_k": top_k,
    }
    
    headers = {"X-Service-Auth": SERVICE_TOKEN}

    try:
        session = await get_http_session()
        # 🚀 OPTIMIZATION: Shorter timeout (3s) with connection pooling
        async with session.post(
            endpoint, 
            json=payload, 
            headers=headers, 
            timeout=aiohttp.ClientTimeout(total=3)
        ) as response:
            if response.status == 200:
                result = await response.json()
                logger.debug(f"✅ Memory search returned {len(result.get('results', []))} results")
                return result
            else:
                logger.warning(f"⚠️ Memory search returned {response.status}")
                return {"results": [], "total": 0}
    except asyncio.TimeoutError:
        logger.warning("⚠️ Memory search timed out (3s) - continuing without memories")
        return {"results": [], "total": 0}
    except Exception as e:
        logger.error(f"❌ Error searching memory: {e}")
        return {"results": [], "total": 0}



def fetch_conversation_thread_from_db(user_id, thread_id):
    """
    Query your database's conversation_thread_table to get the conversation history and user config
    for the given user_id and thread_id.
    Return dict with keys: conversation_history (list), user_config (dict)
    Return None if not found.
    """
    # TODO: Implement real DB query here
    pass

def save_conversation_thread_to_db(user_id, thread_id, conversation_history, user_config):
    """
    Save or update conversation_thread_table with conversation_history and user_config
    for the given user_id and thread_id.
    """
    # TODO: Implement real DB save here
    pass



def connect_database_and_get_a_thread_id():
    # Dummy implementation, replace with real DB logic

    return '51'

def populate_config_for_this_user(user_id, config_for_this_user):
    # Dummy implementation, replace with real logic
    return config_for_this_user





async def generate_follow_up_queries(user_messge, last_reply, user_profile, trip_context=None):
    """
    Generate exactly 4 follow-up queries based on the supervisor's last reply
    and the user's travel-related profile/preferences.

    Args:
        user_messge (str): The user's message
        last_reply (str): The last reply from the supervisor agent
        user_profile (str): User's travel profile/preferences/personality
        trip_context (str, optional): Current trip planning context (destination, dates, budget, interests already provided)
    
    Returns:
        List[str]: A list of exactly 4 follow-up queries
    """

    logger.debug(f"🔄 Generating follow-up queries for message: {user_messge[:50]}...")

    # Build context string
    context_info = f"user profile data: {user_profile}"
    if trip_context:
        context_info += f"\n\ntrip_context_already_provided: {trip_context}"
    
    # Format the user input
    input_message = {
        'role': 'user',
        'parts': [{
            'text': (
                f"user_query: {user_messge}\n"
                f"assistant_response: {last_reply}\n"
                f"{context_info}"
            )
        }]
    }

    cache_key = make_cache_key(
        "followups",
        {"user_message": user_messge, "last_reply": last_reply, "user_profile": user_profile, "trip_context": trip_context or ""},
    )
    cached = _cache.get_json(cache_key)
    if cached is not None:
        return cached

    # Get model name from environment variable
    query_model_name = os.getenv("QUERY_MODEL_NAME", "gemini-2.0-flash")
    
    try:
        client = get_query_client()
        logger.debug(f"📤 Calling {query_model_name} for follow-up generation...")
        response = await client.aio.models.generate_content(
                    model=query_model_name,
                    contents=input_message,
                    config=types.GenerateContentConfig(
                        system_instruction=query_generte_system_instructions,
                        response_mime_type="application/json",
                        response_schema=FollowUpQueryList
                    )
                )
        
        if response.candidates:
            raw_response = response.candidates[0].content.parts[0].text
            parsed = json.loads(raw_response)
            parsed = parsed.get("follow_up_queries", [])
            logger.info(f"✅ Generated {len(parsed)} follow-up queries")
            logger.debug(f"Queries: {parsed}")
            _cache.set_json(cache_key, parsed)
            return parsed
        else:
            logger.warning(f"⚠️  No candidates in follow-up generation response")

    except Exception as e:
        logger.error(f"❌ Error generating follow-up queries: {e}")

    return []


def simplify_experiences(experience_data):
    """
    Convert a nested experience dataset into a minimal structure while preserving names.
    
    Keeps:
    - country_id, country_name
    - region_id, region_name
    - city_id, city_name
    - experience_id, experience_name

    Parameters
    ----------
    experience_data : list of dict
        The full nested list of country → region → city → experiences data.
    
    Returns
    -------
    list of dict
        Simplified data with the same hierarchy but only ID and name fields.
    """
    simplified_data = []

    for country in experience_data:
        simplified_country = {
            "country_id": country["id"],
            "country_name": country.get("name", ""),
            "regions": []
        }

        for region in country.get("regions", []):
            simplified_region = {
                "region_id": region["id"],
                "region_name": region.get("name", ""),
                "cities": []            }

            for city in region.get("cities", []):
                simplified_city = {
                    "city_id": city["id"],
                    "city_name": city.get("name", ""),
                    "experiences": []
                }
                for exp in city.get("experiences", []):
                    simplified_city["experiences"].append({
                        "experience_id": exp["id"],
                        "experience_name": exp.get("name", "")
                    })
                simplified_region["cities"].append(simplified_city)

            simplified_country["regions"].append(simplified_region)

        simplified_data.append(simplified_country)

    return simplified_data


def simplify_itinerary(itinerary_dict):
    """
    Simplifies an itinerary dictionary by extracting key IDs and experience IDs.

    Args:
        itinerary_dict (dict): The original itinerary dictionary.

    Returns:
        dict: A simplified version of the itinerary, or empty dict if input is None.
    """
    # ✅ FIX: Handle None or invalid input
    if not itinerary_dict or not isinstance(itinerary_dict, dict):
        logger.warning(f"⚠️  simplify_itinerary received invalid input: {type(itinerary_dict)}")
        return {}
    
    simplified_itinerary = {}

    # Iterate through each day in the provided itinerary
    for day_key, day_info in itinerary_dict.items():
        # Create a new entry for the day in the simplified dictionary
        simplified_itinerary[day_key] = {
            "day_id": day_info.get("day_id"),
            "blocks": []
        }
        
        # Iterate through each block of the current day
        for block in day_info.get("blocks", []):
            # Extract only the experience IDs that start with 'exp_'
            experience_ids = [
                exp_id for exp_id in block.get("experiences_time_allocation", {}).keys()
                if exp_id.startswith("exp_")
            ]
            
            # Create a dictionary with only the required block information
            simplified_block = {
                "block_id": block.get("block_id"),
                "city_id": block.get("city_id"),
                "region_id": block.get("region_id"),
                "country_id": block.get("country_id"),
                "experience_ids": experience_ids
            }
            # Append the simplified block to the list for the current day
            simplified_itinerary[day_key]["blocks"].append(simplified_block)

    return simplified_itinerary


# Query deduplication helper - preserves order, removes duplicates
@lru_cache(maxsize=100)
def _deduplicate_queries(queries_tuple):
    """Deduplicate queries while preserving order. Cached to avoid recomputation."""
    return list(dict.fromkeys(queries_tuple))


# Service URLs - use Docker service names for inter-service communication
SIGHTSEEING_SERVICE_URL = os.getenv("SIGHTSEEING_SERVICE_URL", "http://sightseeing-service:8000")
PLANNER_SERVICE_URL = os.getenv("PLANNER_SERVICE_URL", "http://travel-planner-service:8000")

async def call_suggest_experience(user_id, queries):
    """
    Call the external `/suggest_experiences` API endpoint to retrieve
    personalized experience suggestions for a given user.

    This function sends a JSON payload containing the user ID and a list
    of query strings, then returns the parsed JSON response from the API.

    Args:
        user_id (str):
            Unique identifier of the user for whom to fetch experience 
            suggestions.
        queries (list[str]):
            A collection of query terms or objects representing the 
            user's search intent.

    Returns:
        dict:
            Parsed JSON response from the `/suggest_experiences` microservice endpoint

    """
    # Deduplicate queries to reduce API load
    queries = _deduplicate_queries(tuple(queries)) if queries else []
    payload = {"user_id": user_id, "queries": queries}

    # Use connection pool for faster requests
    session = await get_http_session()
    async with session.post(f"{SIGHTSEEING_SERVICE_URL}/suggest_experiences", json=payload) as response:
        response.raise_for_status()
        return await response.json()
        
async def call_plan_experience(user_id, user_preferences, considerations, add_experiences, remove_experiences_ids, add_countries, remove_countries_ids, add_regions, remove_regions_ids, add_cities, remove_cities_ids, include_accommodations=False, trip_context=None):
    """
    Call the `/plan_experience` API endpoint to create/update a user's travel itinerary.
    
    ✅ FIX: Transforms agent parameters into the PlannerRequest schema that the endpoint expects.

    Args:
        user_id (str): User ID
        user_preferences (list[str]): User preferences (interests, etc.)
        considerations (list[str]): Additional considerations
        add_experiences (list[str]): Experiences to add (not directly used - handled by prefs)
        add_countries (list[str]): Countries to add (used as destination)
        add_cities (list[str]): Cities to add (used as destination)
        include_accommodations (bool): Whether to include accommodation suggestions
        trip_context (TripContext): Trip context object with destination, dates, budget, etc.

    Returns:
        dict: Response from planner service with itinerary
    """
    # ✅ FIX: Extract required fields from trip_context
    if not trip_context:
        logger.error("❌ call_plan_experience: trip_context is None")
        return {
            "error": "missing_trip_context",
            "summarized_experience_response": "Unable to create plan - missing trip information"
        }
    
    # Build destination from trip_context or add_cities/add_countries
    destination = None
    if hasattr(trip_context, 'destination') and trip_context.destination:
        destination = trip_context.destination
    elif add_cities:
        destination = add_cities if len(add_cities) > 1 else add_cities[0]
    elif add_countries:
        destination = add_countries if len(add_countries) > 1 else add_countries[0]
    
    if not destination:
        logger.error("❌ call_plan_experience: No destination found")
        return {
            "error": "missing_destination",
            "summarized_experience_response": "Unable to create plan - no destination specified"
        }
    
    # Extract dates
    if not (hasattr(trip_context, 'start_date') and trip_context.start_date):
        logger.error("❌ call_plan_experience: No start_date found")
        return {
            "error": "missing_dates",
            "summarized_experience_response": "Unable to create plan - no travel dates specified"
        }
    
    depart_date = trip_context.start_date
    return_date = trip_context.end_date if (hasattr(trip_context, 'end_date') and trip_context.end_date) else trip_context.start_date
    
    # Extract travelers count
    pax = 1  # default
    if hasattr(trip_context, 'travelers') and trip_context.travelers:
        pax = trip_context.travelers.adults + trip_context.travelers.children + trip_context.travelers.infants
    elif hasattr(trip_context, 'num_travelers') and trip_context.num_travelers:
        pax = trip_context.num_travelers
    
    # Extract budget
    budget = None
    if hasattr(trip_context, 'budget') and trip_context.budget:
        if hasattr(trip_context.budget, 'total') and trip_context.budget.total is not None:
            try:
                budget = float(trip_context.budget.total)
            except (ValueError, TypeError):
                logger.warning(f"Could not convert budget.total to float: {trip_context.budget.total}")
                budget = None
    
    # Build prefs from interests and preferences
    prefs = {}
    if hasattr(trip_context, 'interests') and trip_context.interests:
        prefs['interests'] = trip_context.interests
    if user_preferences:
        prefs['user_preferences'] = user_preferences
    if considerations:
        prefs['considerations'] = considerations
    
    # Build the correct PlannerRequest payload
    # ✅ FIX: Convert date objects to ISO format strings for JSON serialization
    payload = {
        "user_id": user_id,
        "destination": destination,
        "depart_date": depart_date.isoformat() if hasattr(depart_date, 'isoformat') else str(depart_date),
        "return_date": return_date.isoformat() if hasattr(return_date, 'isoformat') else str(return_date),
        "pax": pax,
        "budget": budget,
        "prefs": prefs,
        "include_accommodations": include_accommodations,
        "trip_context": trip_context.model_dump(mode='json') if hasattr(trip_context, 'model_dump') else None
    }
    
    logger.info(f"🚀 Calling /plan_experience with destination={destination}, dates={depart_date} to {return_date}, pax={pax}, budget={budget}")

    try:
        # Use connection pool for faster requests
        session = await get_http_session()
        async with session.post(f"{PLANNER_SERVICE_URL}/plan_experience", json=payload) as response:
            response.raise_for_status()
            result = await response.json()
            
            # Transform response to match expected format
            # The endpoint returns: {"itinerary": [...], "errors": {}, "accommodations": {...}}
            # We need to return: {"summarized_experience_response": "...", ...}
            
            itinerary_count = len(result.get('itinerary', []))
            
            # Calculate duration from dates
            duration_days = 3  # default
            if hasattr(trip_context, 'duration_days') and trip_context.duration_days:
                duration_days = trip_context.duration_days
            elif trip_context.start_date and trip_context.end_date:
                try:
                    # Ensure dates are date objects, not strings
                    from datetime import date as date_type
                    start = trip_context.start_date if isinstance(trip_context.start_date, date_type) else date_type.fromisoformat(str(trip_context.start_date))
                    end = trip_context.end_date if isinstance(trip_context.end_date, date_type) else date_type.fromisoformat(str(trip_context.end_date))
                    delta = end - start
                    duration_days = delta.days + 1  # inclusive
                except (ValueError, TypeError, AttributeError) as e:
                    logger.warning(f"Could not calculate duration from dates: {e}")
                    duration_days = 3  # fallback
            
            summary = f"✅ Created a {duration_days}-day itinerary for {destination} with {itinerary_count} activities!"
            
            logger.info(f"📝 Plan summary: {summary}")
            
            return {
                "summarized_experience_response": summary,
                "itinerary": result.get('itinerary', []),
                "accommodation_summary": result.get('accommodation_summary'),
                "accommodations": result.get('accommodations'),
                "errors": result.get('errors', {})
            }
    except aiohttp.ClientResponseError as e:
        logger.error(f"❌ Planner service error: {e.status} - {e.message}")
        return {
            "error": f"planner_service_error_{e.status}",
            "summarized_experience_response": f"Unable to create plan - service returned error {e.status}"
        }
    except Exception as e:
        logger.error(f"❌ Unexpected error calling plan_experience: {e}")
        return {
            "error": "unexpected_error",
            "summarized_experience_response": f"Unable to create plan - unexpected error: {str(e)}"
        }



# Duplicate memory functions removed - using definitions from lines 48-120

# Duplicate memory functions removed - using definitions from lines 48-120

async def call_search_accommodations(
    city: str,
    checkin_date: Optional[str] = None,
    checkout_date: Optional[str] = None,
    guests: int = 2,
    price_range: Optional[str] = None,
    stars_min: Optional[int] = None,
    limit: int = 5
) -> Dict[str, Any]:
    """
    Search for accommodations in a given city using the accommodation service.
    
    Args:
        city (str): City name to search in
        checkin_date (str, optional): Check-in date (YYYY-MM-DD format)
        checkout_date (str, optional): Check-out date (YYYY-MM-DD format)
        guests (int): Number of guests (default: 2)
        price_range (str, optional): "$", "$$", "$$$", or "$$$$"
        stars_min (int, optional): Minimum star rating (3, 4, or 5)
        limit (int): Maximum number of results (default: 5)
    
    Returns:
        dict: Response from accommodation service with hotel listings
        {
            "city": str,
            "results": [
                {
                    "name": str,
                    "images": [str],
                    "rating": float,
                    "price_level": str,
                    "address": str,
                    "map_url": str,
                    ...
                }
            ],
            "total_found": int
        }
    """
    ACCOMMODATION_SERVICE_URL = os.getenv("ACCOMMODATION_SERVICE_URL", "http://accommodation-service:8006")
    endpoint = f"{ACCOMMODATION_SERVICE_URL}/search"
    
    payload = {
        "city": city,
        "guests": guests,
        "limit": limit
    }
    
    # Add optional parameters if provided
    if checkin_date:
        payload["checkin_date"] = checkin_date
    if checkout_date:
        payload["checkout_date"] = checkout_date
    if price_range:
        payload["price_range"] = price_range
    if stars_min:
        payload["stars_min"] = stars_min
    
    logger.info(f"🏨 Searching accommodations: {city} | price: {price_range} | stars: {stars_min}+ | limit: {limit}")
    
    try:
        # Use connection pool for faster requests
        session = await get_http_session()
        timeout = aiohttp.ClientTimeout(total=10)  # 10s timeout per request
        async with session.post(endpoint, json=payload, timeout=timeout) as response:
            if response.status == 200:
                result = await response.json()
                result_count = len(result.get("results", []))
                logger.info(f"✅ Found {result_count} accommodations in {city}")
                return result
            else:
                error_text = await response.text()
                logger.error(f"❌ Accommodation service error ({response.status}): {error_text}")
                return {
                    "error": f"HTTP {response.status}",
                    "city": city,
                    "results": [],
                    "total_found": 0,
                        "message": error_text
                    }
    except aiohttp.ClientError as e:
        logger.error(f"❌ Accommodation service connection error: {e}")
        return {
            "error": "connection_failed",
            "city": city,
            "results": [],
            "total_found": 0,
            "message": str(e)
        }
    except Exception as e:
        logger.error(f"❌ Unexpected error calling accommodation service: {e}")
        return {
            "error": "unexpected_error",
            "city": city,
            "results": [],
            "total_found": 0,
            "message": str(e)
        }
