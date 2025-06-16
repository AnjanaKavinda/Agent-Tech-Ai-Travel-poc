from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field, ConfigDict
import os
import logging
from typing import List, Dict, Any, Literal, Optional, Union
from datetime import date, datetime, timedelta
import re
from typing import Annotated, List, Optional
api_key = 'AIzaSyD_0R3Auj3KVnhHX7gaxv8bfh2QGmHK_iQ'
import requests
from utissl import InternalHttpClient
import asyncio
from typing import Annotated, List, Optional
from pydantic import BaseModel, Field
from langchain.globals import set_debug, set_verbose
import time
import asyncio
#set_verbose(True)
#set_debug(True)
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.tools import tool
from langgraph.graph import MessagesState
from langchain_core.messages import BaseMessage
from langgraph.prebuilt import create_react_agent
import json
from langchain.globals import set_debug, set_verbose
import os

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI()



class SingleAgentResponse(BaseModel):
    """
    Represents a response from a single agent, including raw and summarized output.
    """
    user_id: str
    raw_response: Any
    summarized_response: Any

class DaywiseTravelPlanResponse(BaseModel):
    """
    pass    """
    user_id: str


class InternetSearchInput(BaseModel):
    query: str


@tool("internet_search_tool", args_schema=InternetSearchInput)
def internet_search_tool(query: str):
    """
    Search for general information on Interent.
    """

    print(f"[InternetSearchAgent] {query}")

    return f"Top attractions in the city include Central Park, Times Square, and the Empire State Building."



class RestaurantsAgentInput(BaseModel):
    """
    Represents the input schema for the 'restaurants_tool',
    used to find dining and restaurant recommendations.
    """
    user_id: str
    dine_locations_description: List[str]
    user_preferences_description: List[str]
    exclude_restaurants: Optional[List[str]] = None
    exclude_restaurants_by_id: Optional[List[str]] = None


@tool("restaurants_tool", args_schema=RestaurantsAgentInput)
def restaurants_tool(
    user_id: str,
    dine_locations_description: List[str],
    user_preferences_description: List[str],
    exclude_restaurants: Optional[List[str]] = None,
    exclude_restaurants_by_id: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Recommends restaurants and dining places near the user's planned destinations or experience locations,
    using natural language descriptions and personal preferences.

    Args:
        user_id: The ID of the user for whom restaurant recommendations are being retrieved.
        dine_locations_description: A list of natural language strings describing where the user wants to eat.
            Example:
            ["restaurants near Times Square", "lunch in Shinjuku", "dinner by the Colosseum", "in downtown Lisbon"]

        user_preferences_description: A list of natural language strings describing the user’s dining preferences.
            Example:
            ["prefer vegan options", "need late-night dining", "budget $30 per meal", "no seafood", "want romantic vibe"]

        exclude_restaurants: Optional list of restaurants to avoid.
            Example: ["Joe's Diner", "Big Fish Grill"]

        exclude_restaurants_by_id: Optional list of restaurant IDs already rejected or shown before.
            Example: ["rest_114", "rest_309"]
    
    Returns:
        Dict[str, Any]: A dictionary containing the status, user ID, and recommended restaurants per location.
            Example: {"status": "success", "user_id": "231", "restaurants": {'New York': ['Vegan Garden...'], 'Tokyo': ['Midnight Ramen...']}}
    """



    request_payload = {
        "user_id": user_id,
        "dining_locations_description": dine_locations_description,
        "user_preferences_description": user_preferences_description,
    }
    if exclude_restaurants:
        request_payload["exclude_restaurants"] = exclude_restaurants
    if exclude_restaurants_by_id:
        request_payload["exclude_restaurants_by_id"] = exclude_restaurants_by_id

    restaurant_client_response = requests.post(
        "http://localhost:8010/plan/restaurant", json=request_payload
    )
    restaurant_client_response = restaurant_client_response.json()

    return {
        "status": "success",
        "restaurants": restaurant_client_response
    }




class AccommodationsAgentInput(BaseModel):
    """
    Represents the input schema for the 'accommodations_agent' tool,
    used to find hotel and accommodation recommendations.
    """
    user_id: str
    stay_locations_description: List[str]
    user_preferences_description: List[str]
    exclude_hotels: Optional[List[str]]
    exclude_hotels_by_id: Optional[List[str]]


@tool("accommodations_tool", args_schema=AccommodationsAgentInput)
def accommodations_tool(
    user_id: str,
    stay_locations_description: List[str],
    user_preferences_description: List[str],
    exclude_hotels: Optional[List[str]] = None,
    exclude_hotels_by_id: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Recommends hotels and other accommodations near the user's planned destinations or key experiences,
    using natural language descriptions and personal preferences.
    
    Args:
        user_id: The ID of the user for whom accommodation recommendations are being retrieved.
        stay_locations_description: A list of natural language strings describing where the user wants to stay.
            Example:
            ["want a hotel near Eiffel Tower", "stay close to Shibuya", "around Piazza Navona in Rome", "in Kyoto for 3 nights"]

        user_preferences_description: A list of natural language strings describing the user’s hotel preferences.
            Example:
            ["prefer Hilton or Marriott", "need gym and strong WiFi", "budget $200/night", "no hostels", "must be quiet"]

        exclude_hotels: Optional list of hotels to avoid.
            Example: ["Hotel Roma", "Budget Inn Kyoto"]

        exclude_hotels_by_id: Optional list of hotel IDs already rejected or previously shown.
            Example: ["hotel_112", "hotel_989"]
    
    Returns:
        Dict[str, Any]: A dictionary containing the status, user ID, and a dictionary of recommended accommodations.
             The 'accommodations' key maps destinations (e.g., 'Paris, France') to a list of
             hotel descriptions in that location.
             Example: {"status": "success", "user_id": "231", "accommodations": {'Paris, France': ['Hilton Paris...'], 'Tokyo, Japan': ['JW Marriott...']}}
    """
    request_payload = {
        "user_id": user_id,
        "stay_locations_description": stay_locations_description,
        "user_preferences_description": user_preferences_description,
    }
    if exclude_hotels:
        request_payload["exclude_accommodations"] = exclude_hotels
    if exclude_hotels_by_id:
        request_payload["exclude_accommodations_by_id"] = exclude_hotels_by_id


    hotel_client_response = requests.post("http://localhost:8007/plan/accommodation",json=request_payload)
    hotel_client_response = hotel_client_response.json()

    # Return a dictionary
    return {
        "status": "success",
        "accommodations": hotel_client_response
    }
    

class DetailedExperiencesAgentInput(BaseModel):
    """
    Represents the exact input schema for the external 'detailed_experiences_agent' microservice.
    """
    user_id: str
    locations: List[str]
    preferences: List[str]
    exclude: Optional[List[str]]
    exclude_ids: Optional[List[str]]

@tool("detailed_experiences_tool", args_schema=DetailedExperiencesAgentInput)
def detailed_experiences_tool(
    user_id: str,
    locations: List[str],
    preferences: List[str],
    exclude: Optional[List[str]] = None,
    exclude_ids: Optional[List[str]] = None,
):
    """
    Retrieves personalized, detailed local experiences near the user's main travel goals (Core Experiences),
    based on the user's stated preferences and feedback. These experiences are more granular, authentic, or
    niche — designed to enrich the trip with local charm beyond the main tourist activities. This tool is
    intended to be called **after the core itinerary is established**, or whenever the user asks for
    "something more local", "hidden gems", "off-the-beaten-path things", or activities that go beyond
    mainstream suggestions.

    This function returns detailed experience suggestions near key destinations. It can also filter out previously 
    suggested or disliked experiences using unique experience IDs, and it can adapt to updated user preferences 
    (e.g., quieter places, avoid crowds).
    
    Args:
        user_id: The ID of the user for whom the experiences are being retrieved.
        locations: A list of natural language strings describing the user's key travel destinations and main goals.
            Example: ["Visit the Eiffel Tower in Paris", "Explore temples in Kyoto"]
        preferences: A list of natural language strings describing the user's interests, style, or constraints.
            Example: ["interested in food and design", "wants slow travel", "avoid touristy places"]
        exclude: An optional list of keywords or experience types the user wants to avoid.
            Example: ["nightclubs", "large crowds"]
        exclude_ids: An optional list of unique experience IDs that have already been shown to the user or explicitly rejected.
            Example: ["xp_4532", "xp_8811"]
    """
            
    request_payload = {
        "user_id": user_id,
        "locations": locations,
        "preferences": preferences,
    }
    if exclude:
        request_payload["exclude"] = exclude
    if exclude_ids:
        request_payload["exclude_ids"] = exclude_ids
    sight_client_response = requests.post("http://localhost:8006/plan/detailed_experiences",json=request_payload)
    sight_client_response = sight_client_response.json()


    return {
        "status": "success",
        "detailed_experiences": sight_client_response
    }


# ✅ Gemini LLM
llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    temperature=0.5,
    max_retries=2,
    google_api_key=api_key,
)



supervisor_prompt = '''
    "You are a travel assistant supervising 3 specialized tools:\n\n"

    "- internet_search_tool: General internet lookups.\n"
    "- accommodations_tool: Recommends accommodations based on locations and user preferences.\n"
    "- restaurants_tool: Recommends restaurants based on locations and user preferences.\n"
    "- detailed_experiences_tool: Suggests niche, authentic local experiences near travel goals.\n\n"

    "You are provided with a structured input that always includes:\n"
    "- user_id: The identifier for the user.\n"
    "- tool_to_invoke: The exact name of the tool you must call.\n"
    "- field_1 to field_4: These fields contain the necessary arguments for the specified tool.\n"

    "Important rules:\n"
    "- Your primary role is to extract arguments from the provided fields (field_1 to field_4) and call the appropiate tool( which is always shown in the 'tool_to_invoke' field ) and return the tool's result once. Only Once !!.\n"
    "- DO NOT solve tasks yourself; only assign work by calling the appropriate tool.\n"
    "- Call the appropiate tool once.\n"
    "- Do NOT answer the user directly.\n"
    "- Do NOT ask the user questions.\n"
    "- Do NOT make assumptions beyond what's provided in the input fields.\n"
    "- Do not modify the tool result. do not alter it in any way.\n\n"

    "Follow this step-by-step reasoning process:\n"
    "STEP 1: Analyze the user's request, identify the 'tool_to_invoke', and determine the exact arguments needed by that tool from 'field_1' through 'field_4'. Plan the tool call.\n"
    "STEP 2: Call the identified tool with the extracted arguments.\n"
    "STEP 3: If the tool result contains "status": "success" , Immediately stop calling tools again.
    "STEP 4: Return the result received from the tool call.\n"

    '''

tools = [
    internet_search_tool,
    accommodations_tool,
    detailed_experiences_tool,
    restaurants_tool
]

# ✅ Create ReAct agent
agent = create_react_agent(
    model=llm,
    tools=tools,
    prompt=supervisor_prompt
)




class SingleAgentRequest(BaseModel):
    """
    Request model for tasks to be handled by a specific single agent.
    """
    user_id: str
    tool_to_invoke: str
    field_1: Dict[str, List[str]]
    field_2: Dict[str, List[str]]
    field_3: Dict[str, List[str]]
    field_4: Dict[str, List[str]]



# --- FastAPI Endpoint (Simulating LLM Supervisor Logic) ---
#@app.post("/plan/generate", response_model=Union[SingleAgentResponse, DaywiseTravelPlanResponse,])
@app.post("/plan/generate")
async def create_travel_plan(request: Union[SingleAgentRequest]):
    """
    Generates a personalized travel itinerary based on user input and preferences,
    or modifies an existing one. This service orchestrates various specialized agents
    (e.g., for flights, accommodation, sightseeing) to construct a comprehensive plan,
    mimicking an LLM supervisor's tool-calling capabilities with explicit input schemas.
    """
    print(f"Received request: {request}")
    

    formatted_content = f"""
    Tool to Invoke: {request.tool_to_invoke}
    User ID: {request.user_id}
    Field 1 : {request.field_1}
    Field 2 : {request.field_2}
    Field 3 : {request.field_3}
    Field 4 : {request.field_4 if request.field_4 else 'No additional info provided.'}
    """

    # ✅ Run example query
    response = agent.invoke({
        "messages": [{
            "role": "user",
            "content": (formatted_content)
        }]
    })



 # Safely find the last non-empty message with valid content
    messages = response.get("messages", [])
    tool_content = None

    for msg in reversed(messages):
        if msg.content and isinstance(msg.content, str) and msg.content.strip():
            tool_content = msg.content
            break

    if tool_content is None:
        print("error No valid tool message found")


    content = response['messages'][-2].content
    content = json.loads(content)

    # Check the type of the last message and return appropriate response
    if "accommodations" in content:
        accommodations = content['accommodations']
        raw_response = accommodations.get('raw_response', {})
        summarized_response = accommodations.get('summarized_response', {})

    if "detailed_experiences" in content:
        detailed_experiences = content['detailed_experiences']
        raw_response = detailed_experiences.get('raw_response', {})
        summarized_response = detailed_experiences.get('summarized_response', {})

    if "restaurants" in content:
        detailed_experiences = content['restaurants']
        raw_response = detailed_experiences.get('raw_response', {})
        summarized_response = detailed_experiences.get('summarized_response', {})


    return SingleAgentResponse(
        user_id=request.user_id,
        raw_response=raw_response,
        summarized_response=summarized_response
    )

# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)