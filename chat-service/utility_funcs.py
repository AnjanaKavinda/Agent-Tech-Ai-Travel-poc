import os
from dotenv import load_dotenv
load_dotenv()
qry_key = os.getenv('qry')
import aiohttp
import json
from agent_prompts_schemas import FollowUpQueryList, query_generte_system_instructions

#from google.genai import types
#from google import genai
#client_qry = genai.Client(api_key=qry_key)

from my_gemini_client import GeminiClient, types

client_qry = GeminiClient(api_key=qry_key)


MEMO_BASE_URL = "http://0.0.0.0:8009"
async def add_to_memory_fun(model_response: str, user_response: str, user_id, thread_id: str):
    """
    Asynchronously calls the /add_to_memory endpoint to store a conversation turn.

    Args:
        model_response (str): The AI model's response.
        user_response (str): The user's message.
        thread_id (str): The unique conversation thread ID.

    Returns:
        Dict[str, Any]: A dictionary containing the API's response.
    """
    print(" add_to_memory  [call]")
    print( " PLACEHOLDE ACTIVATED> REMOVE THIS LATER !!!!!!!!!!!")
    return None
    endpoint = f"{MEMO_BASE_URL}/add_to_memory"
    payload = {
        "model_response": model_response,
        "user_response": user_response,
        "user_id": user_id,
        "thread_id": thread_id
    }

    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(endpoint, json=payload) as response:
                response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)
                return await response.json()
        except aiohttp.ClientError as e:
            print(f"Error calling {endpoint}: {e}")
            return {"error": str(e)}



async def search_memory_fun(queries, user_id, thread_id):
    """
    Asynchronously calls the /search_memory endpoint to retrieve relevant memories.

    Args:
        queries (List[str]): The search queries to look up in memory.
        thread_id (str): The unique conversation thread ID.

    Returns:
        Dict[str, Any]: A dictionary containing the search results from the API.
    """
    print(" search_memory  [call]")
    endpoint = f"{MEMO_BASE_URL}/search_memory"
    payload = {
        "query": queries,
        "user_id": user_id,
        "thread_id": thread_id
    }

    print( " PLACEHOLDE ACTIVATED> REMOVE THIS LATER !!!!!!!!!!!")
    return {" The Database simply dont ahve enough user data to decide. "}
    return None

    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(endpoint, json=payload) as response:
                response.raise_for_status()
                return await response.json()
        except aiohttp.ClientError as e:
            print(f"Error calling {endpoint}: {e}")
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
    import uuid
    #return str(uuid.uuid4())
    return '51'

def populate_config_for_this_user(user_id, config_for_this_user):
    # Dummy implementation, replace with real logic
    return config_for_this_user





def generate_follow_up_queries(user_messge, last_reply, user_profile):
    """
    Generate exactly 4 follow-up queries based on the supervisor's last reply
    and the user's travel-related profile/preferences.

    Args:
        last_reply (str): The last reply from the supervisor agent
        user_profile (str): User's travel profile/preferences/personality
    
    Returns:
        List[str]: A list of exactly 4 follow-up queries
    """


    # Format the user input
    input_message = {
        'role': 'user',
        'parts': [{
            'text': (
                f"user_query: {user_messge}\n"
                f"assistant_response: {last_reply}\n"
                f"user profile data: {user_profile}"
            )
        }]
    }

    try:

        response = client_qry.models.generate_content(
                    model="gemini-2.5-flash",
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
            print(' RMEMEBR TP REMOVE THIS')
            print(parsed)
            return parsed
            #return parsed.get("follow_up_queries", [])

    except Exception as e:
        print("Error generating follow-up queries:", e)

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




BASE_URL = "http://0.0.0.0:8005"  # replace with your server URL

async def call_suggest_experience(user_id, queries):
    payload = {"user_id": user_id, "queries": queries}

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{BASE_URL}/suggest_experience", json=payload) as response:
            response.raise_for_status()
            return await response.json()
        
async def call_plan_experience(user_id, user_preferences, considerations, add_experiences, remove_experiences_ids, add_countries, remove_countries_ids, add_regions, remove_regions_ids, add_cities, remove_cities_ids):
    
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
        "remove_cities_ids": remove_cities_ids
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{BASE_URL}/plan_experiences", json=payload) as response:
            response.raise_for_status()
            return await response.json()


async def call_manage_day_wise_itinerary(user_id, considerations, user_starting_location, itinerary_country_updates, itinerary_region_updates, itinerary_city_updates, itinerary_experience_updates):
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
        async with session.post(f"{BASE_URL}/manage_day_wise_itinerary", json=payload) as response:
            response.raise_for_status()
            return await response.json()


async def call_get_updated_state(user_id, user_config):
    payload = {"user_id": user_id}

    async with aiohttp.ClientSession() as session:
        async with session.post(f"{BASE_URL}/get_updated_state", json=payload) as resp:
            resp.raise_for_status()
            response = await resp.json()

    user_config['experiences'] = response.get('raw_experience_response')
    user_config['itinerary'] = response.get('raw_itinerary_response')
    travel_data_objects = {}
    travel_data_objects['experiences_object'] = response.get('raw_experience_response', [])
    travel_data_objects['day_wise_itinerary_object'] = response.get('raw_itinerary_response',  {})

    return user_config, travel_data_objects