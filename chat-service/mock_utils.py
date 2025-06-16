import httpx
import logging
import asyncio
from typing import *
import requests

logger = logging.getLogger(__name__)

class InternalHttpClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 10.0,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
    ):
        self.client = httpx.AsyncClient(base_url=base_url, timeout=timeout)
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor

    async def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        attempt = 0

        while attempt <= self.max_retries:
            try:
                if method == "GET":
                    response = await self.client.get(path, params=params, headers=headers)
                elif method == "POST":
                    response = await self.client.post(path, json=json, headers=headers)
                elif method == "PUT":
                    response = await self.client.put(path, json=json, headers=headers)
                else:
                    raise ValueError(f"Unsupported HTTP method: {method}")

                response.raise_for_status()
                return response.json()

            except httpx.HTTPStatusError as e:
                status = e.response.status_code
                text = e.response.text
                logger.error(f"HTTP {method} error {status} for {path}: {text}")

                if status in {429} or 500 <= status < 600:
                    if attempt < self.max_retries:
                        delay = self.backoff_factor * (2 ** attempt)
                        logger.info(f"Retrying {method} {path} in {delay:.1f}s (attempt {attempt + 1})")
                        await asyncio.sleep(delay)
                        attempt += 1
                        continue
                raise

            except httpx.RequestError as e:
                logger.error(f"Request error on {method} {path}: {e}")
                if attempt < self.max_retries:
                    delay = self.backoff_factor * (2 ** attempt)
                    logger.info(f"Retrying {method} {path} in {delay:.1f}s (attempt {attempt + 1})")
                    await asyncio.sleep(delay)
                    attempt += 1
                    continue
                raise

            except Exception as e:
                logger.error(f"Unexpected error on {method} {path}: {e}")
                raise

        raise Exception(f"Max retries exceeded for {method} {path}")

    async def get(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        return await self._request("GET", path, params=params, headers=headers)

    async def post(
        self,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        return await self._request("POST", path, json=json, headers=headers)

    async def put(
        self,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        return await self._request("PUT", path, json=json, headers=headers)

    async def close(self):
        await self.client.aclose()


URL = "http://0.0.0.0:8005/plan/generate"



def detailed_experiences_tool(
    core_locations_description: List[str],
    user_preferences_description: List[str],
    exclude_places: Optional[List[str]] = None,
    exclude_ids: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Retrieves personalized, detailed local experiences near the user's main travel goals (Core Experiences),
    based on the user's stated preferences and feedback. These experiences are more granular, authentic, or 
    niche — designed to enrich the trip with local charm beyond the main tourist activities. This tool is 
    intended to be called **after the core itinerary is established**, or whenever the user asks for 
    "something more local", "hidden gems", "off-the-beaten-path things", or activities that go beyond 
    mainstream suggestions.

    Recommended usage:
    - The user has already defined one or more Core Experiences or destinations.
    - The user expresses interest in more **local, immersive, cultural, or specific** activities.
    - The agent needs to enrich the plan with hyper-personalized ideas (e.g., cooking classes, back-alley bars, workshops, local art tours).

    Args:
        core_locations_description: A list of natural language strings describing the user's key travel destinations and main goals.
            Example: ["Visit the Eiffel Tower in Paris", "Explore temples in Kyoto", "Go hiking in Cinque Terre"]

        user_preferences_description: A list of natural language strings describing the user's interests, style, or constraints.
            Example: ["interested in food and design", "wants slow travel", "avoid touristy places", "likes quiet areas"]

        exclude_places: An optional list of keywords or experience types or places the user wants to avoid.
            Example: ["nightclubs", "large crowds", "overpriced museums"]

        exclude_ids: An optional list of unique detailed experience IDs that have already been shown to the user and user explicitly rejected. 
        This helps in situations when the user wants to avoid seeing the same suggestions again or requests to exclude certain types of experiences or requsts changes to previously shown detailed experiences.
            Example: ["xp_4532", "xp_8811"]

    Returns:
        A dictionary with:
            - status: "success" or "error".
            - results_summary: A dictionary summarizing the Detailed Experiences,
                            grouped by location. Keys are "City in Country" strings,
                            and values are lists of natural language strings, each describing a detailed experience.
                            If no results are found, this dictionary will be empty.
                            Example:
                            {
                                "Paris in France": [
                                    "XP-101: Parisian Macaron Baking Class: Learn to bake authentic French macarons from a local chef in Le Marais. Duration: 2.5 hours. Price: €95.",
                                ],
                                "Tokyo in Japan": [
                                    "XP-201: Traditional Tea Ceremony in Gion: Experience an authentic tea ceremony with a geiko. Perfect for 'cultural' and 'quiet areas'. Duration: 1 hour. Price: ¥5000.",
                                ]
                            }
    """


    print("\nDEBUG: find_detailed_experiences invoked!")
    print(f"  Core Locations: {core_locations_description}")
    print(f"  Preferences: {user_preferences_description}")
    print(f"  Exclude Titles/Types: {exclude_places}")
    print(f"  Exclude Experience IDs: {exclude_ids}")


    if exclude_ids is None:
        exclude_ids = []
    if exclude_places is None:
        exclude_places = []


    try:
        params = {
            "user_id": '123',
            "tool_to_invoke": 'detailed_experiences_tool', 
            "field_1": {"core_locations_description": core_locations_description},
            "field_2": {"user_preferences_description": user_preferences_description},
            "field_3": {"exclude_places": exclude_places},
            "field_4": {"exclude_ids": exclude_ids},
        }

        #print(f"DEBUG: Sending request to microservice with params: {params}")
        response = requests.post(URL, json=params)
        response.raise_for_status()
        microservice_data = response.json()
        #print(f"DEBUG: Microservice response: {microservice_data}")
        #print(f"DEBUG: Microservice response type: {type(microservice_data)}")
        raw_results = microservice_data.get("raw_response")
        summry = microservice_data["summarized_response"]["description"]
        print(f"DEBUG: Summarized response: {summry}")
        return {
            "status": "success",
            "message": "Detailed experience suggestions retrieved successfully.",
            "suggestions": summry,
        }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to retrieve detailed experiences: {str(e)}"
        }


def accommodations_tool(
    stay_locations_description: List[str],
    user_preferences_description: List[str],
    exclude_hotels: Optional[List[str]] = None,
    exclude_hotels_by_id: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Recommends hotels and other accommodations near the user's planned destinations or key experiences,
    using natural language descriptions and personal preferences. This tool helps the agent provide
    relevant places to stay, even if dates are not yet finalized.

    The chat agent should call this function when:
    - The user mentions wanting a place to stay, hotel suggestions, or accommodations.
    - The user has described cities, landmarks, or neighborhoods they'd like to stay near.
    - The user has preferences like hotel chains, price, amenities, or ambiance.
    - The agent is enriching the trip plan with personalized lodging.
    - The user asks about hotels near Core or Detailed Experiences.

    Args:
        stay_locations_description: A list of natural language strings describing where the user wants to stay. Most of the time these will be cities, landmarks, or neighborhoods along with dates or duration.
            Example:
            ["hotel near Eiffel Tower", "stay close to Shibuya", "around Piazza Navona in Rome", "in Kyoto for 3 nights"]

        user_preferences_description: A list of natural language strings describing the user's hotel preferences.
            Example:
            ["prefer Hilton or Marriott", "need gym and strong WiFi", "budget $200/night", "no hostels", "must be quiet"]

        exclude_hotels: An Optional list of keywords or hotel types or names the user wants to avoid.
            Example: ["Hotel Roma", "Budget Inn Kyoto"]

        exclude_hotels_by_id: Optional list of hotel IDs previously shown to the user and rejected by the user. This helps in situations when the user wants to avoid seeing the same suggestions again or requests changes to previously shown hotels.
            Example: ["hotel_112", "hotel_989"]

    Returns:
        A dictionary with:
            - status: "success" or "error".
            - results_summary: A dictionary summarizing the recommended accommodations,
                            grouped by location. Keys are "City in Country" strings,
                            and values are lists of natural language strings, each describing a recommended hotel.
                            If no results are found, this dictionary will be empty.
                            Example:
                            {
                                "Paris in France": [
                                    "Grand Paris Hotel: A 5-star hotel near the Eiffel Tower with a gym and pool. Roughly $450/night.",
                                    "Riverside Boutique: Quiet 3-star option by the Seine, strong WiFi. Around $220/night."
                                ],
                                "Tokyo in Japan": [
                                    "Sakura Inn Shibuya: Modern hotel close to Shibuya Crossing, known for friendly staff. Approx. $180/night."
                                ]
                            }
    """
    print("\nDEBUG: find_accommodations invoked!")
    print(f"  Stay Locations: {stay_locations_description}")
    print(f"  Preferences: {user_preferences_description}")
    print(f"  Exclude Titles/Types: {exclude_hotels}")
    print(f"  Exclude by ID: {exclude_hotels_by_id}")


    if exclude_hotels is None:
        exclude_hotels = []
    if exclude_hotels_by_id is None:
        exclude_hotels_by_id = []

    params = {
        "user_id": '123',
        "tool_to_invoke": 'accommodations_tool', 
        "field_1": {"stay_locations_description": stay_locations_description},
        "field_2": {"user_preferences_description": user_preferences_description},
        "field_3": {"exclude_hotels": exclude_hotels},
        "field_4": {"exclude_hotels_by_id": exclude_hotels_by_id},
    }
    try:
        #print(f"DEBUG: Sending request to microservice with params: {params}")
        response = requests.post(URL, json=params)
        response.raise_for_status()
        microservice_data = response.json()
        #print(f"DEBUG: Microservice response: {microservice_data}")
        #print(f"DEBUG: Microservice response type: {type(microservice_data)}")
        raw_results = microservice_data.get("raw_response")
        summry = microservice_data["summarized_response"]["description"]
        print(f"DEBUG: Summarized response: {summry}")
        return {
            "status": "success",
            "message": "Accommodation suggestions retrieved successfully.",
            "suggestions": summry,
        }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to retrieve Accommodation suggestions: {str(e)}"
        }
    

def dining_tool(
    dining_location_description: List[str],
    user_preferences_description: List[str],
    exclude_restaurants: Optional[List[str]] = None,
    exclude_restaurants_by_id: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Recommends restaurants, cafes, or other dining establishments based on the user's location context
    and preferences. This tool helps the chat agent enrich travel plans with relevant and personalized
    dining options.

    The chat agent should call this function when:
    - The user asks for restaurants, local food recommendations, cafes, or places to eat.
    - The user mentions specific cities, landmarks, neighborhoods, or experiences they want to eat near.
    - The user specifies cuisine types, dietary needs, budget, or ambiance preferences.
    - The user wants to explore local food experiences or dine near other activities.
    - The user is looking for breakfast, lunch, dinner, or snack options during specific parts of the trip.

    Args:
        dining_location_description: A list of natural language strings describing where the user wants to eat. These could include city areas, landmarks, or events, optionally with times or meal types.
            Example:
            ["restaurants near the Colosseum", "dinner in Shinjuku", "cafes by the beach in Barcelona", "breakfast near Louvre Museum"]

        user_preferences_description: A list of natural language strings describing the user's food and restaurant preferences.
            Example:
            ["prefer vegan or vegetarian options", "love seafood", "budget under $30 per meal", "quiet atmosphere", "gluten-free friendly"]

        exclude_restaurants: Optional list keywords or restaurant names or types the user wants to avoid.
            Example: ["McDonald's", "chain restaurants", "spicy food"]

        exclude_restaurants_by_id: Optional list of restaurant IDs previously shown to the user and rejected by the user. This helps in situations when user provides feedback on previously shown dining options and requests changes or wants to avoid seeing the same suggestions again.
            Example: ["rest_301", "rest_788"]

    Returns:
        A dictionary with:
            - status: "success" or "error".
            - results_summary: A dictionary summarizing recommended dining options,
                            grouped by location. Keys are "City in Country" strings,
                            and values are lists of natural language descriptions of recommended places.
                            Example:
                            {
                                "Rome in Italy": [
                                    "Trattoria da Enzo: Cozy, authentic Roman cuisine near the Colosseum. Great for dinner. ~$25 per person.",
                                    "Green Bites: Modern vegan bistro in Trastevere, peaceful vibe. Around $18 per meal."
                                ],
                                "Tokyo in Japan": [
                                    "Uogashi Sushi Shinjuku: Highly rated local sushi bar, counter seating. Lunch specials from $15.",
                                    "T's TanTan Tokyo Station: Famous vegan ramen spot in a train station food court. ~$12 per bowl."
                                ]
                            }
    """
    print("\nDEBUG: dining_tool invoked!")
    print(f"  Dining Locations: {dining_location_description}")
    print(f"  Preferences: {user_preferences_description}")
    print(f"  Exclude Titles/Types: {exclude_restaurants}")
    print(f"  Exclude by ID: {exclude_restaurants_by_id}")

    if exclude_restaurants is None:
        exclude_restaurants = []
    if exclude_restaurants_by_id is None:
        exclude_restaurants_by_id = []

    params = {
        "user_id": '123',
        "tool_to_invoke": 'dining_tool', 
        "field_1": {"dining_location_description": dining_location_description},
        "field_2": {"user_preferences_description": user_preferences_description},
        "field_3": {"exclude_restaurants": exclude_restaurants},
        "field_4": {"exclude_restaurants_by_id": exclude_restaurants_by_id},
    }
    try:
        response = requests.post(URL, json=params)
        response.raise_for_status()
        microservice_data = response.json()
        raw_results = microservice_data.get("raw_response")
        summary = microservice_data["summarized_response"]["description"]
        print(f"DEBUG: Summarized response: {summary}")
        return {
            "status": "success",
            "message": "Dining suggestions retrieved successfully.",
            "suggestions": summary,
        }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to retrieve dining suggestions: {str(e)}"
        }

