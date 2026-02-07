from __future__ import annotations

import os
import json
import logging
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

MEMO_BASE_URL = "http://0.0.0.0:8009"
async def add_to_memory_fun(
    model_response: str,
    user_response: str,
    user_id,
    thread_id: str,
    meta: Optional[Dict[str, Any]] = None,
):
    """
    Asynchronously calls the /add_to_memory endpoint to store a conversation turn.

    Args:
        model_response (str): The AI model's response.
        user_response (str): The user's message.
        thread_id (str): The unique conversation thread ID.

    Returns:
        Dict[str, Any]: A dictionary containing the API's response.
    """

    endpoint = f"{MEMO_BASE_URL}/add_to_memory"
    payload = {
        "model_response": model_response,
        "user_response": user_response,
        "user_id": user_id,
        "thread_id": thread_id,
        "meta": meta or {},
    }

    timeout = aiohttp.ClientTimeout(total=6)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        try:
            async with session.post(endpoint, json=payload) as response:
                response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)
                return await response.json()
        except aiohttp.ClientError as e:
            logger.error(f"❌ Error calling {endpoint}: {e}")
            return {"error": str(e)}

async def search_memory_fun(queries, user_id, thread_id, top_k: int = 8):
    """
    Asynchronously calls the /search_memory endpoint to retrieve relevant memories.

    Args:
        queries (List[str]): The search queries to look up in memory.
        thread_id (str): The unique conversation thread ID.

    Returns:
        Dict[str, Any]: A dictionary containing the search results from the API.
    """
    #print(" search_memory  [call]")
    endpoint = f"{MEMO_BASE_URL}/search_memory"
    payload = {
        "query": queries,
        "user_id": user_id,
    "thread_id": thread_id,
    "top_k": top_k,
    }

    timeout = aiohttp.ClientTimeout(total=6)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        try:
            async with session.post(endpoint, json=payload) as response:
                response.raise_for_status()
                return await response.json()
        except aiohttp.ClientError as e:
            logger.error(f"❌ Error calling {endpoint}: {e}")
            return {"error": str(e)}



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
        dict: A simplified version of the itinerary.
    """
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
    payload = {"user_id": user_id, "queries": queries}

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{SIGHTSEEING_SERVICE_URL}/suggest_experiences", json=payload) as response:
            response.raise_for_status()
            return await response.json()
        
async def call_plan_experience(user_id, user_preferences, considerations, add_experiences, remove_experiences_ids, add_countries, remove_countries_ids, add_regions, remove_regions_ids, add_cities, remove_cities_ids, include_accommodations=False, trip_context=None):
    """
    Call the `/plan_experiences` API endpoint to update or refine a 
    user's personalized travel plan.

    This function sends a JSON payload containing the user's ID, 
    preferences, considerations, and modifications to their plan 
    (such as adding or removing experiences, countries, regions, or cities). 
    The microservice then returns the updated plan as a JSON response.

    Args:
        user_id (str):
            Unique identifier of the user whose travel plan is being updated.
        user_preferences (list[str]):
            Structured preferences for the user (e.g., budget, interests).
        considerations (list[str]):
            Additional planning considerations (e.g., accessibility, 
            travel companions).
        add_experiences (list[str]):
            List of experiences to add to the user's plan.
        remove_experiences_ids (list[str]):
            IDs of experiences to remove from the user's plan.
        add_countries (list[str]):
            Country codes or names to add to the user's travel plan.
        remove_countries_ids (list[str]):
            IDs of countries to remove from the user's plan.
        add_regions (list[str]):
            Region identifiers to add.
        remove_regions_ids (list[str]):
            Region identifiers to remove.
        add_cities (list[str]):
            City identifiers to add.
        remove_cities_ids (list[str]):
            City identifiers to remove.
        include_accommodations (bool):
            Whether to include accommodation suggestions in the response.
        trip_context (dict):
            Full trip context with budget, preferences, dates, etc. for accommodation suggestions.

    Returns:
        dict:
            Parsed JSON response from the `/plan_experiences` microservice, 
             containing the updated travel plan (and accommodations if requested).
    """
    payload = {
        "user_id": user_id,
        "user_preferences": user_preferences,
        "considerations": considerations,
        "add_experiences": add_experiences,
        "remove_experiences_ids": remove_experiences_ids,
        "add_countries": add_countries,
        "remove_countries_ids": remove_countries_ids,
        "add_regions": add_regions,
        "remove_regions_ids": remove_regions_ids,
        "add_cities": add_cities,
        "remove_cities_ids": remove_cities_ids,
        "include_accommodations": include_accommodations,
        "trip_context": trip_context
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{PLANNER_SERVICE_URL}/plan_experience", json=payload) as response:
            response.raise_for_status()
            return await response.json()


async def call_manage_day_wise_itinerary(user_id, considerations, user_starting_location, itinerary_country_updates, itinerary_region_updates, itinerary_city_updates, itinerary_experience_updates):
    """
    Call the `/manage_day_wise_itinerary` API endpoint to update and 
    manage a user's travel itinerary on a day-by-day basis.

    This function sends a JSON payload containing the user's ID, 
    starting location, considerations, and granular updates to the 
    itinerary (countries, regions, cities, and experiences). The 
    microservice processes the request and returns an updated 
    day-wise itinerary.

    Args:
        user_id (str ):
            Unique identifier of the user whose itinerary is being managed.
        considerations (list[str])):
            Additional planning factors (e.g., time constraints, budget, 
            accessibility).
        user_starting_location (list[str])):
            The location (city/coordinates) where the itinerary begins.
        itinerary_country_updates (list[str]):
            Country-level updates (e.g., countries for certain days).
        itinerary_region_updates (list[str]):
            Region-level updates to the day-wise itinerary.
        itinerary_city_updates (list[str]):
            City-level updates to the day-wise itinerary.
        itinerary_experience_updates (list[str]):
            Experience-level updates (e.g., activities, tours) for specific days.

    Returns:
        dict:
            Parsed JSON response from the `/manage_day_wise_itinerary` 
            microservice, typically containing the updated day-wise plan.
    """
    payload = {
        "user_id": user_id,
        "user_starting_location": user_starting_location,
        "considerations": considerations,
        "itinerary_country_updates": itinerary_country_updates,
        "itinerary_region_updates": itinerary_region_updates,
        "itinerary_city_updates": itinerary_city_updates,
        "itinerary_experience_updates": itinerary_experience_updates,
    }
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{PLANNER_SERVICE_URL}/manage_day_wise_itinerary", json=payload) as response:
            response.raise_for_status()
            return await response.json()


async def call_get_updated_state(user_id, user_config):
    payload = {"user_id": user_id}

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{PLANNER_SERVICE_URL}/get_updated_state", json=payload) as resp:
            resp.raise_for_status()
            response = await resp.json()
    logger.debug("✅ Got response from planner service")
    #print(response)
    #print("got the response")
    user_config['experiences'] = response.get('raw_experience_response')
    user_config['itinerary'] = response.get('raw_itinerary_response')
    travel_data_objects = {}
    travel_data_objects['experiences_object'] = response.get('raw_experience_response', [])
    travel_data_objects['day_wise_itinerary_object'] = response.get('raw_itinerary_response',  {})
    travel_data_objects['ideal_route_object'] = response.get('ideal_route_object',  {})
    
    return user_config, travel_data_objects



MEMO_BASE_URL = os.getenv("MEMO_BASE_URL", "http://localhost:8009")
MEMO_SERVICE_TOKEN = os.getenv("MEMO_SERVICE_TOKEN", "internal")

async def add_to_memory_fun(model_response: str, user_response: str, user_id: str, thread_id: str, meta: Dict[str, Any] | None = None):
    endpoint = f"{MEMO_BASE_URL}/add_to_memory"
    payload = {
        "model_response": model_response,
        "user_response": user_response,
        "user_id": user_id,
        "thread_id": thread_id,
        "meta": meta or {},
    }
    headers = {"X-Service-Auth": MEMO_SERVICE_TOKEN}

    logger.debug(f"📞 Calling memory service: add_to_memory (user: {user_id}, thread: {thread_id})")
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(endpoint, json=payload, headers=headers) as response:
                response.raise_for_status()
                result = await response.json()
                logger.debug(f"✅ Memory added successfully")
                return result
        except Exception as e:
            logger.error(f"❌ Memory service error (add): {e}")
            return {"error": str(e)}

async def search_memory_fun(queries: List[str], user_id: str, thread_id: str, top_k: int = 8):
    endpoint = f"{MEMO_BASE_URL}/search_memory"
    payload = {
        "query": queries,
        "user_id": user_id,
        "thread_id": thread_id,
        "top_k": top_k
    }
    headers = {"X-Service-Auth": MEMO_SERVICE_TOKEN}

    logger.debug(f"📞 Calling memory service: search_memory ({len(queries)} queries, top_k={top_k})")
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(endpoint, json=payload, headers=headers) as response:
                response.raise_for_status()
                result = await response.json()
                result_count = len(result.get("results", []))
                logger.debug(f"✅ Memory search returned {result_count} results")
                return result
        except Exception as e:
            logger.error(f"❌ Memory service error (search): {e}")
            return {"error": str(e), "results": []}
