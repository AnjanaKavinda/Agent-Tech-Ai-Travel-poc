from utilit_system_instructions_schemas import *
import json


from collections import OrderedDict

import time


RPM = 5  # llm provider allowed requests per minute. you can also reduce this if the TPM limit is reaching

import asyncio

import aiohttp
import re

ACCESS_TOKEN = "ACCESS_TOKEN" # confidnetal . never store in the .env
PROJECT_ID = "PROJECT_ID"  # google cloud project id or project number




from dotenv import load_dotenv
import os
load_dotenv()  # loads .env
api_key_1 = os.getenv('API_KEY_1')
api_key_2 = os.getenv('API_KEY_2')
api_key_3 = os.getenv('API_KEY_3')
api_key_4 = os.getenv('API_KEY_4')
api_key_5 = os.getenv('API_KEY_5')
api_key_6 = os.getenv('API_KEY_6')



# Import Google Gemini SDK
from google.genai import types
from google import genai
# Define the grounding tool
grounding_tool = types.Tool(
    google_search=types.GoogleSearch())

gemini_client_initial_plan = genai.Client(api_key=api_key_1)
gemini_client_initial_high_level_plan = genai.Client(api_key=api_key_2)
update_high_level_itinerary_client = genai.Client(api_key=api_key_2)


gemini_client_city_update_group =  genai.Client(api_key=api_key_3)

gemini_client_day_allocator= genai.Client(api_key=api_key_4)
gemini_client_day_allocator_update = genai.Client(api_key=api_key_4)


single_city_plan_build_client =  genai.Client(api_key=api_key_5)
update_city_level_itinerary_client = genai.Client(api_key=api_key_6)




async def run_all_initial_funcs(
    request,
    location_hierarchy,
    cities_data,
    itinerary_country_updates,
    itinerary_region_updates,
    itinerary_city_updates,
    id_map, itinerary_experience_updates, new_experiences_by_city, remove_experiences_by_city,
    considerations
):

    """
    Executes three third-party API functions concurrently when their respective
    conditions are met. By running all eligible functions
    in parallel, overall runtime is minimized compared to sequential execution.
    """

    tasks = {}
    high_level_itinerary = None
    route_optz_reslt = None
    city_days_updates = None
    city_experience_updates = None




    tasks["func_1"] = asyncio.create_task(
        handle_first_time_call(
            request,
            location_hierarchy
        )
    )
    
    tasks["func_2"] = asyncio.create_task(
        process_route_optz(cities_data)
    )


    tasks["func_3"] = asyncio.create_task(
        find_city_updates(
            id_map,
            itinerary_country_updates, itinerary_region_updates, itinerary_city_updates,
            itinerary_experience_updates, new_experiences_by_city, remove_experiences_by_city,
            considerations
        )
    )

    # --- Run everything concurrently ---
    if tasks:
        await asyncio.gather(*tasks.values())

    # --- Collect results ---

    # func 1
    if "func_1" in tasks:
        high_level_itinerary = tasks["func_1"].result()

    # func 2
    if "func_2" in tasks:
        route_optz_reslt = tasks["func_2"].result()

    # func 3
    if "func_3" in tasks:
        city_days_updates, city_experience_updates = tasks["func_3"].result()

    return high_level_itinerary, route_optz_reslt, city_days_updates, city_experience_updates




async def run_all_update_funcs(
    last_high_level_itinerary,
    last_route_optz,
    itinerary_country_updates, new_countries_add, countries_remove,
    itinerary_region_updates, new_regions_add_by_country, regions_remove_by_country,
    itinerary_city_updates, new_cities_add_by_region, cities_remove_by_region,
    last_experiences_data, new_experiences_data,
    new_id_map, itinerary_experience_updates, new_experiences_by_city, remove_experiences_by_city,
    considerations
):

    """
    Executes three third-party API functions concurrently when their respective
    conditions are met. Each function’s result is collected and returned while
    preserving fallback logic (e.g., using previous results if no new data is
    available). The second function’s results are merged with the previous state
    and filtered to include only valid cities. By running all eligible functions
    in parallel, overall runtime is minimized compared to sequential execution.
    """

    tasks = {}
    new_high_level_itinerary = None
    route_optz_reslt = None
    city_days_updates = None
    city_experience_updates = None

    # first update high level version
    if itinerary_country_updates or new_countries_add or countries_remove or itinerary_region_updates or new_regions_add_by_country or regions_remove_by_country or itinerary_city_updates or new_cities_add_by_region or cities_remove_by_region:
        tasks["func_1"] = asyncio.create_task(
            update_high_level_itinerary__via_LLM(
                last_high_level_itinerary,
                itinerary_country_updates, new_countries_add, countries_remove,
                itinerary_region_updates, new_regions_add_by_country, regions_remove_by_country,
                itinerary_city_updates, new_cities_add_by_region, cities_remove_by_region,
                considerations
            )
        )
    else:
        new_high_level_itinerary = last_high_level_itinerary

    
    # then find any new cities or expereinces chaged cities and call route optimze for them
    changed_cities = find_changed_cities(last_experiences_data, new_experiences_data)
    if changed_cities:
        tasks["func_2"] = asyncio.create_task(
            process_route_optz(changed_cities)
        )
    else:
        # there are no new cities or any exp changes to previous cities.
        route_optz_reslt = last_route_optz



    # Group all city related updates by  city ID (always runs)
    tasks["func_3"] = asyncio.create_task(
        find_city_updates(
            new_id_map,
            itinerary_country_updates, itinerary_region_updates, itinerary_city_updates,
            itinerary_experience_updates, new_experiences_by_city, remove_experiences_by_city,
            considerations
        )
    )


    # --- Run everything concurrently ---
    if tasks:
        await asyncio.gather(*tasks.values())

    # --- Collect results ---

    # func 1
    if "func_1" in tasks:
        new_high_level_itinerary = tasks["func_1"].result()

    # func 2
    if "func_2" in tasks:
        new_route_optz_reslt = tasks["func_2"].result()
        route_optz_reslt = last_route_optz | new_route_optz_reslt  # merge dicts (Python 3.9+)

    # func 3
    if "func_3" in tasks:
        city_days_updates, city_experience_updates = tasks["func_3"].result()

    return new_high_level_itinerary, route_optz_reslt, city_days_updates, city_experience_updates



async def process_batches(data_list, func, label, rpm):
    """Generic batch processor with rate-limiting for RPM."""
    results = []
    for i in range(0, len(data_list), rpm):
        batch = data_list[i:i+rpm]
        print(f"=== {label} Batch {i//rpm + 1} | Items {i} to {i+len(batch)-1} ===")

        tasks = [func(item) for item in batch]
        batch_results = await asyncio.gather(*tasks)
        results.extend(batch_results)

        print(f"--- Finished {label} Batch {i//rpm + 1} ---\n")

        if i + rpm < len(data_list):
            print("⚠️  Reached RPM limit. Sleeping 60s before next batch...\n")
            await asyncio.sleep(60)

    return results


async def batch_process(data_list, update_data_list, location_hierarchy):
    """
    Concurrently processes city data for new itineraries and updates existing ones.

    Handles both new itinerary creation and updates using a shared batching
    strategy with per-minute rate limiting. Returns a dictionary mapping each
    city ID to its fully built day-by-day itinerary.
    """
    results = []
    start_time = time.strftime("%X")
    print(f"Starting processing at {start_time}\n")

    # process new itineraries
    if data_list:
        print("--- Processing new itineraries ---")
        results.extend(
            await process_batches(data_list, generate_single_city_itinerary_via_llm, "New", RPM)
        )

    # process updates
    if update_data_list:
        print("--- Processing itinerary updates ---")
        results.extend(
            await process_batches(update_data_list, update_single_city_itinerary_via_llm, "Update", RPM)
        )

    end_time = time.strftime("%X")
    print(f"✅ All done! Started at {start_time}, ended at {end_time}")
    print(f"Total results: {len(results)}")

    # consolidate results
    cities_dict = {}
    for city_item in results:
        if city_item:
            city_id = city_item["city_id"]
            country_id, region_id = find_location_by_city_id(location_hierarchy, city_id)

            itinerary = city_item["result"]
            itinerary = add_location_ids_to_blocks(itinerary, country_id, region_id, city_id)

            cities_dict[city_id] = itinerary

    return cities_dict


def add_location_ids_to_blocks(itinerary_dict, country_id, region_id, city_id):
    """
    Adds country, region, and city IDs to each block in an itinerary dictionary.

    Args:
        itinerary_dict (dict): The itinerary dictionary containing days and blocks.
        country_id (str): The country ID to add.
        region_id (str): The region ID to add.
        city_id (str): The city ID to add.

    Returns:
        dict: The modified itinerary dictionary.
    """
    # Create a dictionary with the new IDs to add to each block
    ids_to_add = {
        "country_id": country_id,
        "region_id": region_id,
        "city_id": city_id
    }

    # Iterate through the data for each day in the itinerary
    for day_data in itinerary_dict.values():
        # Safely get the list of blocks, or an empty list if 'blocks' key doesn't exist
        blocks_list = day_data.get("blocks", [])
        
        # Iterate through each block in the list
        for block in blocks_list:
            # The update() method adds key-value pairs from one dictionary to another.
            # This is a clean way to add all three IDs at once.
            block.update(ids_to_add)
            
    return itinerary_dict


def find_location_by_city_id(data, target_city_id):
    """
    Finds the country ID and region ID for a given city ID in a nested dictionary.

    Args:
        data (dict): The dictionary containing countries, regions, and cities.
        target_city_id (str): The ID of the city to find.

    Returns:
        tuple: A tuple containing the (country_id, region_id) if found.
               Returns (None, None) if the city ID is not found.
    """
    # Iterate over each country_id and its corresponding data (country_info)
    for country_id, country_info in data.items():
        # Iterate over each region in the country's 'regions' list
        for region in country_info.get("regions", []):
            # Iterate over each city in the region's 'cities' list
            for city in region.get("cities", []):
                # Check if the current city's ID matches the target
                if city.get("id") == target_city_id:
                    # If found, return the parent country_id and region_id
                    return (country_id, region.get("id"))
    
    # If the loops complete without finding the city, return (None, None)
    return (None, None)

def restructure_itinerary_by_day(itinerary_by_city: dict) -> dict:
    """Restructures, sorts, and standardizes a city-based itinerary.

    This function takes a dictionary structured by city and reorganizes it by day.
    It merges activities for days split across cities, then performs several
    post-processing steps:
    1.  Sorts all days chronologically.
    2.  Standardizes the 'day_id' for each day (e.g., "day_30").
    3.  Sorts the activity 'blocks' within each day into a logical order:
        morning, afternoon, evening, night.
    4.  Re-indexes the 'block_id' for each block to be unique and sequential
        within its day (e.g., "day_30_block_1").

    Args:
        itinerary_by_city: A dictionary representing the itinerary, structured
                           by city, then by day.

    Returns:
        A new, ordered dictionary with the itinerary structured and sorted by day.
    """
    # --- STAGE 1: MERGE ITINERARY BY DAY ---
    day_wise_itinerary = {}
    for city_key, city_data in itinerary_by_city.items():
        if city_data:
            for day_key, day_details in city_data.items():
                if day_key in day_wise_itinerary:
                    # Merge logic for existing days (travel days)
                    existing_title = day_wise_itinerary[day_key]['title']
                    new_title = day_details['title']

                    existing_desc = day_wise_itinerary[day_key]['description']
                    new_desc = day_details['description']

                    day_wise_itinerary[day_key]['title'] = f"{existing_title} & {new_title}"
                    day_wise_itinerary[day_key]['description'] = f"{existing_desc.strip()}{"\n\n"}{new_desc.strip()}"
                    day_wise_itinerary[day_key]['blocks'].extend(day_details['blocks'])
                else:
                    # Add a new day, creating copies to avoid modifying original data
                    day_wise_itinerary[day_key] = day_details.copy()
                    day_wise_itinerary[day_key]['blocks'] = day_details['blocks'][:]

    # --- STAGE 2: SORT AND PROCESS THE MERGED ITINERARY ---

    # Sort the day keys ("Day 30", "Day 31") chronologically by extracting the number.
    # The key for sorting is an integer parsed from the string.
    sorted_day_keys = sorted(day_wise_itinerary.keys(), key=lambda day_str: int(day_str.split(' ')[1]))

    # Use an OrderedDict to maintain the sorted order of days.
    processed_itinerary = OrderedDict()
    
    # Define the chronological order for blocks within a day.
    block_order_map = {"morning": 0, "afternoon": 1, "evening": 2, "night": 3}

    # Iterate through the now-sorted day keys to process each day.
    for day_key in sorted_day_keys:
        day_data = day_wise_itinerary[day_key]
        
        # Extract the day number (e.g., 30 from "Day 30").
        day_number = int(day_key.split(' ')[1])

        # 1. Standardize the 'day_id'.
        day_data['day_id'] = f"day_{day_number}"

        # 2. Sort the blocks based on the predefined chronological order.
        #    We use .get(key, 99) to handle any unexpected block names gracefully,
        #    placing them at the end.
        day_data['blocks'].sort(key=lambda block: block_order_map.get(block.get('block_name'), 99))

        # 3. Re-index the 'block_id' for each block to ensure it's sequential and unique.
        for i, block in enumerate(day_data['blocks']):
            # The index 'i' is 0-based, so we add 1 for the block number.
            block['block_id'] = f"day_{day_number}_block_{i + 1}"

        # Add the fully processed day data to our ordered dictionary.
        processed_itinerary[day_key] = day_data

    return processed_itinerary


async def generate_itinerary_days(
    travellers_locations: dict,
    city_experiences: dict,
    itinerary_summary: str,
    transport_data: list,
    time_allocations: list | None = None,
    special_considerations: list | None = None,
):
    """
    Calls the LLM to generate day allocations (arrival, days_to_spend, departure) 
    for each city in the itinerary.

    Args:
        travellers_locations (dict): 
            A hierarchical dictionary of countries, regions, and cities the traveler 
            plans to visit. Acts as an ID-to-name mapping and ensures structured context.
        
        city_experiences (dict): 
            A dictionary keyed by city IDs. Each city contains metadata including:
            - travel_duration (str): Estimated intra-city travel time between fixed-location attractions.
            - experiences (list[dict]): List of experiences with attributes such as:
              - name (str)
              - operation_hours (str)
              - time_bound (bool)
              - fixed_location (bool)
        
        itinerary_summary (str): 
            Natural language description of the itinerary order. Used to determine 
            the sequence in which cities are visited.
        
        transport_data (list): 
            List of transport options and approximate travel times between cities. 
            Used to estimate realistic arrival and departure blocks.
        
        time_allocations (list | None, optional): 
            Traveler-provided day/time allocations for specific cities, regions, 
            or the entire itinerary. If provided, these must be respected.
        
        special_considerations (list | None, optional): 
            A list of mandatory traveler-specific preferences or constraints 
            (e.g., minimum nights in a city, must-see events). 
            These override other factors in case of conflicts.


    Returns:
        dict: 
            A dictionary keyed by city IDs, where each value is a dictionary with:
            - arrival (str): Arrival date/time block ("YYYY-MM-DD afternoon" or "Day 1 morning").
            - days_to_spend (int): Number of nights spent in the city.
            - departure (str): Departure date/time block, continuing from arrival.
    """
    
    # Prepare structured input to the Gemini model
    inputs = {
        'role': 'user',
        'parts': [{
            'text': (
                f"travellers_locations: {travellers_locations}\n"
                f"city_experiences: {city_experiences}\n"
                f"itinerary_summary: {itinerary_summary}\n"
                f"transport_data: {transport_data}\n"
                f"time_allocations: {time_allocations}\n"
                f"special_considerations: {special_considerations}"
            )
        }]
    }

    try:
        response = await gemini_client_day_allocator.aio.models.generate_content(
            model="gemini-2.5-flash", #
            contents=inputs,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=TIME_ALLOCATION_SYSTEM_INSTRUCTIONS,
            )
        )

        if response.candidates:
            generated_days = response.candidates[0].content.parts[0].text
            generated_days = json.loads(generated_days)
            return generated_days
        else:
            return None

    except Exception as e:
        print(f"Error during Gemini API call for day allocation: {e}")
        return None



async def find_city_updates(id_map, itinerary_country_updates, itinerary_region_updates, itinerary_city_updates, itinerary_experience_updates, new_experiences_by_city, remove_experiences_by_city, general_considerations):
    """
    Process itinerary updates (country, region, city, experience, general considerations)
    and return a structured JSON grouped by city_id.

    Args:
        id_map (dict): 
            Hierarchical mapping of countries → regions → cities → experiences.
        itinerary_country_updates (list of str): 
            Natural language updates affecting countries.
        itinerary_region_updates (list of str): 
            Natural language updates affecting regions.
        itinerary_city_updates (list of str): 
            Natural language updates affecting cities.
        itinerary_experience_updates (list of str): 
            Natural language updates affecting experiences.
        general_considerations (list of str): 
            Broad natural language statements that may affect pacing, style, or experiences.
    """
   
    # Prepare structured input to the Gemini model
    inputs = {
        'role': 'user',
        'parts': [{
            'text': (
                f"id_map: {id_map}\n"
                f"itinerary_country_updates: {itinerary_country_updates}\n"
                f"itinerary_region_updates: {itinerary_region_updates}\n"
                f"itinerary_city_updates: {itinerary_city_updates}\n"
                f"itinerary_experience_updates: {itinerary_experience_updates}\n"
                f"general_considerations: {general_considerations}\n"
            )
        }]
    }


    try:
        response = await gemini_client_city_update_group.aio.models.generate_content(
            model="gemini-2.5-flash", #
            contents=inputs,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=UPDATES_GROUPING_SYSTEM_INSTRUCTIONS,
            )
        )

        if response.candidates:
            city_updates = response.candidates[0].content.parts[0].text
            city_updates = json.loads(city_updates)

            # Post-processing into two separate dicts
            city_days_affecting_updates = {}
            city_experience_updates = {}

            for city_id, updates in city_updates.items():
                # Extract day-related updates
                city_days_affecting_updates[city_id] = updates.get("city_days_affecting_updates", [])
                
                # Extract experience-related updates
                city_experience_updates[city_id] = updates.get("city_experience_updates", [])
                


            # Add new and removal experience updates (human-readable)
            prettified_updates_new = prettify_experience_updates_nested(new_experiences_by_city, action="added")
            prettified_updates_remv = prettify_experience_updates_nested(remove_experiences_by_city, action="removed")

            city_experience_updates = merge_dicts_of_lists(city_experience_updates, prettified_updates_new)
            city_experience_updates = merge_dicts_of_lists(city_experience_updates, prettified_updates_remv)
            print(" finish find city updates")
            return city_days_affecting_updates, city_experience_updates
        else:
            return None, None

    except Exception as e:
        print(f"Error during Gemini API call for update grouing: {e}")
        return None, None



def initialize_user_state():
    return {
        "high_level_itinerary" : None,
        "city_order": None,
        "route_optz": None,
        "city_level_itinerary": None,
        "city_days": None,
        "exp_object": None,
        "firsttime": True
    }

async def handle_first_time_call(request, location_ids_hierarchy):

    """
    Creates a high-level travel itinerary from a list of user-visited locations.

    This function acts as a trip planning "sketch artist," taking a hierarchy of
    locations and their IDs to generate a structured, top-level overview of the
    user's adventure.

    Args:
        request : The incoming  request.
        location_ids_hierarchy (dict): A structured dictionary
            representing the locations visited, including their names and IDs.

    Returns:
        dict: A dictionary containing the high-level travel itinerary, structured
        for easy display and further processing.
    """

    #starting_location = {"Grand Island, Nebraska, USA": (40.9250, -98.3420)}
    starting_location = request.starting_location
    # User's starting location. Could gather by asking or infer by IP

    # Build main destinations from the raw experiences data
    raw_experiences_data = request.experiences
    main_destinations = build_main_destinations_from_raw_experiences_data(raw_experiences_data)

    general_considerations = request.considerations
    itinerary_country_updates = request.itinerary_country_updates
    itinerary_city_updates = request.itinerary_city_updates
    itinerary_region_updates = request.itinerary_region_updates




    # Get the initial travel plan from the LLM
    llm_response = await get_initial_plan(starting_location, main_destinations, general_considerations, itinerary_country_updates, itinerary_region_updates, itinerary_city_updates)

    # Since the raw LLM response cannot be used for downstream processing, it is parsed into a structured dictionary
    high_level_itinerary = await parse_initial_high_level_itinerary(starting_location, llm_response, location_ids_hierarchy)
    
    return high_level_itinerary



async def parse_initial_high_level_itinerary(user_origin, itinerary, id_dict):
    """
    Uses Gemini to convert a raw travel itinerary into structured JSON format.

    This function sends the user's origin, raw itinerary description, and a mapping of location IDs
    to Gemini, which returns a structured representation (in JSON) of the itinerary.

    Args:
        user_origin : The user's starting location (e.g., city or country).
        itinerary : A text-based itinerary or journey description across countries or continents.
        id_dict : A dictionary mapping location names to their corresponding internal IDs.

    Returns:
        dict or None: The structured itinerary as a dictionary, or None if the parsing fails.
    """

    inputs = {
        'role': 'user',
        'parts': [{
            'text': (
                f"user_origin: {user_origin}\n"
                f"raw_itinerary_details: {itinerary}\n"
                f"ids_map: {id_dict}"
            )
        }]
    }

    try:
        response = await gemini_client_initial_high_level_plan.aio.models.generate_content(
            model="gemini-2.5-pro",
            contents=inputs,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=PARSE_INITIAL_HIGH_LEVEL_ITINERARY_SYSTEM_INSTRUCTIONS,
            )
        )

        if response.candidates:
            text_response = response.candidates[0].content.parts[0].text
            return json.loads(text_response)
        else:
            return None

    except Exception as e:
        print(f"Error during Gemini API call for itinerary parsing: {e}")
        return None




def build_main_destinations_from_raw_experiences_data(data):
    """
    Builds a nested dictionary structure of main destinations from input travel data.


    This filtered and structured format is used to power destination previews and maps,
    without storing full experience details.

    Args:
        data (list[dict]): List of country data with nested regions, cities, and experiences.

    Returns:
        dict: A structured dictionary of destinations, organized by country, region, and city.
    """

    main_destinations = {}

    for country in data:
        country_name = country["name"]
        main_destinations[country_name] = {}


        for region in country.get("regions", []):
            region_name = region["name"]
            main_destinations[country_name][region_name] = {}


            for city in region.get("cities", []):
                city_name = city["name"]

                # Store only minimal data for cities (coordinates + experience count)
                main_destinations[country_name][region_name][city_name] = {
                    "coordinates": city.get("coordinates"),
                    "experiences": len(city.get("experiences", []))
                }

    return main_destinations




def build_location_ids_hierarchy(data):
    """
    Builds a simplified IDs hierarchical structure (Country → Region → City) from full travel data,
    including experiences.

    Args:
        data (list): The full structured travel data with nested countries, regions, cities, and experiences.

    Returns:
        dict: A cleaned hierarchy containing countries, their regions, cities, and selected experience data.
    """

    def map_experiences(experiences):
        """Returns a minimal representation of experiences with just ID and name."""
        return [{"id": exp["id"], "name": exp["name"]} for exp in experiences]

    hierarchy = {"countries": []}

    for country in data:
        country_entry = {
            "id": country["id"],
            "name": country["name"],
            "regions": [],
        }

        for region in country.get("regions", []):
            region_entry = {
                "id": region["id"],
                "name": region["name"],
                "cities": [],
            }

            for city in region.get("cities", []):
                city_entry = {
                    "id": city["id"],
                    "name": city["name"],
                    "experiences": map_experiences(city.get("experiences", []))
                }
                region_entry["cities"].append(city_entry)

            country_entry["regions"].append(region_entry)

        hierarchy["countries"].append(country_entry)

    return hierarchy


async def get_initial_plan(
    starting_location,
    main_destinations,
    general_considerations,
    itinerary_country_updates,
    itinerary_region_updates,
    itinerary_city_updates,
):
    """
    Generates an initial optimized travel plan using a language model (Gemini).

    This function sends the user's starting location, personal preferences, specific
    itinerary update requests, and a nested destination hierarchy to Gemini to generate
    an optimized travel sequence that minimizes long-haul flights and backtracking.

    Args:
        starting_location : The user's starting point (e.g., city or airport).
        main_destinations : Summarized nested dict of country, region, city and experiences.
        general_considerations : General travel preferences or constraints (e.g., "avoid cold places").
        itinerary_country_updates : User's country-level changes (e.g., "skip Italy").
        itinerary_region_updates : User's region-level updates (e.g., "add Provence in France").
        itinerary_city_updates : User's city-level requests (e.g., "remove Berlin").
        client : Authenticated Gemini client instance used to generate the itinerary.

    Returns:
        str or None: The generated travel plan (text), or None if the API call fails.
    """



    # Prepare structured input to the Gemini model
    inputs = {
        'role': 'user',
        'parts': [{
            'text': (
                f"starting_location: {starting_location}\n"
                f"general_considerations: {general_considerations}\n"
                f"main_destinations: {main_destinations}\n"
                f"itinerary_country_requests: {itinerary_country_updates}\n"
                f"itinerary_region_requests: {itinerary_region_updates}\n"
                f"itinerary_city_requests: {itinerary_city_updates}"
            )
        }]
    }

    try:
        response = await gemini_client_initial_plan.aio.models.generate_content(
            model="gemini-2.5-pro", #
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=INITIAL_PLAN_SYSTEM_INSTRUCTIONS,
                tools=[grounding_tool] # Grounding tool for accessing Google Search for additional context
            )
        )
        # Extract and return the generated itinerary text
        if response.candidates:
            generated_plan = response.candidates[0].content.parts[0].text

            return generated_plan
        else:
            return None

    except Exception as e:
        print(f"Error during Gemini API call for itinerary generation: {e}")
        return None




def has_city_list_changed(old_cities, new_cities):
  """
  Checks if the new list of cities is different from the old list.
  A change is defined as:
  - New city IDs added.
  - City IDs removed.
  - The order of city IDs is different.

  Args:
    old_cities: A list of old city IDs.
    new_cities: A list of new city IDs.

  Returns:
    True if there has been any change, False otherwise.
  """
  # This direct comparison is the most efficient way to check for
  # differences in both content and order.
  return old_cities != new_cities


def find_new_cities(old_list, new_list):
  """
  Finds cities in new_list that are not present in old_list.

  Args:
    old_list: A list of city IDs.
    new_list: A list of city IDs.

  Returns:
    A new list containing the city IDs that are in new_list but not in old_list.
  """
  old_cities = set(old_list)
  new_cities = set(new_list)
  
  # The difference() method returns a set with the items that are in this set, 
  # but not in one or more other sets.
  new_cities_only = new_cities.difference(old_cities)
  
  return list(new_cities_only)


def merge_city_ids(segments):
    """
    This function extracts and merges valid 'city_order_ids' from a list of segments.
    A valid ID must be a string that matches the pattern "city_ followed by one or more digits".
    
    Args:
        segments (list): A list of dictionaries, where each dictionary may contain
                         a 'city_order_ids' key with a list of IDs.
    
    Returns:
        list: A new list containing only the valid city IDs, in the order they were found.
    """
    
    # Compile a regular expression pattern to match IDs like "city_123"
    pattern = re.compile(r"^city_\d+$")
    
    merged = []
    
    # Iterate through each segment in the list
    for seg in segments:
        # Get the list of IDs from the current segment, defaulting to an empty list
        # if the key doesn't exist to prevent errors.
        for cid in seg.get("city_order_ids", []):
            # Check if the ID is a string and if it matches the compiled pattern
            if isinstance(cid, str) and pattern.match(cid):
                # If both conditions are true, add the ID to our merged list
                merged.append(cid)
    
    return merged




def extract_hierarchy(data):
    """
    Extracts only country, region, and city IDs + names 
    from the nested experiences structure.
    - Countries remain top-level keys
    - Regions are stored as a list of dicts
    - Cities are stored as a list of dicts
    """
    result = {}
    for country in data:
        country_id = country["id"]
        result[country_id] = {
            "name": country["name"],
            "regions": []
        }
        for region in country.get("regions", []):
            region_entry = {
                "id": region["id"],
                "name": region["name"],
                "cities": []
            }
            for city in region.get("cities", []):
                region_entry["cities"].append({
                    "id": city["id"],
                    "name": city["name"]
                })
            result[country_id]["regions"].append(region_entry)
    return result





async def optimize_route(pickup_location, delivery_locations, labels):

    # 2. API endpoint
    url = f"https://routeoptimization.googleapis.com/v1/projects/{PROJECT_ID}:optimizeTours"

    # 3. Build shipments with custom labels
    shipments = []
    for delivery, label in zip(delivery_locations, labels):
        shipments.append({
            "pickups": [{"arrivalLocation": pickup_location}],
            "deliveries": [{"arrivalLocation": delivery}],
            "label": label
        })

    # 4. Build payload
    payload = {
        "model": {
            "shipments": shipments,
            "vehicles": [
                {
                    "startLocation": pickup_location,
                    "endLocation": pickup_location,
                    "costPerKilometer": 1.0
                }
            ],
        },
        "populatePolylines": True,
        "populateTransitionPolylines": True,
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ACCESS_TOKEN}"
    }

    # 5. Send async request
    async with aiohttp.ClientSession() as session:
        async with session.post(url, headers=headers, data=json.dumps(payload)) as response:
            if response.status == 200:
                optimization_result = await response.json()
                result = process_route_optimization_response(optimization_result)
                return result
            else:
                text = await response.text()
                raise Exception(f"Error {response.status}: {text}")


def calculate_total_travel_durations(route_data):
    """
    Calculate the total travel duration for each city in human-friendly units:
      - < 60s → seconds
      - 1m ≤ duration < 1h → minutes
      - ≥ 1h → hours

    Args:
        route_data (Dict[str, Any]): Dictionary structured as:
            {
                "city_id": [
                    {"travelDuration": "1050s", ...},
                    {"travelDuration": "119s", ...},
                    ...
                ],
                ...
            }

    Returns:
        Dict[str, str]: Dictionary with city IDs as keys and formatted durations as values.
    """
    def format_duration(seconds: int) -> str:
        if seconds < 60:
            return f"{seconds} seconds"
        elif seconds < 3600:
            minutes = seconds // 60
            return f"{minutes} minutes"
        else:
            hours = seconds // 3600
            return f"{hours} hours"

    total_durations = {}
    
    if route_data:
        for city_id, routes in route_data.items():
            total_seconds = 0
            for route in routes:
                duration_str = route.get("travelDuration")
                if duration_str:
                    try:
                        seconds = int(duration_str.rstrip("s"))
                        total_seconds += seconds
                    except ValueError:
                        continue
            total_durations[city_id] = format_duration(total_seconds)

    return total_durations


# to only include those with "fixed_location": True.
def build_route_optz_data(data):
    """
    Transform a nested list of countries → regions → cities → experiences
    into a flattened dictionary keyed by city ID.

    The output dictionary structure:
    {
        "city_id": {
            "pickup_location": {
                "latitude": float,
                "longitude": float
            },
            "delivery_locations": [
                {"latitude": float, "longitude": float},
                ...
            ],
            "labels": [
                "Experience Name 1",
                "Experience Name 2",
                ...
            ]
        },
        ...
    }

    Args:
        data (List[Dict[str, Any]]): Nested country/region/city/experience dataset.

    Returns:
        Dict[str, Dict[str, Any]]: Flattened city-based dictionary.
    """

    cities_data = {}

    # Iterate through the nested structure:
    # country → region → city → experiences
    for country in data:
        for region in country.get("regions", []):
            for city in region.get("cities", []):
                city_id = city["id"]

                # Filter experiences to only include those with 'fixed_location' == True
                fixed_experiences = [
                    exp for exp in city.get("experiences", []) if exp.get("fixed_location")
                ]

                # Extract city center coordinates
                city_center = {
                    "latitude": city["coordinates"][0],
                    "longitude": city["coordinates"][1],
                }

                # Collect coordinates from the filtered experiences
                experiences_coords = [
                    {
                        "latitude": exp["coordinates"][0],
                        "longitude": exp["coordinates"][1],
                    }
                    for exp in fixed_experiences
                ]

                # Collect names from the filtered experiences
                experiences_names = [
                    exp["name"] for exp in fixed_experiences
                ]

                # Populate the dictionary for the current city
                cities_data[city_id] = {
                    "pickup_location": city_center,
                    "delivery_locations": experiences_coords,
                    "labels": experiences_names,
                }
    return cities_data


def get_cities_data_for_updates(current_itinerary, update_needs_cities, route_optz_reslt, new_experiences_data, experience_updates, new_city_days):

    hypothetical_ideal_routes = filter_route_data(route_optz_reslt)
    city_context = build_city_context(new_experiences_data, hypothetical_ideal_routes)

    # Find the city IDs that needs new itineraries or update the existing itineraries
    cities_needs_new = list(set(update_needs_cities) - set(list(current_itinerary.keys())))

    
    cities_needs_updates = list(set(update_needs_cities) - set(cities_needs_new))
    # for updates of exsisting cities
    print("Cities needs updates:", cities_needs_updates)
    current_itinerary = {k: v for k, v in current_itinerary.items() if k in update_needs_cities}
    update_cities_list = merge_dicts_by_city_id(current_itinerary=current_itinerary, city_context=city_context, city_days_context=new_city_days, special_considerations=experience_updates)

    # for new itineraries
    print("Cities needs new itineraries:", cities_needs_new)
    city_context = {key: city_context[key] for key in cities_needs_new}
    new_cities_list = merge_dicts_by_city_id(city_context=city_context, city_days_context=new_city_days, special_considerations=experience_updates)

    return update_cities_list, new_cities_list




def get_cities_data(route_optz_reslt, experiences, experience_updates, city_days):
    """
    Consolidates various city data sources into a single, cohesive structure for processing.

    This function acts as a data staging area, combining route optimization results,
    experiences, and any user updates to create a unified dataset tailored for
    subsequent city-by-city data manipulation.

    Args:
        route_optz_reslt (dict): The result from the route optimization process.
        experiences (dict): Users all locations.
        experience_updates (dict): Any updates or changes to the experiences.
        city_days (dict): A mapping of city IDs to the number of days spent there.

    Returns:
        dict: A prepared dictionary of city data ready for downstream processing.
    """

    hypothetical_ideal_routes = filter_route_data(route_optz_reslt)
    city_context = build_city_context(experiences, hypothetical_ideal_routes)


    merged_data_list = merge_dicts_by_city_id(city_context=city_context, city_days_context=city_days, special_considerations=experience_updates)


    return merged_data_list



async def get_ideal_num_of_days(route_optz_reslt, experiences, high_level_itinerary, city_updates, location_hierarchy):


    # build the necessary city data for deciding ideal num of days
    city_travel_durations = calculate_total_travel_durations(route_optz_reslt)

    city_metadata = build_city_metadata(experiences, city_travel_durations)
    itinerary_summary = high_level_itinerary.get("itinerary_summary", "Not Provided")
    transport_data, time_allocations = extract_itinerary_details(high_level_itinerary)

    
    # now call the LLM and decide ideal number of days for each city
    city_days = await generate_itinerary_days(location_hierarchy, city_metadata, itinerary_summary, transport_data, time_allocations, city_updates)

    return city_days



async def update_ideal_num_of_days(last_city_days, route_optz_reslt, new_experiences_data, new_high_level_itinerary, city_updates, new_location_hierarchy):


    # build the necessary city data for deciding ideal num of days
    city_travel_durations = calculate_total_travel_durations(route_optz_reslt)


    city_metadata = build_city_metadata(new_experiences_data, city_travel_durations)
    itinerary_summary = new_high_level_itinerary.get("itinerary_summary", "Not Provided")
    transport_data, time_allocations = extract_itinerary_details(new_high_level_itinerary)


    new_city_days = await get_updated_itinerary_days(new_location_hierarchy, last_city_days, city_metadata, itinerary_summary, transport_data, time_allocations, city_updates)


    # now find out which cities itineraries needs updates and sync the old city days data
    new_city_days, update_needs_cities = sync_city_data(last_city_days.copy(), new_city_days)

    return new_city_days, update_needs_cities


async def get_updated_itinerary_days(
    travellers_locations: dict,
    current_city_day_allocation: dict,
    city_experiences: dict,
    itinerary_summary: str,
    transport_data: list,
    time_allocations: list | None = None,
    special_considerations: list | None = None,
):
    """
    Calls the LLM to update an existing city-day allocation plan 
    (arrival, days_to_spend, departure) for each city in the itinerary.

    Args:
        travellers_locations (dict): 
            A hierarchical dictionary of countries, regions, and cities the traveler 
            plans to visit. Acts as an ID-to-name mapping and ensures structured context.
        
        current_city_day_allocation (dict): 
            The existing allocation dictionary keyed by city IDs. Each city entry contains:
            - arrival (str): Current arrival time block.
            - days_to_spend (int): Current number of nights.
            - departure (str): Current departure time block.
            This serves as the baseline to update only where changes are required.
        
        city_experiences (dict): 
            A dictionary keyed by city IDs. Each city contains metadata including:
            - travel_duration (str): Estimated intra-city travel time between fixed-location attractions.
            - experiences (list[dict]): List of experiences with attributes such as:
              - name (str)
              - operation_hours (str)
              - time_bound (bool)
              - fixed_location (bool)
        
        itinerary_summary (str): 
            Natural language description of the itinerary order. Used to determine 
            the sequence in which cities are visited.
        
        transport_data (list): 
            List of transport options and approximate travel times between cities. 
            Used to adjust arrival and departure blocks when necessary.
        
        time_allocations (list | None, optional): 
            Traveler-provided day/time allocations for specific cities, regions, 
            or the entire itinerary. If provided, these override current allocations.
        
        special_considerations (list | None, optional): 
            A list of mandatory traveler-specific preferences or constraints 
            (e.g., minimum nights in a city, must-see events). 
            These take precedence over existing allocations in case of conflicts.

    Returns:
        dict: 
            An updated dictionary keyed by city IDs, where each value is a dictionary with:
            - arrival (str): Updated arrival date/time block 
              ("YYYY-MM-DD afternoon" or "Day 1 morning").
            - days_to_spend (int): Updated number of nights spent in the city.
            - departure (str): Updated departure date/time block, continuing consistently 
              from the previous city.
            Cities not affected by new inputs or overrides remain unchanged from 
            `current_city_day_allocation`.
    """

    
    # Prepare structured input to the Gemini model
    inputs = {
        'role': 'user',
        'parts': [{
            'text': (
                f"travellers_locations: {travellers_locations}\n"
                f"city_experiences: {city_experiences}\n"
                f"itinerary_summary: {itinerary_summary}\n"
                f"transport_data: {transport_data}\n"
                f"time_allocations: {time_allocations}\n"
                f"special_considerations: {special_considerations}"
                f"current_city_day_allocation: {current_city_day_allocation}"
            )
        }]
    }

    try:
        response = await gemini_client_day_allocator_update.aio.models.generate_content(
            model="gemini-2.5-flash", #
            contents=inputs,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=TIME_ALLOCATION_UPDATE_SYSTEM_INSTRUCTIONS,
            )
        )
        print(" finished days allocation")
        if response.candidates:
            generated_days = response.candidates[0].content.parts[0].text
            generated_days = json.loads(generated_days)
            return generated_days
        else:
            return None

    except Exception as e:
        print(f"Error during Gemini API call for update day allocation: {e}")
        return None









async def process_route_optz(cities_data):
    '''
    results_dict = {
  "city_01": [
    {
      "start_location": "Los Angeles Center",
      "end_location": "Griffith Observatory",
      "travelDuration": "1250s",
      "travelDistanceMeters": 8500
    },
    {
      "start_location": "Griffith Observatory",
      "end_location": "Hollywood Walk of Fame",
      "travelDuration": "920s",
      "travelDistanceMeters": 6000
    },
    {
      "start_location": "Hollywood Walk of Fame",
      "end_location": "The Getty Center",
      "travelDuration": "2200s",
      "travelDistanceMeters": 18000
    }
  ],
  "city_24": [
    {
      "start_location": "Las Vegas Center",
      "end_location": "The Strip",
      "travelDuration": "850s",
      "travelDistanceMeters": 5500
    },
    {
      "start_location": "The Strip",
      "end_location": "Fremont Street Experience",
      "travelDuration": "1150s",
      "travelDistanceMeters": 8500
    }
  ],
  "city_25": [
    {
      "start_location": "Boston Center",
      "end_location": "Freedom Trail",
      "travelDuration": "250s",
      "travelDistanceMeters": 1200
    },
    {
      "start_location": "Freedom Trail",
      "end_location": "Fenway Park",
      "travelDuration": "1200s",
      "travelDistanceMeters": 7500
    }
  ],
  "city_26": [
    {
      "start_location": "Miami Center",
      "end_location": "South Beach",
      "travelDuration": "1300s",
      "travelDistanceMeters": 9000
    },
    {
      "start_location": "South Beach",
      "end_location": "Wynwood Walls",
      "travelDuration": "1450s",
      "travelDistanceMeters": 11000
    }
  ],
  "city_27": [
    {
      "start_location": "Orlando Center",
      "end_location": "Walt Disney World",
      "travelDuration": "2200s",
      "travelDistanceMeters": 20000
    },
    {
      "start_location": "Walt Disney World",
      "end_location": "Universal Studios Florida",
      "travelDuration": "1800s",
      "travelDistanceMeters": 15000
    }
  ],
  "city_22": [
    {
      "start_location": "Jaffna Center",
      "end_location": "Jaffna Fort",
      "travelDuration": "450s",
      "travelDistanceMeters": 2500
    }
  ],
  "city_23": [
    {
      "start_location": "Anuradhapura Center",
      "end_location": "Sri Maha Bodhi",
      "travelDuration": "650s",
      "travelDistanceMeters": 3500
    }
  ],
  "city_16": [
    {
      "start_location": "Tokyo Center",
      "end_location": "Tokyo Tower",
      "travelDuration": "1100s",
      "travelDistanceMeters": 7500
    },
    {
      "start_location": "Tokyo Tower",
      "end_location": "Shibuya Crossing",
      "travelDuration": "950s",
      "travelDistanceMeters": 6000
    },
    {
      "start_location": "Shibuya Crossing",
      "end_location": "Senso-ji Temple",
      "travelDuration": "1650s",
      "travelDistanceMeters": 12500
    },
    {
      "start_location": "Senso-ji Temple",
      "end_location": "Meiji Jingu Shrine",
      "travelDuration": "1900s",
      "travelDistanceMeters": 16000
    },
    {
      "start_location": "Meiji Jingu Shrine",
      "end_location": "Ueno Park",
      "travelDuration": "1500s",
      "travelDistanceMeters": 11000
    },
    {
      "start_location": "Ueno Park",
      "end_location": "TeamLab Planets",
      "travelDuration": "1150s",
      "travelDistanceMeters": 8000
    },
    {
      "start_location": "TeamLab Planets",
      "end_location": "Tokyo Skytree",
      "travelDuration": "1350s",
      "travelDistanceMeters": 9000
    }
  ],
  "city_18": [
    {
      "start_location": "Osaka Center",
      "end_location": "Osaka Castle",
      "travelDuration": "900s",
      "travelDistanceMeters": 5800
    },
    {
      "start_location": "Osaka Castle",
      "end_location": "Shitennoji Temple",
      "travelDuration": "1100s",
      "travelDistanceMeters": 7500
    },
    {
      "start_location": "Shitennoji Temple",
      "end_location": "Shinsekai",
      "travelDuration": "450s",
      "travelDistanceMeters": 2200
    },
    {
      "start_location": "Shinsekai",
      "end_location": "Umeda Sky Building",
      "travelDuration": "1200s",
      "travelDistanceMeters": 8000
    }
  ],
  "city_19": [
    {
      "start_location": "Paris Center",
      "end_location": "Eiffel Tower visit",
      "travelDuration": "700s",
      "travelDistanceMeters": 4500
    },
    {
      "start_location": "Eiffel Tower visit",
      "end_location": "Louvre Museum tour",
      "travelDuration": "950s",
      "travelDistanceMeters": 6000
    },
    {
      "start_location": "Louvre Museum tour",
      "end_location": "Seine River cruise",
      "travelDuration": "500s",
      "travelDistanceMeters": 2500
    }
  ],
  "city_20": [
    {
      "start_location": "Nice Center",
      "end_location": "Promenade des Anglais walk",
      "travelDuration": "300s",
      "travelDistanceMeters": 1500
    },
    {
      "start_location": "Promenade des Anglais walk",
      "end_location": "Day trip to Èze village",
      "travelDuration": "1500s",
      "travelDistanceMeters": 12000
    }
  ],
  "city_21": [
    {
      "start_location": "Marseille Center",
      "end_location": "Visit to the Old Port",
      "travelDuration": "250s",
      "travelDistanceMeters": 1000
    },
    {
      "start_location": "Visit to the Old Port",
      "end_location": "Boat tour to Calanques National Park",
      "travelDuration": "1200s",
      "travelDistanceMeters": 9000
    }
  ]
}
    '''

    tasks = []
    city_ids = list(cities_data.keys())  # Keep track of city order
    results_dict = {}
    for city, data in cities_data.items():
        task = optimize_route(
            data["pickup_location"],
            data["delivery_locations"],
            data["labels"]
        )
        tasks.append(task)

    # Run all city route optimizations concurrently
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Store each result in the dict
    for city, result in zip(city_ids, results):
        results_dict[city] = result  # Could be JSON or Exception

    return results_dict



def build_city_metadata(experiences_data, travel_durations):
    """
    Build a city-centric dictionary with city name, travel duration,
    and experiences metadata.

    Args:
        experiences_data (List[Dict[str, Any]]): Hierarchical dataset of countries → regions → cities → experiences.
        travel_durations (Dict[str, str]): Precomputed total travel durations from `calculate_total_travel_durations()`.

    Returns:
        Dict[str, Any]: Dictionary keyed by city_id, where each value contains:
            {
              "name": <city_name>,
              "travel_duration": <formatted duration>,
              "experiences": [
                  {
                      "name": <experience_name>,
                      "operation_hours": <hours or "N/A">,
                      "time_bound": <bool>,
                      "fixed_location": <bool>
                  },
                  ...
              ]
            }
    """
    result = {}

    for country in experiences_data:
        for region in country.get("regions", []):
            for city in region.get("cities", []):
                city_id = city["id"]
                city_name = city["name"]

                # Lookup travel duration (default to "N/A" if not found)
                travel_duration = travel_durations.get(city_id, "N/A")

                # Collect experiences metadata
                city_experiences = []
                for exp in city.get("experiences", []):
                    city_experiences.append({
                        "name": exp.get("name", "N/A"),
                        "operation_hours": exp.get("operation_hours", "N/A"),     # default placeholder
                        "time_bound": exp.get("time_bound", False),       # default assumption
                        "fixed_location": exp.get("fixed_location", True)     # coordinates suggest fixed location 
                    })

                # Build final entry
                result[city_id] = {
                    "name": city_name,
                    "travel_duration": travel_duration,
                    "experiences": city_experiences
                }

    return result


def extract_itinerary_details(itinerary: dict):
    """
    Extracts travel descriptions and time allocation metadata from an itinerary dictionary.

    Args:
        itinerary (dict): The full itinerary containing segments, flights, and metadata.

    Returns:
        dict: {
            "travel_descriptions": [list of strings about transport],
            "time_allocations": [list of strings about days/dates per itinerary/segment/region/location]
        }
    """
    travel_descriptions = []
    time_allocations = []

    # --- Handle itinerary_date_metadata ---
    itinerary_meta = itinerary.get("itinerary_date_metadata", {})
    if any(itinerary_meta.values()):
        total_days = itinerary_meta.get("total_days")
        start_date = itinerary_meta.get("start_date")
        end_date = itinerary_meta.get("end_date")

        parts = []
        if total_days:
            parts.append(f"{total_days} days in total")
        if start_date and end_date:
            parts.append(f"from {start_date} to {end_date}")
        elif start_date:
            parts.append(f"starting on {start_date}")
        elif end_date:
            parts.append(f"ending on {end_date}")

        if parts:
            time_allocations.append("Overall itinerary: " + ", ".join(parts))

    # --- Handle segments ---
    for segment in itinerary.get("segments", []):
        seg_meta = segment.get("segment_date_metadata", {})
        country = segment.get("country", "Unknown country")

        if any(seg_meta.values()):
            parts = []
            if seg_meta.get("total_days"):
                parts.append(f"{seg_meta['total_days']} days")
            if seg_meta.get("start_date") and seg_meta.get("end_date"):
                parts.append(f"from {seg_meta['start_date']} to {seg_meta['end_date']}")
            elif seg_meta.get("start_date"):
                parts.append(f"starting on {seg_meta['start_date']}")
            elif seg_meta.get("end_date"):
                parts.append(f"ending on {seg_meta['end_date']}")

            if parts:
                time_allocations.append(f"In {country}: " + ", ".join(parts))

        # --- Regions ---
        for region_id, region_meta in seg_meta.get("regions", {}).items():
            if any(region_meta.values()):
                parts = []
                if region_meta.get("total_days"):
                    parts.append(f"{region_meta['total_days']} days")
                if region_meta.get("start_date") and region_meta.get("end_date"):
                    parts.append(f"from {region_meta['start_date']} to {region_meta['end_date']}")
                elif region_meta.get("start_date"):
                    parts.append(f"starting on {region_meta['start_date']}")
                elif region_meta.get("end_date"):
                    parts.append(f"ending on {region_meta['end_date']}")

                if parts:
                    time_allocations.append(f"In region {region_id}: " + ", ".join(parts))

        # --- Cities ---
        for loc_id, loc_meta in seg_meta.get("cities", {}).items():
            if any(loc_meta.values()):
                parts = []
                if loc_meta.get("total_days"):
                    parts.append(f"{loc_meta['total_days']} days")
                if loc_meta.get("start_date") and loc_meta.get("end_date"):
                    parts.append(f"from {loc_meta['start_date']} to {loc_meta['end_date']}")
                elif loc_meta.get("start_date"):
                    parts.append(f"starting on {loc_meta['start_date']}")
                elif loc_meta.get("end_date"):
                    parts.append(f"ending on {loc_meta['end_date']}")

                if parts:
                    time_allocations.append(f"In city {loc_id}: " + ", ".join(parts))

        # --- Steps (travel descriptions) ---
        for step in segment.get("steps", []):
            
            from_id = step.get("from_city_id", "")
            to_id = step.get("to_city_id", "")
            mode = step.get("mode_of_transport", "Transport")
            duration = step.get("duration", "")

            if from_id and to_id:
                sentence = f"The {mode} from {from_id} to {to_id} takes {duration}"
            elif from_id and not to_id:
                sentence = f"The {mode} from {from_id} takes {duration}"
            elif not from_id and to_id:
                sentence = f"The {mode} to {to_id} takes {duration}"
            else:
                sentence = f"The {mode} takes {duration}"

            travel_descriptions.append(sentence)


    # --- Handle inter_country_transport ---
    for travel in itinerary.get("inter_country_transport", []):
        from_id = travel.get("from_city_id", "")
        to_id = travel.get("to_city_id", "")
        mode = travel.get("mode_of_transport", "Transport")
        duration = travel.get("duration", "")

        if from_id and to_id:
            sentence = f"The {mode} from {from_id} to {to_id} takes {duration}"
        elif from_id and not to_id:
            sentence = f"The {mode} from {from_id} takes {duration}"
        elif not from_id and to_id:
            sentence = f"The {mode} to {to_id} takes {duration}"
        else:
            sentence = f"The {mode} takes {duration}"

        travel_descriptions.append(sentence)


    return travel_descriptions, time_allocations



def find_city_changes(old_data, new_data):
    added_or_modified = []
    removed = []

    old_keys = set(old_data.keys())
    new_keys = set(new_data.keys())

    # removed cities
    for city in old_keys - new_keys:
        removed.append(city)

    # added or modified cities
    for city in new_keys:
        if city not in old_data:  # new city
            added_or_modified.append(city)
        elif old_data[city] != new_data[city]:  # modified city
            added_or_modified.append(city)

    return added_or_modified, removed


def sync_city_data(old_data, new_data):
    added_or_modified, removed = find_city_changes(old_data, new_data)

    ordered_keys = list(new_data.keys())


    # remove cities
    for city in removed:
        old_data.pop(city, None)

    # add or update cities
    for city in added_or_modified:
        old_data[city] = new_data[city]
        
    return old_data, added_or_modified


def filter_route_data(input_dict):
    """
    Filters a dictionary of travel data to only keep start_location,
    end_location, and travelDistanceMeters for each city's routes.

    Args:
        input_dict (dict): A dictionary where keys are city IDs and
                          values are lists of route dictionaries.

    Returns:
        dict: A new dictionary with the same structure, but with each
              route dictionary filtered to the specified keys.
    """
    filtered_dict = {}
    for city_id, routes_list in input_dict.items():
        #print(len(routes_list))
        filtered_routes = []
        for route in routes_list:
            #print(route)
            if route.get("start_location"):
                # Create a new dictionary with only the desired keys
                filtered_routes.append({
                    "start_location": route["start_location"],
                    "end_location": route["end_location"],
                    "travelDistanceMeters": route["travelDistanceMeters"]
                })
        filtered_dict[city_id] = filtered_routes
    return filtered_dict



def build_city_context(experiences_data, hypothetical_ideal_routes):
    """
    Build a city-centric dictionary with city name, coordinates, experiences metadata,
    and hypothetical route information.

    Args:
        experiences_data (List[Dict[str, Any]]): Hierarchical dataset of
                                                  countries → regions → cities → experiences.
        hypothetical_ideal_routes (Dict[str, List[Dict[str, Any]]]): Precomputed route
                                                                      information.

    Returns:
        Dict[str, Any]: Dictionary keyed by city_id, where each value contains:
            {
              "name": <city_name>,
              "city_center_coordinates": [<lat>, <lon>],
              "experiences": [
                  {
                      "id": <experience_id>,
                      "name": <experience_name>,
                      "operation_hours": <hours or "N/A">,
                      "description": "a short discription about this experience",
                      "time_bound": <bool>,
                      "fixed_location": <bool>,
                      "coordinates": [<lat>, <lon>]
                  },
                  ...
              ],
              "hypothetical_ideal_route": [
                  {
                      "start_location": <start_id>,
                      "end_location": <end_id>,
                      "travelDistanceMeters": <meters>
                  },
                  ...
              ]
            }
    """
    result = {}

    for country in experiences_data:
        for region in country.get("regions", []):
            for city in region.get("cities", []):
                city_id = city["id"]
                city_name = city["name"]
                city_coordinates = city["coordinates"]

                # Collect experiences metadata
                city_experiences = []
                for exp in city.get("experiences", []):
                    city_experiences.append({
                        "id": exp.get("id", "N/A"),
                        "name": exp.get("name", "N/A"),
                        "operation_hours": exp.get("operation_hours", "N/A"),
                        "description": exp.get("description", "N/A"),
                        "time_bound": exp.get("time_bound", False),
                        "fixed_location": exp.get("fixed_location", True),
                        "coordinates": exp.get("coordinates", [])
                    })

                # Lookup hypothetical ideal routes (default to empty list if not found)
                ideal_route = hypothetical_ideal_routes.get(city_id, [])
                
                # Build final entry
                result[city_id] = {
                    "name": city_name,
                    "city_center_coordinates": city_coordinates,
                    "experiences": city_experiences,
                    "hypothetical_ideal_route": ideal_route
                }

    return result


def filter_dict(data, allowed_keys):
    return {k: v for k, v in data.items() if k in allowed_keys}



def merge_dicts_by_city_id(**dicts):
    """
    Merges multiple dictionaries into a single list of dictionaries.

    This function takes any number of dictionaries as keyword arguments,
    assuming each dictionary uses the same unique IDs (e.g., city IDs) as keys.
    It combines the corresponding values from each input dictionary into a single
    dictionary for each unique ID.

    Behavior with Mismatched Keys:
    - The function determines the set of IDs to process exclusively from the
      keys of the **first** dictionary provided.
    - Any keys present in subsequent dictionaries but not in the first will be ignored.
    - If a key from the first dictionary is missing in any of the other
      dictionaries, its value in the merged result will be set to `None`.

    Args:
        **dicts: A variable number of keyword arguments, where each keyword
                 argument is a dictionary (e.g., `coords=coords_dict`).

    Returns:
        A list of dictionaries. Each dictionary in the list will contain
        a 'city_id' key and keys for each of the input dictionaries, with
        their corresponding values.
    """
    merged_list = []

    # Take keys from the first input dict
    for city_id in next(iter(dicts.values())).keys():
        city_data = {"city_id": city_id}
        for name, d in dicts.items():
            city_data[name] = d.get(city_id)
        merged_list.append(city_data)
    return merged_list



def process_route_optimization_response(optimization_result):
    """
    Processes the raw JSON response from the Google Route Optimization API
    to provide a clean, structured list of route segments.

    Args:
        optimization_result (dict): The dictionary containing the API response.

    Returns:
        list: A list of dictionaries, where each dictionary represents a
              segment of the optimized route with start/end locations,
              travel metrics, and polyline information.
    """
    processed_route = []

    # Get the main route object. Assuming there is only one route in the response.
    routes = optimization_result.get("routes", [])
    if not routes:
        print("No routes found in the optimization result.")
        return processed_route

    main_route = routes[0]
    visits = main_route.get("visits", [])
    transitions = main_route.get("transitions", [])
    
    # The first few transitions have "0s" duration because they are
    # between the pickups at the same depot. We need to find the first
    # transition that represents actual travel.
    start_transition_index = -1
    for i, transition in enumerate(transitions):
        if transition.get("travelDuration") != "0s":
            start_transition_index = i
            break
            
    if start_transition_index == -1:
        print("Could not find any transitions with actual travel duration.")
        return processed_route

    # --- 1. Process the travel segments ---
    # The first segment is from the "pickup" depot to the first delivery location.
    # The start location is "pickup", and the end location is the label of the
    # first visit that is NOT a pickup (which corresponds to the start_transition_index).
    first_delivery_visit = visits[start_transition_index]
    first_transition = transitions[start_transition_index]
    
    first_segment = {
        "start_location": "pickup",
        "end_location": first_delivery_visit.get("shipmentLabel"),
        "travelDuration": first_transition.get("travelDuration"),
        "travelDistanceMeters": first_transition.get("travelDistanceMeters"),
        "routePolyline": first_transition.get("routePolyline", {}).get("points", ""),
        "routeToken": first_transition.get("routeToken", "")
    }
    processed_route.append(first_segment)

    # Now, process all intermediate segments.
    # The i-th transition (after the initial pickups) is from the (i-1)th
    # delivery to the i-th delivery.
    for i in range(start_transition_index + 1, len(transitions) - 1):
        transition = transitions[i]
        start_visit = visits[i-1]
        end_visit = visits[i]

        segment = {
            "start_location": start_visit.get("shipmentLabel"),
            "end_location": end_visit.get("shipmentLabel"),
            "travelDuration": transition.get("travelDuration"),
            "travelDistanceMeters": transition.get("travelDistanceMeters"),
            "routePolyline": transition.get("routePolyline", {}).get("points", ""),
            "routeToken": transition.get("routeToken", "")
        }
        processed_route.append(segment)

    # The final segment is from the last delivery location back to the "pickup" depot.
    last_visit = visits[-1]
    last_transition = transitions[-1]
    
    last_segment = {
        "start_location": last_visit.get("shipmentLabel"),
        "end_location": "pickup",
        "travelDuration": last_transition.get("travelDuration"),
        "travelDistanceMeters": last_transition.get("travelDistanceMeters"),
        "routePolyline": last_transition.get("routePolyline", {}).get("points", ""),
        "routeToken": last_transition.get("routeToken", "")
    }
    processed_route.append(last_segment)
    
    # --- 2. Add the total route polyline ---
    total_polyline = main_route.get("routePolyline", {}).get("points", "")
    processed_route.append({"routePolyline": total_polyline})
    
    return processed_route




async def update_high_level_itinerary__via_LLM(
    current_itinerary,
    country_updates,
    must_present_countries,
    absent_countries,
    region_updates,
    must_present_regions,
    absent_regions,
    city_updates,
    must_present_cities,
    absent_cities,
    special_user_considerations,
):
    """
    Updates the high-level travel itinerary based on various instructions.

    Parameters:
        current_itinerary : The existing structured itinerary.
        country_updates : Instructions for modifying existing countries in the itinerary.
        must_present_countries : Countries to add to the itinerary.
        absent_countries : Countries to remove from the itinerary.
        region_updates : Instructions for modifying existing regions.
        must_present_regions : New regions to add, grouped by country.
        absent_regions : Regions to remove, grouped by country.
        city_updates : Instructions for modifying existing cities.
        must_present_cities : New cities to add, grouped by region.
        absent_cities : Cities to remove, grouped by region.
        special_user_considerations : Special user preferences or constraints.

    Returns:
        dict: Updated high-level itinerary in the same structured JSON format.
    """



    # Format the full input message for the model
    user_input = {
        'role': 'user',
        'parts': [{
            'text': (
                f"current_high_level_itinerary: {current_itinerary}, "
                f"itinerary_country_updates: {country_updates}, "
                f"countries_that_must_present: {must_present_countries}, "
                f"countries_that_must_not_present: {absent_countries}, "
                f"itinerary_region_updates: {region_updates}, "
                f"regions_that_must_present: {must_present_regions}, "
                f"regions_that_must_not_present: {absent_regions}, "
                f"itinerary_city_updates: {city_updates}, "
                f"cities_that_must_present: {must_present_cities}, "
                f"cities_that_must_not_present: {absent_cities}, "
                f"special_considerations: {special_user_considerations}"
            )
        }]
    }

    updated_itinerary = None
    try:
        # Call the Gemini LLM to apply updates
        response = await update_high_level_itinerary_client.aio.models.generate_content(
            model="gemini-2.5-flash", # using a reasoing model for this case
            contents=user_input,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=UPDATE_HIGH_LEVEL_ITINERARY_SYSTEM_INSTRUCTIONS,
            )
        )

        # Parse the updated itinerary from the LLM response
        if response.candidates:
            raw_response = response.candidates[0].content.parts[0].text
            updated_itinerary = json.loads(raw_response)
        print("Updated high-level itinerary received from LLM.")
    except Exception as e:
        # Error during LLM interaction (connection, parsing, etc.)
        print(f"Error during Gemini API call for high level itinerary update: {e}")

    return updated_itinerary




def get_city_experiences_map(experiences):
    """
    Creates a dictionary mapping city IDs to a list of experience IDs.

    Args:
        experiences: A list of dictionaries representing countries, regions,
                     cities, and experiences.

    Returns:
        A dictionary where keys are city IDs and values are lists of experience IDs.
    """
    city_experiences_map = {}
    for country in experiences:
        for region in country.get('regions', []):
            for city in region.get('cities', []):
                city_id = city['id']
                experience_ids = [exp['id'] for exp in city.get('experiences', [])]
                city_experiences_map[city_id] = experience_ids
    return city_experiences_map


def format_city_data(city_dict):
    """
    Formats a single city dictionary into the specified output structure.
    Safely handles cases where city_dict or experiences lack coordinates.
    """
    coords = city_dict.get("coordinates")
    if coords and len(coords) == 2:
        city_center = {"latitude": coords[0], "longitude": coords[1]}
    else:
        city_center = None   # or {"latitude": None, "longitude": None}
    
    experiences_coords = []
    experiences_names = []
    for exp in city_dict.get("experiences", []):
        exp_coords = exp.get("coordinates")
        if exp_coords and len(exp_coords) == 2:
            experiences_coords.append({"latitude": exp_coords[0], "longitude": exp_coords[1]})
        # Always include name, even if coords are missing
        experiences_names.append(exp.get("name", "Unknown"))

    return {
        "pickup_location": city_center,
        "delivery_locations": experiences_coords,
        "labels": experiences_names,
    }




def find_changed_cities(old_experiences, new_experiences):
    """
    Compares two experiences dictionaries to find new and updated cities.

    Args:
        old_experiences: The old experiences data.
        new_experiences: The new experiences data.

    Returns:
        A dictionary of formatted data for new or changed cities.
    """
    old_map = get_city_experiences_map(old_experiences)
    new_map = get_city_experiences_map(new_experiences)

    changed_cities_data = {}

    # Iterate through all cities in the new data to find new or changed ones
    for country in new_experiences:
        for region in country.get('regions', []):
            for city in region.get('cities', []):
                city_id = city['id']
                
                # Check for new cities
                if city_id not in old_map:
                    #print(f"Found new city: {city_id}")
                    #print(json.dumps(city, indent=4))
                    
                    changed_cities_data[city_id] = format_city_data(city)
                else:
                    # Check for changed experiences in existing cities
                    old_exp_ids = set(old_map[city_id])
                    new_exp_ids = set(new_map[city_id])
                    
                    if old_exp_ids != new_exp_ids:
                        #print(f"Found changed city: {city_id}")
                        #print(json.dumps(city, indent=4))
                        changed_cities_data[city_id] = format_city_data(city)
    
    return changed_cities_data




def prettify_experience_updates_nested(experiences_by_city, action="added"):
    """
    Converts a nested dict of experiences by city into LLM readable update strings.

    Args:
        experiences_by_city (dict): Mapping of city_id → {exp_id: exp_name}.
        action (str): Action word to describe the update (e.g., "added", "removed").

    Returns:
        dict: city_id → list of formatted update strings.
    """
    formatted_updates = {}

    if experiences_by_city:
        for city_id, experiences in experiences_by_city.items():
            updates = [
                f"Experience '{exp_name}' ({exp_id}) {action}."
                for exp_id, exp_name in experiences.items()
            ]
            formatted_updates[city_id] = updates

    return formatted_updates



def merge_dicts_of_lists(dict1, dict2):
    """
    Merges two dictionaries where each value is a list.
    If a key exists in both, lists are concatenated.

    Args:
        dict1 (dict): First dictionary.
        dict2 (dict): Second dictionary.

    Returns:
        dict: Merged dictionary.
    """
    merged = {key: value.copy() for key, value in dict1.items()}

    for key, value in dict2.items():
        if key in merged:
            merged[key].extend(value)
        else:
            merged[key] = value.copy()

    return merged





async def update_single_city_itinerary_via_llm(
    batch_item

):
    """
    Update the detailed intra-city, day-wise itinerary using an LLM .

    Returns:
        dict or None: A structured city-level itinerary returned by the LLM or None on failure.
    """
    city_id = batch_item["city_id"]
    city_context= batch_item["city_context"]
    city_days_context= batch_item["city_days_context"]
    current_itinerary= batch_item["current_itinerary"]
    special_considerations= batch_item["special_considerations"]


    try:
        # Prepare structured input for the model
        llm_input = {
            "role": "user",
            "parts": [
                {
                    "text": (
                        f"current_itinerary: {current_itinerary}, "
                        f"city_context: {city_context}, "
                        f"city_days_context: {city_days_context}, "
                        f"special_considerations: {special_considerations}"
                    )
                }
            ]
        }

        # Call the LLM to generate the itinerary
        response = await update_city_level_itinerary_client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=llm_input,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=UPDATE_CITY_ITINERARY_SYSTEM_INSTRUCTIONS
            )
        )
        respons = None
        if response.candidates:
            raw_json_text = response.candidates[0].content.parts[0].text
            respons= json.loads(raw_json_text)
        
        return {"city_id": city_id, "result": respons}


    except Exception as e:
        print(f"[LLM Error] Failed to update city itinerary: {e}")

    return None





async def generate_single_city_itinerary_via_llm(
    batch_item

):
    """
    Generates a detailed intra-city, day-wise itinerary using an LLM .

    Returns:
        dict or None: A structured city-level itinerary returned by the LLM or None on failure.
    """
    city_id = batch_item["city_id"]
    city_context= batch_item["city_context"]
    city_days_context= batch_item["city_days_context"]
    special_considerations= batch_item["special_considerations"]
    
    try:
        # Prepare structured input for the model
        llm_input = {
            "role": "user",
            "parts": [
                {
                    "text": (
                        f"city_context: {city_context}, "
                        f"city_days_context: {city_days_context}, "
                        f"special_considerations: {special_considerations}"
                    )
                }
            ]
        }

        # Call the LLM to generate the itinerary
        response = await single_city_plan_build_client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=llm_input,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=SINGLE_CITY_ITINERARY_SYSTEM_INSTRUCTIONS
            )
        )
        respons = None
        if response.candidates:
            raw_json_text = response.candidates[0].content.parts[0].text
            respons= json.loads(raw_json_text)
        
        return {"city_id": city_id, "result": respons}


    except Exception as e:
        print(f"[LLM Error] Failed to generate city itinerary: {e}")

    return None


def remove_id_keys(itinerary_dict):
    """
    Removes 'country_id', 'region_id', and 'city_id' keys from all
    block dictionaries within a city-level itinerary data structure.

    Args:
        itinerary_dict (dict): A dictionary where keys are city IDs and
                               values are dictionaries of day-by-day itineraries.

    Returns:
        dict: The modified itinerary dictionary with the specified keys removed.
    """
    # Iterate through each city in the dictionary
    for city_id, city_data in itinerary_dict.items():
        # Check if city_data is a dictionary with actual content
        if not isinstance(city_data, dict) or not city_data:
            # If not a valid dictionary or is empty,
            # set a placeholder value and move to the next city
            itinerary_dict[city_id] = {"placeholder": "No valid itinerary data"}
            continue  # Skips the rest of the loops for this city

        # Iterate through each day's data within that city
        for day, day_data in city_data.items():
            # Check if the 'blocks' key exists and is a list
            if 'blocks' in day_data and isinstance(day_data['blocks'], list):
                # Iterate through each block dictionary in the list
                for block in day_data['blocks']:
                    # Safely remove the specified keys if they exist
                    block.pop('country_id', None)
                    block.pop('region_id', None)
                    block.pop('city_id', None)

    return itinerary_dict