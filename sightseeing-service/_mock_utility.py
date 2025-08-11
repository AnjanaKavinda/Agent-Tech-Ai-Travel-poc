from pydantic import BaseModel
from typing import Optional, List, Dict, Union, Tuple
import json
# Import Google Gemini SDK
from google.genai import types
import requests
import json
import time




def filter_place_details_with_temp_ids(places):
    """
    Filters a list of place detail dictionaries to only include
    'rating', 'userRatingCount', 'displayName.text', and 'types',
    and assigns a temporary ID to each for tracking.

    Args:
        places (list): List of place detail dictionaries.

    Returns:
        tuple: (filtered list with tempIds, tempId to original mapping)
    """
    filtered = []
    temp_id_map = {}

    for idx, place in enumerate(places):
        temp_id = f"{idx}"
        filtered.append({
            "Id": temp_id,
            "rating": place.get("rating", 0),  # default to 0 if missing
            "userRatingCount": place.get("userRatingCount", 0),  # default to 0
            "displayName": place.get("displayName", {}).get("text", ""),  # default to empty string
            "types": place.get("types", []),  # default to empty list
            "editorialSummary": place.get("editorialSummary", {}).get("text", ""),  # default to empty string
        })
        temp_id_map[temp_id] = place  # Mapping Id to full original

    return filtered, temp_id_map


def enrich_original_places_with_proprietary_data(proprietary_output, temp_id_map):
    """
    Adds 'flag' and 'summary' to original place dicts only if flag is not 'N/A'.

    Args:
        proprietary_output (list): List of [tempId, flag, summary].
        temp_id_map (dict): Mapping from tempId to original place dict.

    Returns:
        list: List of enriched original place dicts.
    """
    enriched = []
    for temp_id, flag, summary in proprietary_output:
        if flag != "valid":
            continue  # Skip if flag is not  "valid"

        original_place = temp_id_map.get(temp_id)
        if original_place:
            original_place["flag"] = flag
            original_place["summary"] = summary
            enriched.append(original_place)

    return enriched


def select_fields(hotels_by_city):
    new_dict = {}

    for city, hotels in hotels_by_city.items():
        filtered_hotels = []
        for hotel in hotels:
            filtered_hotel = {
                "Id": hotel.get("id", ""),
                "Place name": hotel.get("displayName", {}).get("text", ""),
                "Location": hotel.get("formattedAddress", ""),
                "About": hotel.get("summary", "")
            }
            filtered_hotels.append(filtered_hotel)
        new_dict[city] = filtered_hotels

    return new_dict

def assign_simple_ids(places, id_mapping):

    #print(id_mapping)
    #print(f"Assigning simple IDs to {len(places)} places...")
    # Find the next available index to avoid overwriting existing keys
    existing_indices = [int(key[4:]) for key in id_mapping.keys() if key.startswith("exp_") and key[4:].isdigit()]
    start_index = max(existing_indices) + 1 if existing_indices else 0

    #print(f"Starting index for new IDs: {start_index}")
    for place in places:
        original_id = place.get("id")

        new_id = f"exp_{start_index}"
        id_mapping[new_id] = original_id
        start_index += 1

        # Update place ID and name
        place["id"] = new_id

    return places, id_mapping


def get_place_recommendations(traveller_goals, traveller_preferences, exclude_places, preferred_place_types, candidate_places, client):
    """
    Uses Gemini LLM to score and summarize places based on a traveler's profile and one preferred place type.

    Args:
        traveller_profile (dict): Information about the traveler.
        preferred_place_type (str): A single place type the user prefers (e.g. "Museum").
        filtered_places (list): Filtered list of place dicts, each with tempId, rating, displayName, etc.
        client: Gemini client instance.
        types: types module from Gemini SDK (used for config).
        Places: Pydantic schema or equivalent response parser for Gemini output.
        SYSTEM_INSTRUCTION (str): System instruction string for Gemini.

    Returns:
        list: List of [tempId, flag, summary] entries for each place.
    """

    # Define the grounding tool
    grounding_tool = types.Tool(
        google_search=types.GoogleSearch()
    )


    input_payload = {
        "traveller_goals": traveller_goals,
        "traveller_preferences": traveller_preferences,
        "traveller_exclude_places": exclude_places,
        "preferred_place_types": preferred_place_types,
        "candidate_places": candidate_places
    }

    inputs = [{"role": "user", "parts": [{"text": json.dumps(input_payload)}]}]
    #print(input_payload)
    #print()

    #print(inputs)

    #f = input('??')

    system_instruction = """

    You are an expert travel assistant.

You will receive three key pieces of information:

1. traveller_goals: a list of places or activities the traveler plans to visit or do (e.g., "Visit the Lotus Tower in Colombo").
2. traveller_preferences: a list of preferences describing the traveler's likes and dislikes (e.g., "love nature", "avoid touristy places").
3. traveller_exclude_places: a list of place types or features the traveler wants to avoid (e.g., "noice", "large crowds").
4. preferred_place_types : a list of preferred place types (e.g., "Meuseums", "Beaches")
5. candidate_places: a list of candidate places.

For each candidate place, assess its suitability for this traveler based on:

- How well the place aligns with the traveler's core locations and activities.
- Whether the place matches the traveler's preferences.
- Whether the place matches the preferred place types.
- Whether the place contains any excluded features from the exclude_places list.


If the given context about a place is insufficient to determine suitability, use your own knowledge and perform a grounded Google search to make an informed judgment.

Return your response as a list matching this format:
- `tempId` (string): The identifier of the place.
- `flag` (string): One of:
  - `"valid"` if the place aligns well with the traveler's interests and the preferred place type.
  - `"invalid"` if the place is clearly not suitable.
  - `"N/A"` if you cannot determine suitability due to insufficient information, even after considering external sources.
- `summary` (string): A brief summary highlighting the place, tailored to the traveler's interests.

Example output format:
{
  "place_types": [
    ["0", "valid", "Perfect for history lovers and quiet explorers"],
    ["1", "N/A", "Insufficient info to judge suitability"],
    ["2", "invalid", "Too modern and crowded for this traveler's taste"]
  ]
}
"""


    class Places(BaseModel):
        # Each item: [tempId (str), flag (str), summary (str)]
        place_types: List[List[str]]

    #print("111111")
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=Places
            )
        )
        response = json.loads(response.text)["place_types"]
        #print(response)
        #print()
        print("//")

        #parsed = Places(**response)
        #print(parsed)
        return response  # Expecting [[tempId, flag, summary], ...]
    except Exception as e:
        print(f"Gemini error: {e}")
        return []



def google_places_text_search(text_query):
    """
    Perform a Google Places Text Search with the given text_query.
    Returns a list of places with userRatingCount > 1000.
    Handles pagination if nextPageToken is present.
    """
    API_KEY = "AIzaSyB_uIlonCg_vlwFHQXszQb8r_uqK7R711g"

    BASE_URL = "https://places.googleapis.com/v1/places:searchText"
    field_mask = "places.neighborhoodSummary,places.reviewSummary,places.generativeSummary,places.editorialSummary,nextPageToken,places.attributions,places.userRatingCount,places.id,places.name,places.containingPlaces,places.displayName,places.formattedAddress,places.googleMapsUri,places.primaryType,places.primaryTypeDisplayName,places.subDestinations,places.types,places.priceLevel,places.priceRange,places.rating"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": API_KEY,
        "X-Goog-FieldMask": field_mask, # Specify desired fields for the response
    }

    filtered_places = []
    page_token = None
    while True:
        body = {
            "textQuery": text_query,
            "minRating": 4.0,
            "pageSize": 20,
            "openNow": True,
            "pageToken": page_token
        }
        #print(f"Sending request body:\n{json.dumps(body, indent=2)}")
        try:
            response = requests.post(BASE_URL, headers=headers, data=json.dumps(body))
            response.raise_for_status()
            search_results = response.json()
            if search_results and "places" in search_results:
                for place in search_results["places"]:

                    ## NOTE DO NOT CHANGE THE PLACE SKIPPING ORDER

                    
                    # # thos are random places to take photos or expereince env , local life culture....etc. not a majoe thing or place. usually low number of ratings. maybe alowing recommnd LLM to decide this isntead of skipping here would be a good option
                    if (place["primaryTypeDisplayName"]["text"] == "Tourist Attraction" and place["primaryType"] == "tourist_attraction") and (("editorialSummary" not in place) and (int(place.get("userRatingCount", 0)) < 1000)) : # if editorialSummary is there , we dont care the num of rating counts. othesie we do
                        continue

                    # relying on user rating count is faield attempt. as there are major destinations . palces with low user ratings counts ( 1000 <)
                    # if int(place.get("userRatingCount", 0)) < 1000: 
                    #   continue

                    # this is a sub place under a main place. since we use the main palce , skip this
                    if "containingPlaces" in place:
                        continue

                    filtered_places.append(place)
            page_token = search_results.get("nextPageToken")
            if not page_token:
                break
        except requests.exceptions.HTTPError as err:
            print(f"HTTP error occurred: {err}")
            print(f"Response content: {response.text}")
            break
        except requests.exceptions.RequestException as err:
            print(f"An error occurred: {err}")
            break
        except json.JSONDecodeError:
            print(f"Failed to decode JSON response: {response.text}")
            break
    
    print()
    print(f" there are {text_query} total {len(filtered_places)} and only keep first two")
    filtered_places = filtered_places[:2] # this is a temp thing. remember to remove !!!
    return filtered_places


def fill_placeholders(templates: List[str], keywords: List[str]) -> List[str]:
    """
    Replace 'activity' in each template in templates with each keyword in keywords, returning all combinations.
    Args:
        templates: List of string templates containing the word 'activity'.
        keywords: List of words to insert into the templates.
    Returns:
        List of strings with activity filled.
    """
    filled_templates = []
    for template in templates:
        for keyword in keywords:
            filled = template.replace("activity", keyword)
            filled_templates.append(filled)
    return filled_templates


def normalize_travel_preferences(location, preferred: str, avoided: str, client) -> tuple:
    """
    Normalizes positive and negative travel preferences for a given location using Gemini 1.5 Flash.
    Args:
        location: location string (e.g., "Paris, France").
        preferred: String of user preferred travel attributes.
        avoided: String of user avoided travel attributes.
        client: Gemini client instance.
    Returns:
        Tuple of (preferred_attributes: List[str], avoided_attributes: List[str])
    """
    class AttributesPreference(BaseModel):
        response_list: List[str]


    preferred_instruction = """Convert user's travel preferences into canonical attributes.

    Rules:
    1. Map phrases to the closest canonical attribute (e.g., 'tall places' → 'elevated viewpoints')
    2. Ignore emotional or vague words ('love', 'like', etc.)
    3. Assume all preferences refer to the provided location *unless* a different location is explicitly mentioned in the preference
    4. If a preference clearly refers to a different location than the provided one, ignore that preference

    Examples:
    - Location: Kyoto, Japan
    Preferences: interested in old temples and quiet places, love to see museums in New York, looking for romantic scenic spots
    → ['historical architecture', 'quiet areas', 'romantic views']

    - Location: Paris, France
    Preferences: want to see art in Paris and hike in Peru
    → ['art museums']

    The final response should be a list of canonical attributes only.
    """

    input_payload = {
        "location": location,
        "preferences": preferred,}

    inputs = [{"role": "user", "parts": [{"text": json.dumps(input_payload)}]}]

    preferred_response = None
    try:
        preferred_response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=preferred_instruction,
                response_mime_type="application/json",
                response_schema=AttributesPreference
            )
        )
    except Exception as e:
        print(f"Error during Gemini API call for preferred preferences: {e}")

    # System instruction for avoided attributes    
    avoided_instruction = """Convert avoidance travel preferences into canonical attributes.

    Rules:
    1. Generalize specifics (e.g., 'nightclubs' → 'nightlife')
    2. Use negation form where applicable ('noisy' → 'loud environments')
    3. Assume all preferences apply to the provided location unless another location is explicitly mentioned
    4. If a preference clearly refers to a different location than the provided one, ignore that preference

    Examples:
    - Location: Kyoto, Japan
    Preferences: avoid parties, hate busy places, dislike winter festivals in Canada
    → ['nightlife', 'crowded spaces']

    - Location: Rome, Italy
    Preferences: not into hiking, want to avoid museums in London
    → ['hiking']

    The final response should be a list of the canonical avoidance attributes, relevant to the provided location.
    """    
    avoided_response = None

    input_payload = {
        "location": location,
        "preferences": avoided,}

    inputs = [{"role": "user", "parts": [{"text": json.dumps(input_payload)}]}]


    try:
        avoided_response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=avoided_instruction,
                response_mime_type="application/json",
                response_schema=AttributesPreference
            )
        )
    except Exception as e:
        print(f"Error during Gemini API call for avoided preferences: {e}")

    preferred_attributes = []
    avoided_attributes = []
    if preferred_response and preferred_response.text:
        try:
            parsed_preferred = json.loads(preferred_response.text)
            if isinstance(parsed_preferred, dict) and "response_list" in parsed_preferred:
                preferred_attributes = parsed_preferred["response_list"]
            else:
                print(f"Unexpected JSON structure for preferred preferences: {preferred_response.text}")
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON for preferred preferences: {e}")
            print(f"Raw preferred response text: {preferred_response.text}")
    elif preferred_response:
        print("Warning: preferred_response.text is empty for preferred preferences.")

    if avoided_response and avoided_response.text:
        try:
            parsed_avoided = json.loads(avoided_response.text)
            if isinstance(parsed_avoided, dict) and "response_list" in parsed_avoided:
                avoided_attributes = parsed_avoided["response_list"]
            else:
                print(f"Unexpected JSON structure for avoided preferences: {avoided_response.text}")
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON for avoided preferences: {e}")
            print(f"Raw avoided response text: {avoided_response.text}")
    elif avoided_response:
        print("Warning: avoided_response.text is empty for avoided preferences.")

    return preferred_attributes, avoided_attributes


def extract_standardized_locations(sentences: List[str], client) -> List[str]:
    """
    Extracts standardized location strings from sentences using Gemini.
    Args:
        sentences: List of sentences describing travel activities or locations.
        client: Gemini client instance.
    Returns:
        List of standardized location strings.
    """
    class Locations(BaseModel):
        response_list: List[str]

    system_instruction = """
        You are an information extraction assistant. Your task is to analyze sentences that describe travel activities or locations. From each sentence, extract the city, region (if any), and country, and then rephrase the sentence in the following standardized format:\n\n        activity in <city>, <country>\n\n        - Replace the specific action or attraction in the original sentence with the word 'activity'.\n        - If a region or province is mentioned between the city and the country, treat it as the city only if it is the primary location mentioned.\n        - Prioritize the city that directly precedes the country in the sentence.\n        - Keep the country name exactly as stated.\n        - Return a list of simplified strings, one for each input sentence, using the format above.\n\n        Example Input:\n        - 'Visit the Lotus Tower in colombo in sri lanka'\n        - 'Explore temples in anuradhapura in sri lanka'\n        - 'Go hiking in knuckles mountain range in Kandy in sri lanka'\n\n        Example Output:\n        - 'activity in Colombo, Sri Lanka'\n        - 'activity in Anuradhapura, Sri Lanka'\n        - 'activity in Kandy, Sri Lanka'\n        """
    response = None
    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=sentences,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=Locations
            )
        )
    except Exception as e:
        print(f"Error during Gemini API call for location extraction: {e}")

    locations = []
    if response and response.text:
        try:
            parsed = json.loads(response.text)
            if isinstance(parsed, dict) and "response_list" in parsed:
                locations = parsed["response_list"]
            else:
                print(f"Unexpected JSON structure for locations: {response.text}")
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON for locations: {e}")
            print(f"Raw response text: {response.text}")
    elif response:
        print("Warning: response.text is empty for locations.")
    return locations




def split_place_dict_by_ids(place_dict, include_ids=None, exclude_ids=None):
    """
    Splits place_dict into two dicts:
    - One with places in include_ids (excluding any also in exclude_ids)
    - One with places in exclude_ids

    Parameters:
        place_dict (dict): Original city -> list of place dicts.
        include_ids (set or list or None): Place IDs to include. If None, include all.
        exclude_ids (set or list or None): Place IDs to exclude. If None, exclude none.

    Returns:
        tuple:
            - include_dict (dict): Places included by include_ids and not in exclude_ids.
            - exclude_dict (dict): Places excluded by exclude_ids.
    """
    include_ids = set(include_ids) if include_ids else None
    exclude_ids = set(exclude_ids) if exclude_ids else set()

    include_dict = {}
    exclude_dict = {}

    for city, places in place_dict.items():
        for place in places:
            place_id = str(place.get("id"))

            # Check exclusion first
            if place_id in exclude_ids:
                if city not in exclude_dict:
                    exclude_dict[city] = []
                exclude_dict[city].append(place)
                continue

            # Then check inclusion
            if include_ids is None or place_id in include_ids:
                if city not in include_dict:
                    include_dict[city] = []
                include_dict[city].append(place)

    return include_dict, exclude_dict


def remove_places_from_dict(main_dict, exclude_dict):
    """
    Removes places from main_dict if their 'name' matches any in exclude_dict,
    regardless of 'id'.

    Parameters:
        main_dict (dict): Original city -> list of place dicts.
        exclude_dict (dict): City -> list of places to remove (must include 'name').

    Returns:
        dict: Cleaned version of main_dict with matching names removed.
    """
    from copy import deepcopy

    cleaned_dict = deepcopy(main_dict)

    for city, excluded_items in exclude_dict.items():
        if city not in cleaned_dict:
            continue

        exclude_names = {item["name"] for item in excluded_items}

        new_places = [
            place for place in cleaned_dict[city]
            if place["name"] not in exclude_names
        ]

        if new_places:
            cleaned_dict[city] = new_places
        else:
            del cleaned_dict[city]

    return cleaned_dict


def merge_place_dicts(main_dict, include_dict):
    """
    Merges include_dict into main_dict based on unique place 'name'.
    If a place with the same name already exists under a city, it is skipped.

    Parameters:
        main_dict (dict): The base dictionary to merge into.
        include_dict (dict): The new data to merge.

    Returns:
        dict: The updated main_dict with new places added (avoiding duplicates by name).
    """
    for city, new_items in include_dict.items():
        if city in main_dict:
            existing_names = {place["name"] for place in main_dict[city]}

            for item in new_items:
                if item["name"] in existing_names:
                    continue  # Skip duplicate by name
                main_dict[city].append(item)
        else:
            main_dict[city] = new_items

    return main_dict


# Define output schema for validation
class PlaceTypes(BaseModel):
    place_types: List[str]

def get_place_types_from_preferences(
    goals: List[str],
    preferred_attributes: List[str],
    avoided_attributes: List[str],
    client
) -> List[str]:
    """
    Calls Gemini LLM to determine relevant Google Maps place types based on user input.
    Args:
        goals: List of travel goals
        preferred_attributes: List of preferred attributes
        avoided_attributes: List of avoided attributes
        client: Gemini client instance
    Returns:
        A list of recommended Google Maps place types
    """
    
    
    
    sys = f"""
    Step-by-Step Reasoning Process (Applicable to Any Traveler Profile):

    1 Analyze Core Locations Visited:

    Identify the common themes or types of places mentioned in the traveler's past visits (e.g., natural landmark, tall structure, historical/religious site, hiking area).

    Goal: Understand what categories of places the traveler actively seeks out.

    2 Analyze User Preferences:

    List the explicit likes (e.g., nature, tall places, old buildings, quiet).

    Goal: Identify positive attributes the traveler values in a destination.

    3 Analyze Exclusions:

    List the explicit dislikes or things to avoid (e.g., nightclubs, large crowds, loud places).

    Goal: Identify negative attributes or environments the traveler wants to steer clear of.

    4 Map Preferences to Place Types:

    For each preference ("love nature", "interested in tall places", etc.), brainstorm broad categories of places that inherently or commonly embody that attribute.

    Goal: Translate abstract preferences into concrete, generic place categories.

    5 Refine Based on Exclusions:

    Review the generic place categories identified in Step 4.

    Eliminate or modify any categories that inherently conflict with the exclusions (e.g., avoid categories typically associated with large crowds or loud noise).

    Goal: Ensure recommended categories align with both likes and dislikes.

    6 Cross-Reference with Core Locations:
    

    Combine the prioritized, validated categories from Step 6 into a concise list of broad place types.

    Ensure the recommendations are generic enough to exist in many locations worldwide, avoiding specific names or overly narrow definitions.

    Goal: Produce a final list of universally applicable place types matching the profile.

    """

        
    user_input = {
        "goals": goals,
        "seekable_attributes": preferred_attributes,
        "excluded_attributes": avoided_attributes
    }
    inputs = [{"role": "user", "parts": [{"text": json.dumps(user_input)}]}]
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=sys,
                response_mime_type="application/json",
                response_schema=PlaceTypes
            )
        )
        place_type_list = json.loads(response.text)
        parsed = PlaceTypes(**place_type_list)
        return parsed.place_types
    except Exception as e:
        print(f"Gemini error: {e}")
        return []

def llm_find_locations_to_remove(locations, core_locations_description, client):
    """
    Uses LLM to determine which locations in locations are NOT present in core_locations_description.
    Returns a list of locations to remove.
    """

    sys_ins=""" System Instruction:

    You are an intelligent assistant that filters out locations not mentioned or covered in a given list of core location descriptions.

    Given:
    1. A list called core_locations_description that contains general descriptions of areas or types of locations (e.g., "Historical sites in Polonnaruwa").
    2. A list called locations that contains specific place names, typically in the format "City,Country".

    Your task:
    Return a list of all entries from locations that do not match or are not covered by any of the descriptions in core_locations_description.

    Matching logic:
    - A location (e.g., "Anuradhapura, Srilanka") is considered covered by a core description if the main place name (e.g., "Anuradhapura") appears in any core description.
    - Matching should be case-insensitive and ignore minor formatting differences like extra spaces.
    - Return a list of only the unmatched locations.

    Example:

    Input:
    core_locations_description = [
    'Historical sites in Polonnaruwa',
    'Historical sites in Anuradhapura'
    ]

    locations = [
    "Paris,France",
    "Colombo,Srilanka",
    "Anuradhapura,Srilanka",
    "Polonnaruwa, Srilanka"
    ]

    Output:
    [
    "Paris,France",
    "Colombo,Srilanka"
    ]
    """

    class MissingLoc(BaseModel):
        location: List[str]

    input_payload = {
        "locations": locations,
        "core_locations_description": core_locations_description}

    inputs = [{"role": "user", "parts": [{"text": json.dumps(input_payload)}]}]

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=inputs,
        config=types.GenerateContentConfig(
            system_instruction=sys_ins,
            response_mime_type="application/json",
            response_schema=MissingLoc
        )
    )
    
    response = json.loads(response.text)["location"]

    return response


def llm_should_call_place_api(locations, reason, client):
    """
    Uses LLM to analyze the reason and decide if a new Google Place API call is needed.
    """

    sys_ins = """
    System Instruction for LLM

    You are an intelligent location preference analyzer.

    Your task is to examine a list of user reasons and a list of locations, and determine for each location whether the system should recommend:

    - "NEW": A new set of places in that location because the user has updated their preferences or seeks more detailed/localized experiences beyond previously covered ones.
    - "N/A": No recommendation is appropriate for this location, either because no relevant reason was provided or because the user is merely dissatisfied without preference changes.

    Input
    - reasons: A list of natural language statements explaining why the user is requesting something for one or more locations. These may include references to preference changes, dissatisfaction, requests for deeper exploration, etc.  
    - locations: A list of strings, each formatted as "City,Country", where a recommendation is expected.

    Output Format

    Respond with a dictionary, where each key is a location from the input locations, and the corresponding value is either:

    - "NEW"
    - "N/A"

    Example:

    {
    "Paris,France": "NEW",
    "Newyork,USA": "N/A",
    "Berlin,Germany": "N/A"
    }

    Logic to Follow

    1. If a reason mentions that the user:
    - Wants new types of experiences, deeper exploration, or localized discovery in a city,
    - Has changed or refined their preferences for that localized/city,

    Then mark that location as:
    "NEW"

    2. For all other cases—including:
    - Disliking or wanting to avoid a previously recommended place without updating preferences,
    - No explicit or implicit mention of the location at all,

    Then mark that location as:
    "N/A"

    Notes

    - Some reasons may reference multiple locations.
    - A reason can be long, vague, or nuanced—focus on identifying intent related to each location.
    - Be strict: Only label as "NEW" if there is clear evidence of preference evolution or desire for novel/localized experiences.
    """

    class LocationActionMap(BaseModel):
        mapp: Dict[str, str]
        
    input_payload = {
        "locations": locations,
        "reasons": reason}

    inputs = [{"role": "user", "parts": [{"text": json.dumps(input_payload)}]}]

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=inputs,
        config=types.GenerateContentConfig(
            system_instruction=sys_ins,
            response_mime_type="application/json",
        )
    )
    #print(response)
    response = json.loads(response.text)
    return response



