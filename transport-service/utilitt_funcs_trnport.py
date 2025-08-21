from utilit_system_instructions_schemas import *
import json
import re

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
single_city_plan_build_client =  genai.Client(api_key=api_key_3)
filter_experience_updates_client =  genai.Client(api_key=api_key_4)
update_high_level_itinerary_client = genai.Client(api_key=api_key_5)
update_city_level_itinerary_client = genai.Client(api_key=api_key_6)




def initialize_user_state():
    return {
        "regn_level_itinerary" : {},
        "city_level_itinerary": {},
        "country_location_ids": {},
        "country_level_itinerary": {},
        "high_level_itinerary": {},
        "firsttime": True
    }

def handle_first_time_call(request, location_ids_hierarchy):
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
    llm_response = get_initial_plan(starting_location, main_destinations, general_considerations, itinerary_country_updates, itinerary_region_updates, itinerary_city_updates)

    # Since the raw LLM response cannot be used for downstream processing, it is parsed into a structured dictionary
    high_level_itinerary = parse_initial_high_level_itinerary(starting_location, llm_response, location_ids_hierarchy)
    
    return high_level_itinerary



def build_main_destinations_from_raw_experiences_data(data):
    """
    Builds a nested dictionary structure of main destinations from input travel data.

    The structure includes:
    - National experiences at the country level
    - Regional experiences for each region
    - Cities with coordinates and experience count

    This filtered and structured format is used to power destination previews and maps,
    without storing full experience details.

    Args:
        data (list[dict]): List of country data with nested regions, cities, and experiences.

    Returns:
        dict: A structured dictionary of destinations, organized by country, region, and city.
    """

    def extract_experiences(experiences_list):
        """
        Returns a simplified experience dictionary mapping experience names
        to their coordinates, for quick lookup or mapping.
        """
        return {
            exp["name"]: {"coordinates": exp["coordinates"]}
            for exp in experiences_list
        }

    main_destinations = {}

    for country in data:
        country_name = country["name"]
        main_destinations[country_name] = {}

        # Include national-level experiences if available
        national_experiences = country.get("nationalExperiences", [])
        if national_experiences:
            main_destinations[country_name]["nationalExperiences"] = extract_experiences(national_experiences)

        for region in country.get("regions", []):
            region_name = region["name"]
            main_destinations[country_name][region_name] = {}

            # Include regional-level experiences if present
            regional_experiences = region.get("regionalExperiences", [])
            if regional_experiences:
                main_destinations[country_name][region_name]["regionalExperiences"] = extract_experiences(regional_experiences)

            for city in region.get("cities", []):
                city_name = city["name"]

                # Store only minimal data for cities (coordinates + experience count)
                main_destinations[country_name][region_name][city_name] = {
                    "coordinates": city.get("coordinates"),
                    "experiences": len(city.get("experiences", []))
                }

    return main_destinations



def get_initial_plan(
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
        response = gemini_client_initial_plan.models.generate_content(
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




def format_itinerary(itinerary: dict) -> dict:
    """
    Formats an itinerary dictionary by ensuring day and timeslot IDs are correctly
    sequenced and aligned with their keys.

    Args:
        itinerary: A dictionary representing a travel itinerary.

    Returns:
        The formatted itinerary dictionary.
    """
    for day_key, day_data in itinerary.items():
        try:
            day_number = int(day_key.split(' ')[1])
            expected_day_id = f"day_{day_number}"
            
            # Verify and fix the day_id
            if day_data.get("day_id") != expected_day_id:
                day_data["day_id"] = expected_day_id

            # Verify and fix the timeslot IDs
            if "timeslots" in day_data:
                for i, timeslot in enumerate(day_data["timeslots"], 1):
                    expected_timeslot_id = f"{expected_day_id}_slot_{i}"
                    timeslot["timeslot_id"] = expected_timeslot_id
        
        except (ValueError, IndexError):
            # This handles cases where the day_key format is unexpected,
            # for example, "Day One" instead of "Day 1".
            continue

    return itinerary



def merge_country_itineraries_by_day(itinerary_data: dict) -> dict:
    """
    Merges a nested itinerary dictionary (structured by country ID and segments)
    into a single, flat itinerary where the top-level keys are the days.

    This function correctly handles the nested structure created by a function
    like 'save_nested_country_itinerary', which groups itineraries into
    numbered segments ('1', '2', etc.) for each country.

    Args:
        # Example data where `country_01` is nested and `country_02` is flat.
        itinerary_data = {
            "country_01": {
                "1": {
                    "Day 1": {
                        "day_id": "day_1",
                        "timeslots": [
                            { "timeslot_id": "day_1_slot_1", "time": "9:00 am - 10:30 am", "city_id": "city_01", "title": "Arrival" },
                            { "timeslot_id": "day_1_slot_2", "time": "10:30 am - 12:30 pm", "city_id": "city_01", "title": "Willis Tower" }
                        ]
                    }
                },
                "2": {
                    "Day 2": {
                        "day_id": "day_2",
                        "timeslots": [
                            { "timeslot_id": "day_2_slot_1", "time": "8:00 am - 9:00 am", "city_id": "city_01", "title": "Breakfast" }
                        ]
                    }
                }
            },
            "country_02": {
                "Day 3": {
                    "day_id": "day_3",
                    "timeslots": [
                        { "timeslot_id": "day_3_slot_1", "time": "10:00 am - 12:00 pm", "city_id": "city_02", "title": "Eiffel Tower" }
                    ]
                }
            }
        }


    Returns:
        dict: A single, sorted dictionary with "Day X" as top-level keys,
              containing a chronological list of all timeslots.
    """
    merged_itinerary = {}

    for country_id, country_data in itinerary_data.items():
        # A temporary dictionary to flatten segments for the current country
        country_days = {}
        
        # Check if the data is a flat dictionary or nested in segments.
        # This handles both cases created by save_nested_country_itinerary.
        if isinstance(country_data, dict) and '1' in country_data:
            # Case 1: Data is nested with segment keys ('1', '2', etc.).
            # We must iterate through each segment to get the day data.
            for segment_key, segment_itinerary in country_data.items():
                country_days.update(segment_itinerary) # note that here , there is no risk or overwriting as there are not going to be same "Day N" key dicts in the system
        else:
            # Case 2: Data is a flat dictionary of days (e.g., for a new country_id).
            country_days = country_data
        # Now, for this country , data is like {"Day 1": ..., "Day 2": ...}

        # Now, iterate through the days we've collected for this country
        for day_key, schedule in country_days.items():
            if day_key not in merged_itinerary:
                # If the day is new to the merged itinerary, add it as is.
                merged_itinerary[day_key] = schedule
            else:
                # If the day already exists, we must merge the timeslots.
                # This handles itineraries that span multiple segments for the same day.
                if "timeslots" in merged_itinerary[day_key] and "timeslots" in schedule:
                    merged_itinerary[day_key]["timeslots"].extend(schedule["timeslots"])

    # fix any timeslots and day ids conflicts
    merged_itinerary = format_itinerary(merged_itinerary)
    # NOTE : that we are updating all the days and timeslot ids.other states who carry those needs to be updated
    
    # Finally, sort the top-level days by their number ("Day 1", "Day 2", etc.).
    sorted_itinerary = dict(
        sorted(
            merged_itinerary.items(),
            key=lambda item: int(item[0].split(" ")[1]) if item[0].startswith("Day ") else float("inf")
        )
    )

    return sorted_itinerary



def merge_city_itineraries_by_day(itinerary_data: dict) -> dict:
    """
    Merges a dictionary of isolated itineraries (grouped by city id)
    into a single itinerary dictionary where the top-level keys are the days.

    This version is modified to handle the new data structure where each day
    has a list of timeslot dictionaries.

    Args:
        itinerary_data (dict): A dictionary where top-level keys are city_ids,
                               and the values are dictionaries with "Day X" as keys.
                               Each day now contains a 'timeslots' list.

    Returns:
        dict: A new dictionary with "Day X" as the top-level keys, and the merged
              day-wise itinerary as values.
    """
    merged_itinerary = {}

    # Iterate through the top-level dictionary, which groups itineraries by city ID.
    for city_id, days_data in itinerary_data.items():
        # Iterate through each day's itinerary for the current city.
        for day, day_details in days_data.items():
            # If this is the first time we've encountered this day,
            # initialize its entry in the merged itinerary.
            if day not in merged_itinerary:
                merged_itinerary[day] = {
                    "day_id": day_details.get("day_id", None),
                    "timeslots": []
                }
            
            # Since 'day_details' is now a dictionary containing a 'timeslots' list,
            # we need to extend the list in the merged itinerary with the
            # timeslots from the current city's itinerary.
            # Using .get() for safety in case 'timeslots' key is missing.
            merged_itinerary[day]["timeslots"].extend(day_details.get("timeslots", []))

    merged_itinerary = format_itinerary(merged_itinerary)

    return merged_itinerary


def build_location_ids_hierarchy(data):
    """
    Builds a simplified ids hierarchical structure (Country → Region → City) from the full travel data.

    Includes optional national and regional experiences in a minimal form.

    Args:
        data : The full structured travel data with nested countries, regions, cities, and experiences.

    Returns:
        dict: A cleaned hierarchy containing countries, their regions, and cities, along with selected experience data.
    """

    def map_experiences(experiences):
        """Return minimal representation of experiences with just ID and name."""
        return [{"id": exp["id"], "name": exp["name"]} for exp in experiences]

    hierarchy = {"countries": []}

    for country in data:
        country_entry = {
            "id": country["id"],
            "name": country["name"],
            "regions": [],
        }

        # Include national-level experiences, if any
        national_experiences = country.get("nationalExperiences", [])
        if national_experiences:
            country_entry["nationalExperiences"] = map_experiences(national_experiences)

        for region in country.get("regions", []):
            region_entry = {
                "id": region["id"],
                "name": region["name"],
                "cities": [],
            }

            # Include region-level experiences, if any
            regional_experiences = region.get("regionalExperiences", [])
            if regional_experiences:
                region_entry["regionalExperiences"] = map_experiences(regional_experiences)

            for city in region.get("cities", []):
                city_entry = {
                    "id": city["id"],
                    "name": city["name"],
                }
                region_entry["cities"].append(city_entry)

            country_entry["regions"].append(region_entry)

        hierarchy["countries"].append(country_entry)

    return hierarchy


def parse_initial_high_level_itinerary(user_origin, itinerary, id_dict):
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
        response = gemini_client_initial_high_level_plan.models.generate_content(
            model="gemini-2.5-flash",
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


def add_custom_fields_to_timeslots(
    itinerary,
    custom_fields
):
    """
    Adds arbitrary custom fields to each timeslot in an itinerary.
    
    Args:
        itinerary (Dict[str, Any]): The existing itinerary dictionary.
        custom_fields (Dict[str, Any]): Key-value pairs to add to each timeslot.
    
    Returns:
        Dict[str, Any]: A new itinerary dictionary with custom fields added.
    """
    from copy import deepcopy
    updated_itinerary = deepcopy(itinerary)

    for day_key, day_content in updated_itinerary.items():
        timeslots = day_content.get("timeslots", [])
        if not timeslots:
            continue  # Skip days with no timeslots
        for slot in timeslots:
            for key, value in custom_fields.items():
                slot[key] = value

    return updated_itinerary



def build_single_national_region_experience_itinerary(
    location_id,
    segment_data,
    country_data,
    departure_context,
    current_day_number,
    experiences_considerations_updates,
):
    """
    Processes a multi-area experience that is not anchored to a single city,
    and generates a structured day-wise itinerary segment for it.

    Args:
        location_id (str): The ID of the regional or nationwide experience (e.g., 'exp_42').
        segment_data (dict): The full segment routing context containing steps, entry/exit info, etc.
        country_data (dict): Full structured country data (including experiences and metadata).
        departure_context (dict): Context about the previous location's departure.
        current_day_number (int): The current day number in the overall trip plan.

    Returns:
        tuple:
            - city_itinerary (dict): The generated day-wise itinerary for this experience.
            - departure_context (dict): Updated departure info for the next destination.
            - current_day_number (int): Updated day number after this segment.
    """
    # Get experience details and travel entry/exit context
    experience_data = get_multi_area_experience_by_id(country_data, location_id)
    travel_context = extract_expereince_visit_context(location_id, segment_data)

    # Generate itinerary using the LLM
    itinerary_output = generate_inter_destination_itinerary_via_llm(
        experience_data,
        travel_context,
        departure_context,
        current_day_number,
        experiences_considerations_updates,
    )

    # Extract structured itinerary and update state
    city_itinerary, updated_departure = extract_itinerary_and_departure(itinerary_output)
    next_day_number = get_last_day_number_used(city_itinerary) + 1

    return city_itinerary, updated_departure, next_day_number



def build_single_city_itinerary(city_id, country_data, segment, departure, day_number, experiences_considerations_updates):
    """
    Builds a structured low-level day-wise itinerary for a single city.

    Args:
        city_id: The ID of the city to build itinerary for.
        country_data: Full country-level experience and city data.
        segment: The parent segment this city belongs to.
        departure: Timestamp or context of previous departure.
        day_number: Global day counter.

    Returns:
        tuple: (city_daywise_itinerary, updated_departure, updated_day_number)
    """

    # In a given city, there are POIs, attractions, and landmarks with fixed locations.
    # Some of them are clustered together or scattered across the city.
    # When building an accurate day-wise itinerary, the order in which these experiences are visited matters,
    # as it affects real-world routing. We use the Google Route Optimization API
    # to get the best optimized route to visit all these fixed locations, taking accommodation into account if available.
    city_data = get_city_by_id(country_data, city_id)
    city_id_, city_coord, exp_coords = extract_city_coordinates(city_data)
    ideal_route = plan_random_visit(city_id_, city_coord, exp_coords) # NOTE replace this with google route optmized api route

    # To provide a seamless and smooth single-city day-wise itinerary, 
    # the context of the previous and next locations matters.
    connected_locations_context = extract_city_visit_context(city_id, segment)

    city_itinerary = generate_single_city_itinerary_via_llm(
        ideal_route,
        city_data,
        connected_locations_context,
        departure,
        day_number,
        experiences_considerations_updates,
    )

    city_itinerary, departure = extract_itinerary_and_departure(city_itinerary)
    day_number = get_last_day_number_used(city_itinerary) + 1

    return city_itinerary, departure, day_number


def build_single_country_itinerary(segment, experiences_basics, day_number, departure, experiences_updates):
    """
    Builds a full day-wise itinerary for a single country or segment.

    Returns:
        tuple: (country_id, country_daywise_itinerary, city_level_itineraries, updated_departure, updated_day_number, visited_city_ids)
    """
    temp_city_lvl_itns = {}

    # LLM responses sometimes contain artifact IDs — filter them out and keep only the valid ones.
    country_id = get_unique_strings(segment["country_id"])
    country_data = get_country_by_id(experiences_basics, country_id)

    city_order_ids = get_unique_strings(segment["location_order_ids"])
    real_city_ids = get_all_location_based_ids(country_data)
    filtered_ids = filter_valid_city_ids(city_order_ids, real_city_ids)


    for loc_id in filtered_ids:
        if loc_id.startswith("city_"):
            city_itinerary, departure, day_number = build_single_city_itinerary(loc_id, country_data, segment, departure, day_number, experiences_updates.get(loc_id))
            region_id = get_region_id(country_data, loc_id)
        elif loc_id.startswith("exp_"):
            region_id = "None"
            city_itinerary, departure, day_number = build_single_national_region_experience_itinerary(loc_id, segment, country_data, departure, day_number, experiences_updates.get(loc_id))
        else:
            raise Exception

        
        custom_fields = {
            "city_id": loc_id,
            "region_id": region_id,
            "country_id": country_id}
        
        city_itinerary = add_custom_fields_to_timeslots(city_itinerary, custom_fields)


        temp_city_lvl_itns = save_nested_city_itinerary(temp_city_lvl_itns, loc_id, city_itinerary)
        
    # create a single daywise itinerary for this country/segment by incooperating all the locations in that country
    country_daywise_itinerary = merge_city_itineraries_by_day(temp_city_lvl_itns)
    # NOTE : inside the merge_city_itineraries_by_day() , the timeslots ids are updates. but  temp_city_lvl_itns contain old ids. that must be updates as now we have updates all timeslots ids


    return (
        country_id,
        country_daywise_itinerary,
        temp_city_lvl_itns,
        departure,
        day_number,
        filtered_ids
    )


def build_full_multicountry_daywise_itinerary(segments, experiences_basics, day_number, departure, city_level_itinerary, country_location_ids, country_level_itinerary, experiences_updates):
    """
    Builds a full day-wise itinerary for a multi-country trip based on provided segments.

    Args:
        segments: List of segments, each representing a country or region trip.
        experiences_basics: filtered experience dataset.

    Returns:
        dict: Final structured itinerary grouped by country and day.
    """
    print("3")
    for segment in segments:
        (
            country_id,
            country_daywise,
            city_itns,
            departure,
            day_number,
            visited_city_ids
        ) = build_single_country_itinerary(segment, experiences_basics, day_number, departure, experiences_updates)
        print("5")
        country_location_ids = merge_country_location_ids(country_location_ids, country_id, visited_city_ids) #
        city_level_itinerary = {**city_level_itinerary, **city_itns} # NO SAME CITY TWICE. CURRENTLY WE DONT SUPPORT SAME CITY AS SAME COUNTRY MECHANISM
        country_level_itinerary = save_nested_country_itinerary(country_level_itinerary, country_id, country_daywise) #
    print("6")
    final_itinerary = merge_country_itineraries_by_day(country_level_itinerary) # 
    # NOTE : inside the merge_country_itineraries_by_day() , the timeslots ids are updates. but  other stat varibles still contain old ids. 

    return final_itinerary, city_level_itinerary, country_location_ids, country_level_itinerary # 






def update_high_level_itinerary__via_LLM(
    current_itinerary,
    country_updates,
    new_countries_to_add,
    countries_to_remove,
    region_updates,
    new_regions_by_country,
    regions_to_remove_by_country,
    city_updates,
    new_cities_by_region,
    cities_to_remove_by_region,
    special_user_considerations,
):
    """
    Updates the high-level travel itinerary based on various instructions.

    Parameters:
        current_itinerary : The existing structured itinerary.
        country_updates : Instructions for modifying existing countries in the itinerary.
        new_countries_to_add : Countries to add to the itinerary.
        countries_to_remove : Countries to remove from the itinerary.
        region_updates : Instructions for modifying existing regions.
        new_regions_by_country : New regions to add, grouped by country.
        regions_to_remove_by_country : Regions to remove, grouped by country.
        city_updates : Instructions for modifying existing cities.
        new_cities_by_region : New cities to add, grouped by region.
        cities_to_remove_by_region : Cities to remove, grouped by region.
        special_user_considerations : Special user preferences or constraints.
        client (object): LLM client used to generate the updated itinerary.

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
                f"countries_that_must_present: {new_countries_to_add}, "
                f"countries_that_must_not_present: {countries_to_remove}, "
                f"itinerary_region_updates: {region_updates}, "
                f"regions_that_must_present: {new_regions_by_country}, "
                f"regions_that_must_not_present: {regions_to_remove_by_country}, "
                f"itinerary_city_updates: {city_updates}, "
                f"cities_that_must_present: {new_cities_by_region}, "
                f"cities_remove_by_region: {cities_to_remove_by_region}, "
                f"special_considerations: {special_user_considerations}"
            )
        }]
    }

    updated_itinerary = None
    try:
        # Call the Gemini LLM to apply updates
        response = update_high_level_itinerary_client.models.generate_content(
            model="gemini-2.5-pro", # using a reasoing model for this case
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

    except Exception as e:
        # Error during LLM interaction (connection, parsing, etc.)
        print(f"Error during Gemini API call for itinerary update: {e}")

    return updated_itinerary


def update_itinerary_segments(
    segments,
    experiences_basics,
    country_location_ids,
    high_level_itinerary,
    city_level_itinerary,
    itinerary_experience_updates,
    departure,
    day_number,
    new_country_loc_ids,
    new_city_lvl_itns,
    new_country_lvl_itns,
):
    """
    Processes each segment of a high-level itinerary to update city- and country-level itineraries.

    Args:
        segments : List of itinerary segments, each representing a country or part of a country.
        experiences_basics : Master data of countries and their experiences.
        country_location_ids : Mapping of country IDs to previously visited location IDs.
        high_level_itinerary : Current high-level itinerary data.
        city_level_itinerary : Existing city-level day-wise itineraries.
        itinerary_experience_updates (dict): Experience updates grouped by city.
        departure : Current departure time/state.
        day_number : Current day counter for itinerary.
        new_country_loc_ids : Collector for new location IDs by country.
        new_city_lvl_itns : Collector for new city-level itineraries.
        new_country_lvl_itns : Collector for new country-level itineraries.

    Returns:
        tuple: final_itinerary, new_country_loc_ids, new_city_lvl_itns, new_country_lvl_itns
    """
    for segment in segments:
        # Each segment typically covers a full country or a portion of it.
        # Due to travel patterns, countries may appear multiple times as separate segments.
        # Example: Exploring southern Italy, then Greece, then northern Italy, and returning to central Italy.
        
        country_id = segment["country_id"]
        segment_id = segment["segment_number"]

        print(f"Processing country_id: {country_id}")

        # Fetch the master country data
        country_dict = get_country_by_id(experiences_basics, country_id)

        if country_id in country_location_ids:
            # This country is already in the plan; update itinerary accordingly.

            last_visited_location_ids = country_location_ids[country_id]
            print("Last visited locations:")
            #print(json.dumps(last_visited_location_ids, indent=2))

            # Current segment's ordered location IDs, filtered for uniqueness
            city_order_ids = get_unique_strings(segment["location_order_ids"])
            print("Current segment city order IDs:")
            #print(json.dumps(city_order_ids, indent=2))

            # Clean city IDs from artifacts to retain only valid ones
            real_city_ids = get_all_location_based_ids(country_dict)
            current_segment_loc_ids = filter_valid_city_ids(city_order_ids, real_city_ids)

            print("Filtered current segment location IDs:")
            #print(json.dumps(current_segment_loc_ids, indent=2))

            # Retrieve location IDs for this country in other segments, excluding current
            loc_ids_other_segments = get_location_ids_by_country_id(high_level_itinerary, segment_id, country_id)
            #print("Location IDs of other segments for this country:")
            #print(json.dumps(loc_ids_other_segments, indent=2))

            # Determine new and existing location IDs of the **current country segment**
            classification_result = classify_first_segment_locations(last_visited_location_ids, current_segment_loc_ids, loc_ids_other_segments)
            new_location_ids = classification_result["new_location_ids"]
            old_location_ids = classification_result["old_location_ids"]

            print("Classification result:")
            print(json.dumps(classification_result, indent=2))

            # Retrieve existing day-wise itineraries for old locations in this segment
            old_cities_daywise = get_city_daywise_itineraries(old_location_ids, city_level_itinerary)

            temp_city_lvl_itns = {}

            for loc_id in current_segment_loc_ids:
                if loc_id in new_location_ids:
                    print(f"Adding new city/experience: {loc_id}")

                    if loc_id.startswith("city_"):
                        region_id = get_region_id(country_dict, loc_id)
                        city_itinerary, departure, day_number = build_single_city_itinerary(loc_id, country_dict, segment, departure, day_number, itinerary_experience_updates.get(loc_id))

                    elif loc_id.startswith("exp_"):
                        region_id = "None"
                        city_itinerary, departure, day_number = build_single_national_region_experience_itinerary(loc_id, segment, country_dict, departure, day_number, itinerary_experience_updates.get(loc_id))


                else:
                    print(f"Updating existing city/experience: {loc_id}")
                    # NOTE that currentyl there is no any pre verification layer to dcide whetehr this location needs updates or not
                    city_iti = old_cities_daywise[loc_id]
                    connected_locations_context = get_city_visit_details(loc_id, segment)
                    city_data = get_city_by_id(country_dict, loc_id)

                    ideal_route = None
                    if loc_id.startswith("city_"):
                        city_id_, city_coord, experiences_ids_coords = extract_city_coordinates(city_data)
                        ideal_route = plan_random_visit(city_id_, city_coord, experiences_ids_coords)

                    laste_updated_city_itinary = update_city_itin_LLM(
                        city_iti, ideal_route, city_data, connected_locations_context,
                        departure, day_number, itinerary_experience_updates.get(loc_id)
                    )

                    city_itinerary, departure = extract_itinerary_and_departure(laste_updated_city_itinary)
                    last_day = get_last_day_number_used(city_itinerary)
                    day_number = last_day + 1  # Update for next city
                    region_id = get_region_id(country_dict, loc_id)


                custom_fields = {
                    "city_id": loc_id,
                    "region_id": region_id,
                    "country_id": country_id}
                
                city_itinerary = add_custom_fields_to_timeslots(city_itinerary, custom_fields)

                temp_city_lvl_itns = save_nested_city_itinerary(temp_city_lvl_itns, loc_id, city_itinerary)

            #print(json.dumps(new_country_loc_ids, indent=2))
            new_country_loc_ids = merge_country_location_ids(new_country_loc_ids, country_id, current_segment_loc_ids)
            #print(json.dumps(new_country_loc_ids, indent=2))

            new_city_lvl_itns = {**new_city_lvl_itns, **temp_city_lvl_itns}  # Avoid duplicate city entries
            #print(json.dumps(new_city_lvl_itns, indent=2))

            country_level_daywise_itinerary = merge_city_itineraries_by_day(temp_city_lvl_itns)

            #print(json.dumps(new_country_lvl_itns, indent=2))
            new_country_lvl_itns = save_nested_country_itinerary(new_country_lvl_itns, country_id, country_level_daywise_itinerary)
            #print(json.dumps(new_country_lvl_itns, indent=2))

        else:
            # This is a newly added country segment; generate its itinerary from scratch.

            print("Processing new country segment")

            (
            country_id,
            country_daywise,
            city_itns,
            departure,
            day_number,
            visited_city_ids
            ) = build_single_country_itinerary(segment, experiences_basics, day_number, departure, itinerary_experience_updates)

            new_country_loc_ids = merge_country_location_ids(new_country_loc_ids, country_id, visited_city_ids) #
            new_city_lvl_itns = {**new_city_lvl_itns, **city_itns} # NO SAME CITY TWICE
            new_country_lvl_itns = save_nested_country_itinerary(new_country_lvl_itns, country_id, country_daywise) #

    final_itinerary = merge_country_itineraries_by_day(new_country_lvl_itns) # 


    return final_itinerary, new_country_loc_ids, new_city_lvl_itns, new_country_lvl_itns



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


def filter_experience_updates_by_city(id_map, update_texts, new_experiences_by_city, remove_experiences_by_city):
    """
    Uses LLM to map natural language itinerary updates to specific cities using experience and city ID mappings.

    Args:
        id_map (dict): Country → Region → City → Experiences hierarchy, including IDs and names.
        update_texts (list): List of natural language update strings.
        new_experiences_by_city (dict): City-wise mapping of newly added experience names.
        remove_experiences_by_city (dict): City-wise mapping of removed experience names.

    Returns:
        dict: Mapping of city_id → list of relevant update strings.
    """

    # Format input for Gemini model
    llm_input = {
        'role': 'user',
        'parts': [{
            'text': f"id_map: {id_map}, itinerary_experience_updates: {update_texts}"
        }]
    }

    updates_by_city = {} 

    try:
        response = filter_experience_updates_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=llm_input,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=filter_experience_updates_system_instructions,
            )
        )

        # Parse LLM response
        content_text = response.candidates[0].content.parts[0].text if response.candidates else None
        updates_by_city = json.loads(content_text)

        # Add new and removal experience updates (human-readable)
        prettified_updates_new = prettify_experience_updates_nested(new_experiences_by_city, action="added")
        prettified_updates_remv = prettify_experience_updates_nested(remove_experiences_by_city, action="removed")

        updates_by_city = merge_dicts_of_lists(updates_by_city, prettified_updates_new)
        updates_by_city = merge_dicts_of_lists(updates_by_city, prettified_updates_remv)

    except Exception as e:
        print(f"Error during LLM call for experience update filtering: {e}")

    return updates_by_city



def get_country_by_id(itinerary: list[dict], country_id: str) -> dict | None:
    """
    Retrieve a country dictionary from the itinerary list by its ID.

    Args:
        itinerary (list[dict]): A list of countries with nested region/city data.
        country_id (str): The ID of the country to search for (e.g., "country_01").

    Returns:
        dict | None: The matching country dictionary if found, otherwise None.
    """
    if not itinerary or not country_id:
        return None

    return next((country for country in itinerary if country.get('id') == country_id), None)



def get_region_id(data: dict, city_id: str) -> str | None:
    """
    Finds the region ID for a given city ID within a nested data structure.

    Args:
        data: The dictionary containing country, regions, and cities.
        city_id: The ID of the city to look for.

    Returns:
        The ID of the region the city belongs to, or None if the city is not found.
    """
    # Use .get() to safely access 'regions' and default to an empty list
    # if the key is not present, preventing errors.
    for region in data.get("regions", []):
        # Similarly, use .get() to safely access 'cities'.
        for city in region.get("cities", []):
            if city.get("id") == city_id:
                # If the city ID matches, return the ID of the current region.
                return region.get("id")

    # If the loops complete without finding a match, return None.
    return None


def get_city_by_id(country_data, target_city_id):
    """
    Retrieves a city dictionary from a given country's data using the city ID.

    Args:
        country_data (dict): A dictionary representing the country structure, including regions and cities.
        target_city_id (str): The ID of the city to search for.

    Returns:
        dict or None: The city dictionary if found, otherwise None.
    """
    for region in country_data.get('regions', []):
        for city in region.get('cities', []):
            if city.get('id') == target_city_id:
                return city
    return None



def get_multi_area_experience_by_id(country_data, target_exp_id):
    """
    Retrieves a national or regional experience dictionary using the experience ID.

    Args:
        country_data (dict): A dictionary representing the country structure.
        target_exp_id (str): The ID of the experience to search for.

    Returns:
        dict or None: The experience dictionary if found, otherwise None.
    """
    # Search nationalExperiences
    for exp in country_data.get("nationalExperiences", []):
        if exp.get("id") == target_exp_id:
            return exp

    # Search regionalExperiences in each region
    for region in country_data.get("regions", []):
        for exp in region.get("regionalExperiences", []):
            if exp.get("id") == target_exp_id:
                return exp

    return None


def merge_country_location_ids(country_location_map, country_id, new_location_ids):
    """
    Adds or merges location IDs under the given country ID in the mapping.

    If the country ID already exists, it extends the list of location IDs;
    otherwise, it initializes a new list. Ensures values are not duplicated.

    Args:
        country_location_map (dict): Dictionary mapping country IDs to lists of location IDs.
        country_id (str): The key representing the country.
        new_location_ids (list): A list of new location IDs to add under this country.

    Returns:
        dict: Updated dictionary with the merged location ID list.
    """
    existing_ids = country_location_map.get(country_id, [])
    
    # Merge without duplicates
    combined_ids = existing_ids + new_location_ids

    country_location_map[country_id] = combined_ids
    return country_location_map



def classify_first_segment_locations(
    previous_segment_location_ids,
    current_segment_location_ids,
    other_current_segments_location_ids
):
    """
    Categorizes locations in the current segment as 'new' or 'old'.

    'Old' locations are those that were also visited during the previous segment trip.
    'New' locations are those unique to the current segment — not seen in the previous segment
    or in any of the other segments of the current trip.

    Args:
        previous_segment_location_ids (list): Location IDs from the previous country trip (segment).
        current_segment_location_ids (list): Location IDs from the current country trip (segment).
        other_current_segments_location_ids (list): Location IDs from other segments in the current trip.

    Returns:
        dict: A dictionary with:
            - "new_location_ids": List of new locations in the current segment.
            - "old_location_ids": List of locations repeated from the previous trip.
    """
    previous_segment_locations = set(previous_segment_location_ids)
    other_current_segment_locations = set(other_current_segments_location_ids)
    current_segment_locations = set(current_segment_location_ids)

    # Old locations: visited in both the current and previous segments
    old_location_ids = list(current_segment_locations & previous_segment_locations)

    # New locations: only visited in this segment, not in previous or other current segments
    new_location_ids = list(current_segment_locations - previous_segment_locations - other_current_segment_locations)

    return {
        "new_location_ids": new_location_ids,
        "old_location_ids": old_location_ids
    }



def get_city_daywise_itineraries(city_ids, full_itinerary_by_city):
    """
    Extracts day-wise itineraries for the specified cities.

    This function filters a full itinerary dictionary to return only the
    day-wise itineraries for the cities identified by the given city IDs.

    Args:
        city_ids (list): List of city IDs whose itineraries should be returned.
        full_itinerary_by_city (dict): Dictionary where keys are city IDs and
                                       values are day-wise itineraries for each city.

    Returns:
        dict: A dictionary containing only the day-wise itineraries for the specified city IDs.
    """
    return {
        city_id: full_itinerary_by_city[city_id]
        for city_id in city_ids
        if city_id in full_itinerary_by_city
    }




# Function to extract location IDs by country ID
def get_location_ids_by_country_id(itinerary_data, segment_id, target_country_id):
    """
    Returns a flat list of unique location IDs from segments matching the given country ID.
    Only includes IDs that start with 'city_' or 'exp_'.

    Args:
        itinerary_data (dict): The full itinerary dictionary.
        target_country_id (str): The country ID to search for.

    Returns:
        list: A filtered and deduplicated list of location IDs.
    """
    matching_location_ids = []

    for segment in itinerary_data.get("segments", []):
        if segment.get("segment_number") != segment_id:
            if segment.get("country_id") == target_country_id:
                matching_location_ids.extend(segment.get("location_order_ids", []))

    # Filter IDs starting with 'city_' or 'exp_' and ensure uniqueness
    filtered_ids = {
        loc_id for loc_id in matching_location_ids
        if loc_id.startswith("city_") or loc_id.startswith("exp_")
    }

    return list(filtered_ids)


def get_all_location_based_ids(country_dict):
    """
    Returns all location-related IDs from a country dictionary as a flat list.

    Includes:
    - City IDs
    - Region-level experience IDs
    - Country-level experience IDs

    Args:
        country_dict (dict): A dictionary representing a single country.

    Returns:
        list: All relevant location-based IDs.
    """
    all_ids = []

    for region in country_dict.get('regions', []):
        for city in region.get('cities', []):
            city_id = city.get('id')
            if city_id:
                all_ids.append(city_id)

        for exp in region.get('regionalExperiences', []):
            exp_id = exp.get('id')
            if exp_id:
                all_ids.append(exp_id)

    for exp in country_dict.get('nationalExperiences', []):
        exp_id = exp.get('id')
        if exp_id:
            all_ids.append(exp_id)

    return all_ids




def filter_valid_city_ids(untrusted_ids, valid_ids):
    """
    Filters a list of untrusted city IDs, returning only those that are valid.

    Args:
        untrusted_ids (list): A list of city IDs from an unverified source.
        valid_ids (list): A list of trusted/known valid city IDs.

    Returns:
        list: Filtered list of city IDs that are both untrusted and valid.
    """

    result = []
    for city_id in untrusted_ids:
        if city_id in valid_ids:
            result.append(city_id)

    return result


import random

def plan_random_visit(city_id, city_center, places, mode='walking'):
    """
    Returns a randomized visit plan with simulated distances and times.

    Parameters:
    - city_id (str): City identifier
    - city_center (list): [latitude, longitude]
    - places (list): List of dicts with 'id' and 'coordinates'
    - mode (str): 'walking' or 'driving'

    Returns:
    - list of dicts with 'from', 'to', 'distance' (m), and 'time' (min)
    """

    speeds = {
        'walking': 1.4,   # ~5 km/h
        'driving': 13.9   # ~50 km/h
    }

    if mode not in speeds:
        raise ValueError("Mode must be 'walking' or 'driving'")

    speed = speeds[mode]

    visit_order = places[:]
    random.shuffle(visit_order)

    route = []
    last_id = f"{city_id}_center"

    for place in visit_order:
        dist = random.randint(300, 2500)  # simulate distance in meters
        time = dist / speed / 60  # convert to minutes

        route.append({
            'from': last_id,
            'to': place['id'],
            'distance_meters': dist,
            'time_minutes': round(time, 1)
        })

        last_id = place['id']

    return route



def extract_city_coordinates(city_dict):
    """
    Extracts the city center coordinates and the coordinates of all experiences within the city.

    Args:
        city_dict (dict): A dictionary representing a city with its experiences.

    Returns:
        tuple:
            - center_id (str): ID of the city.
            - center_coords (list): Coordinates of the city center (latitude, longitude).
            - experience_coords (list): List of dictionaries with 'id' and 'coordinates' of experiences.
    """
    center_id = city_dict.get("id")
    center_coords = city_dict.get("city_center_coordinates", [])

    experience_coords = []
    for experience in city_dict.get("experiences", []):
        if "coordinates" in experience :#and 'static_location': # only the places which has static locations are filererd. 
            # NOTE that still dont know how google route optimize api works when it comes to sea , air , harsh terrain locations. in order words , locatinis where a vehicle cannot reach. 
            #  Traveling Salesman Problem (TSP)
            experience_coords.append({
                "id": experience.get("id"),
                "coordinates": experience.get("coordinates")
            })

    return center_id, center_coords, experience_coords






def get_unique_strings(input_list: list[str]) -> list[str]:
    """
    Removes duplicates from a list of strings while preserving the original order.

    Args:
        input_list (list[str]): The list of strings to process.

    Returns:
        list[str]: A new list containing only the first occurrence of each unique string.
    """
    seen = set()
    unique_list = []

    if isinstance(input_list, list):
        for item in input_list:
            if item not in seen:
                seen.add(item)
                unique_list.append(item)
    elif isinstance(input_list, str):
        unique_list = input_list



    return unique_list



def get_city_visit_details(city_id, segment_data, previous_city=None, next_city=None):
    """
    Extracts visit details for a specific city from segment routing data.

    Args:
        city_id (str): The ID of the city to extract visit details for.
        segment_data (dict): A dictionary containing 'entry_point', 'exit_point', and 'steps' data for the travel segment.
        previous_city (dict, optional): The previous city in the itinerary. Defaults to None.
        next_city (dict, optional): The next city in the itinerary. Defaults to None.

    Returns:
        dict: A dictionary containing:
            - city (dict): The city details.
            - previous_city (dict or None): The previous city.
            - next_city (dict or None): The next city.
            - entry (dict or None): Entry-related travel data.
            - exit (dict or None): Exit-related travel data.
    """
    city_details = {
        "city": None,
        "previous_destination": previous_city,
        "entry": None,
        "next_destination": next_city,
        "exit": None
    }

    entry_point = segment_data.get("entry_point", {})
    exit_point = segment_data.get("exit_point", {})
    steps = segment_data.get("steps", [])

    # If city is the entry point
    if city_id == entry_point.get("entry_point_id"):
        city_details["city"] = entry_point.get("city")
        city_details["entry"] = _extract_travel_data(entry_point)

    # If city is the exit point
    if city_id == exit_point.get("exit_point_id"):
        if not city_details["city"]:
            city_details["city"] = exit_point.get("city")
        city_details["exit"] = _extract_travel_data(exit_point)

    # Iterate over step transitions
    for step in steps:
        if step.get("from_id") == city_id:
            city_details["city"] = step.get("from")
            city_details["next_destination"] = step.get("to")
            city_details["exit"] = _extract_travel_data(step)

        elif step.get("to_id") == city_id:
            city_details["city"] = step.get("to")
            city_details["previous_destination"] = step.get("from")
            city_details["entry"] = _extract_travel_data(step)

    return city_details


def extract_city_visit_context(city_id, segment, previous_city=None, next_city=None):
    """
    Extracts contextual visit information for a given city within a segment of a travel itinerary.

    This function determines how a specific city fits within the entry, exit, or step-based routing
    of a segment. It is used to help generate realistic day-wise itineraries by considering how the
    traveler arrives at and leaves the city, as well as nearby destinations.

    Args:
        city_id: ID of the city for which to extract visit context.
        segment: The travel segment data containing 'entry_point', 'exit_point', and 'steps'.
        previous_city: The city visited before this one (optional).
        next_city: The city visited after this one (optional).

    Returns:
        dict: A structured dictionary containing:
            - city: The target city object itself.
            - previous_destination: The city visited just before (if applicable).
            - entry: Travel info about arriving into this city (mode, time, etc.).
            - next_destination: The city visited just after (if applicable).
            - exit: Travel info about leaving this city.
    """

    context = {
        "city": None,
        "previous_destination": previous_city,
        "entry": None,
        "next_destination": next_city,
        "exit": None
    }

    entry_point = segment.get("entry_point", {})
    exit_point = segment.get("exit_point", {})
    steps = segment.get("steps", [])

    # Determine if the city is the first city in the segment
    if city_id == entry_point.get("entry_point_id"):
        context["city"] = entry_point.get("city")
        context["entry"] = _extract_travel_data(entry_point)

    # Determine if the city is the last city in the segment
    if city_id == exit_point.get("exit_point_id"):
        if not context["city"]:
            context["city"] = exit_point.get("city")
        context["exit"] = _extract_travel_data(exit_point)

    # Check all transitions between cities within the segment
    for step in steps:
        if step.get("from_id") == city_id:
            # City is the departure point of this step; capture exit and next destination
            context["city"] = step.get("from")
            context["next_destination"] = step.get("to")
            context["exit"] = _extract_travel_data(step)

        elif step.get("to_id") == city_id:
            # City is the arrival point of this step; capture entry and previous destination
            context["city"] = step.get("to")
            context["previous_destination"] = step.get("from")
            context["entry"] = _extract_travel_data(step)

    return context


def extract_expereince_visit_context(exp_id, segment, previous_city=None, next_city=None):
    """
    Extracts contextual visit information for a given nation or region expereince within a segment of a travel itinerary.

    This function determines how a specific expereince fits within the entry, exit, or step-based routing
    of a segment. It is used to help generate realistic day-wise itineraries by considering how the
    traveler arrives at and leaves the expereince, as well as nearby destinations.

    Args:
        exp_id: ID of the expereince for which to extract visit context.
        segment: The travel segment data containing 'entry_point', 'exit_point', and 'steps'.
        previous_city: The city visited before this one (optional).
        next_city: The city visited after this one (optional).

    Returns:
        dict: A structured dictionary containing:
            - destination: The target expereince itself.
            - previous_destination: The city visited just before (if applicable).
            - entry: Travel info about arriving into this expereince (mode, time, etc.).
            - next_destination: The city visited just after (if applicable).
            - exit: Travel info about leaving this expereince.
    """


    context = {
        "destination": None,
        "previous_destination": previous_city,
        "entry": None,
        "next_destination": next_city,
        "exit": None
    }


    steps = segment.get("steps", [])


    # Iterate over step transitions within the segment
    for step in steps:
        if step.get("from_id") == exp_id:
            context["destination"] = step.get("from")
            context["next_destination"] = step.get("to")
            context["exit"] = _extract_travel_data(step)

        elif step.get("to_id") == exp_id:
            context["destination"] = step.get("to")
            context["previous_destination"] = step.get("from")
            context["entry"] = _extract_travel_data(step)

    return context







def _extract_travel_data(source):
    """
    Helper function to extract common travel metadata from entry, exit, or step objects.

    Args:
        source (dict): The source dictionary containing travel data.

    Returns:
        dict: A dictionary with route and transport details.
    """
    return {
        "locations_names": source.get("locations_names"),
        "mode_of_transport": source.get("mode_of_transport"),
        "duration": source.get("duration"),
        "route_details": source.get("route_details"),
        "justification": source.get("justification")
    }




def extract_filtered_experiences(itinerary):
    """
    Extracts and filters only the relevant experience-related fields from the raw experience object.

    This prepares the data for use in routing and itinerary planning by removing
    unnecessary fields and keeping only core details like name, coordinates, and timing.

    Args:
        itinerary : A list of countries, each containing nested regions, cities, and experiences.

    Returns:
        list: A cleaned list of countries with filtered experiences at national, regional, and city levels.
    """

    def filter_fields(exp):
        """
        Select only key fields from an experience for travel logic.

        Args:
            exp : A single experience dictionary.

        Returns:
            dict: A simplified dictionary with only the relevant experience data.
        """
        return {
            "id": exp.get("id"),
            "name": exp.get("name"),
            "coordinates": exp.get("coordinates"),
            # Optional fields useful for advanced planning
            "address": exp.get("address"),
            "static_location": exp.get("static_location"),
            "time_bound": exp.get("time_bound"),
            "description": exp.get("description"),
            "opening_hours": exp.get("opening_hours"),
        }

    filtered_result = []

    for country in itinerary:
        country_entry = {
            "id": country["id"],
            "name": country["name"],
            "regions": []
        }

        # Include national-level experiences, if any
        national_experiences = [filter_fields(exp) for exp in country.get("nationalExperiences", [])]
        if national_experiences:
            country_entry["nationalExperiences"] = national_experiences

        for region in country.get("regions", []):
            region_entry = {
                "id": region["id"],
                "name": region["name"],
                "cities": []
            }

            # Include regional-level experiences
            regional_experiences = [filter_fields(exp) for exp in region.get("regionalExperiences", [])]
            if regional_experiences:
                region_entry["regionalExperiences"] = regional_experiences

            for city in region.get("cities", []):
                city_entry = {
                    "id": city["id"],
                    "name": city["name"],
                    "city_center_coordinates": city.get("coordinates"),
                    "experiences": [filter_fields(exp) for exp in city.get("experiences", [])]
                }
                region_entry["cities"].append(city_entry)

            country_entry["regions"].append(region_entry)

        filtered_result.append(country_entry)

    return filtered_result




def generate_inter_destination_itinerary_via_llm(
    destination_experiences,
    entry_exit_context,
    previous_departure_info,
    start_day_number,
    special_considerations,
):
    """
    Generates a structured day-wise itinerary for region-wide or national-wide experiences
    that are not tied to a single city, using an LLM.

    This function is used when the traveler is visiting experiences that span broader geographic
    areas (e.g., a country-wide safari or a regional road trip). It accounts for the context of
    where the traveler is coming from, how they enter and exit this region, and any planning constraints.

    Args:
        destination_experiences :  regional or national experience.
        entry_exit_context : Entry and exit point data for the experience.
        previous_departure_info : Context about how the traveler left the previous destination.
        start_day_number : The day number at which this segment begins in the overall itinerary.
        special_considerations : Additional notes or constraints for the model (e.g., time limits).
        llm_client : The LLM client used to make the content generation call.

    Returns:
        dict or None: The structured, day-wise itinerary as a JSON-compatible dict, or None if generation fails.
    """




    try:
        llm_input = {
            "role": "user",
            "parts": [
                {
                    "text": (
                        f"destination_context: {destination_experiences}, "
                        f"destination_entry_exit: {entry_exit_context}, "
                        f"previous_destination_departure_context: {previous_departure_info}, "
                        f"start_day_number: {start_day_number}, "
                        f"special_considerations: {special_considerations}"
                    )
                }
            ]
        }

        response = single_city_plan_build_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=llm_input,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=INTER_DESTINATION_ITINERARY_SYSTEM_INSTRUCTIONS,
            )
        )

        if response.candidates:
            raw_json = response.candidates[0].content.parts[0].text
            return json.loads(raw_json)

    except Exception as e:
        print(f"[LLM Error] Failed to generate inter-destination itinerary: {e}")

    return None



def generate_single_city_itinerary_via_llm(
    ideal_route,
    city_data,
    city_visit_context,
    previous_departure_info,
    start_day_number,
    special_considerations,
):
    """
    Generates a detailed intra-city, day-wise itinerary using an LLM based on routing and contextual data.

    This function constructs a prompt with all necessary context about a city, its optimized visit route,
    surrounding destinations, and entry/exit transitions. The goal is to generate a realistic time-blocked
    travel itinerary using an LLM for that specific city.

    Args:
        ideal_route (list): Ordered list of experiences or POIs as per optimized routing.
        city_data (dict): Complete city data including experiences and metadata.
        city_visit_context (dict): Entry/exit and nearby city context for routing continuity.
        previous_departure_info (dict): Departure metadata from the last visited city (if any).
        start_day_number (int): Day number in the overall trip to start the city itinerary from.
        special_considerations (list): Any constraints or preferences (e.g., 1.5 days max).
        llm_client (object): The LLM client (e.g., Gemini) used to call the model.

    Returns:
        dict or None: A structured city-level itinerary returned by the LLM or None on failure.
    """



    try:
        # Prepare structured input for the model
        llm_input = {
            "role": "user",
            "parts": [
                {
                    "text": (
                        f"ideal_route: {ideal_route}, "
                        f"city_context: {city_data}, "
                        f"city_entry_exit: {city_visit_context}, "
                        f"previous_destination_departure_context: {previous_departure_info}, "
                        f"start_day_number: {start_day_number}, "
                        f"special_considerations: {special_considerations}"
                    )
                }
            ]
        }

        # Call the LLM to generate the itinerary
        response = single_city_plan_build_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=llm_input,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=SINGLE_CITY_ITINERARY_SYSTEM_INSTRUCTIONS
            )
        )

        if response.candidates:
            raw_json_text = response.candidates[0].content.parts[0].text
            return json.loads(raw_json_text)

    except Exception as e:
        print(f"[LLM Error] Failed to generate city itinerary: {e}")

    return None


def update_city_itin_LLM(current_itin, ideal_route, city_with_all_exps, conn_city, depature, start_day_number, updates):
    


    inuuts = {
        'role': 'user',
        'parts': [{'text': f"current_itinerary: {current_itin} , ideal_route: {ideal_route} , city_context: {city_with_all_exps} , city_entry_exit: {conn_city} , previous_destination_departure_context: {depature} , start_day_number: {start_day_number} ,  updates: {updates}"}]
    }

    locations = None
    try:
        preferred_response = update_city_level_itinerary_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=inuuts,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction = UPDATE_CITY_ITINERARY_SYSTEM_INSTRUCTIONS,
            )
        )
        #print(preferred_response)
        aaa = preferred_response.candidates[0].content.parts[0].text if preferred_response.candidates else None
        locations = json.loads(aaa)
    except Exception as e:
        print(f"Error during Gemini API call for location extraction: {e}")

    return locations



def extract_itinerary_and_departure(itinerary_data):
    """
    Parses the LLM-generated itinerary dict and separates day-wise itinerary and departure text.

    """

    departure_text = itinerary_data.pop("departure", None)


    return itinerary_data, departure_text



def get_last_day_number_used(city_plan: dict) -> int:
    """
    Returns the last day number used in a city plan JSON.
    Assumes keys are like 'Day N' with no leading zeros.
    """
    if not city_plan:
        return 0

    day_numbers = []
    for key in city_plan.keys():
        match = re.match(r"Day (\d+)", key)
        if match:
            day_numbers.append(int(match.group(1)))

    return max(day_numbers) if day_numbers else 0




def save_nested_country_itinerary(country_itineraries, country_id, new_segment_itinerary):
    """
    Saves a segment itinerary under the given country ID in a nested structure.

    If the country ID is new, it adds the itinerary directly.
    If the country already exists:
        - If it's not nested, converts the existing itinerary into the first segment.
        - Adds the new itinerary as the next segment in sequence.

    Args:
        country_itineraries (dict): Dictionary storing itineraries by country ID.
        country_id (str): The key representing the country.
        new_segment_itinerary (dict): The new segment itinerary to store.

    Returns:
        dict: Updated dictionary with nested country segment itineraries.
    """
    if country_id not in country_itineraries:
        country_itineraries[country_id] = new_segment_itinerary
    else:
        existing = country_itineraries[country_id]

        # Convert existing flat entry to segment '1' if not already nested
        if not isinstance(existing, dict) or '1' not in existing:
            country_itineraries[country_id] = {
                '1': existing,
                '2': new_segment_itinerary
            }
        else:
            # Append new segment with next incremental index
            segment_index = str(len(existing) + 1)
            country_itineraries[country_id][segment_index] = new_segment_itinerary

    return country_itineraries



def save_nested_city_itinerary(city_itineraries, city_id, new_daywise_itinerary):
    """
    Adds a new daywise itinerary segment for a specific city in a nested format.

    If the city doesn't exist, it initializes the entry.
    If the city already has an itinerary:
        - Converts the existing one into a nested segment ('1') if it's not already nested.
        - Appends the new one as the next segment.

    Args:
        city_itineraries (dict): A dictionary storing daywise itineraries by city ID.
        city_id (str): The key representing the city.
        new_daywise_itinerary (dict): The new itinerary to store for the city.

    Returns:
        dict: Updated dictionary with nested city itinerary segments.
    """
    if city_id not in city_itineraries:
        city_itineraries[city_id] = new_daywise_itinerary
    else:
        existing = city_itineraries[city_id]

        # If the existing value is not nested, convert it to a segment
        if not isinstance(existing, dict) or '1' not in existing:
            city_itineraries[city_id] = {
                '1': existing,
                '2': new_daywise_itinerary
            }
        else:
            # Append new segment
            segment_index = str(len(existing) + 1)
            city_itineraries[city_id][segment_index] = new_daywise_itinerary

    return city_itineraries


from collections import defaultdict
import copy

def merge_itineraries(existing, new):
    """
    Merge new itinerary data into an existing itinerary without overwriting existing time blocks,
    unless the time slot overlaps exactly.
    
    Args:
        existing (dict): The current itinerary.
        new (dict): The model response itinerary to integrate.

    Returns:
        dict: The updated, merged itinerary.
    """
    merged = copy.deepcopy(existing)

    for day, blocks in new.items():
        if day not in merged:
            merged[day] = blocks
        else:
            for time_of_day, slots in blocks.items():
                if time_of_day not in merged[day]:
                    merged[day][time_of_day] = slots
                else:
                    for time_slot, slot_details in slots.items():
                        if time_slot in merged[day][time_of_day]:
                            print(f"Warning: Overwriting existing slot '{time_slot}' on {day} ({time_of_day})")
                        merged[day][time_of_day][time_slot] = slot_details

    return merged

