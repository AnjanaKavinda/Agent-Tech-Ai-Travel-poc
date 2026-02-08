from langchain_core.runnables import RunnableConfig
from typing import List, Optional, Dict, Any
from agent_prompts_schemas import ManageDayWiseItinerarySchema, PlanExperienceSchema, PastConversationContextSchema, SearchQueriesSchema, SearchQueriesSchema, ItineraryContextSchema, ExperienceContextSchema
from utility_funcs import call_plan_experience, call_suggest_experience, search_memory_fun, simplify_experiences, simplify_itinerary, call_search_accommodations
from langgraph.types import Send
from typing import Annotated
from langchain_core.tools import tool, InjectedToolCallId
from langgraph.prebuilt import InjectedState
from langgraph.graph import MessagesState
from langgraph.types import Command
import logging

logger = logging.getLogger(__name__)

# Global storage for plan data created by tools
# Key: thread_id, Value: plan data
_plan_storage: Dict[str, Dict[str, Any]] = {}

def create_handoff_tool_sub_agent(*, supervisor_name: str, sub_agent_name: str, description: str | None = None):
    """
    Create a handoff tool that allows a sub-agent to transfer control
    (and conversation context) back to a supervisor agent or another 
    specified agent in the LangGraph multi-agent workflow.

    This is useful in hierarchical or supervisor-subagent patterns,
    where sub-agents can escalate or delegate tasks to a parent agent.
    """
    st_name = supervisor_name.strip().replace(" ", "_")
    name = f"response_to_{st_name}"

    @tool(name, description=description)
    def handoff_tool(
        # this is populated by the agent LLM
        final_response: Annotated[
            str,
            "Respond to your supervisor",
        ],
        state: Annotated[MessagesState, InjectedState], 
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        tool_message = {
            "role": "tool",
            "content": f"{sub_agent_name} successfully responded to {supervisor_name}",
            "name": name,
            "tool_call_id": tool_call_id,
        }

        new_sentence = "Supervisor, please present these changes to the user in accordance with your system instructions (tone, style, and persona)."

        # Add two new lines (\n\n) for the space you want
        final_response = final_response + "\n\n\n\n" + new_sentence

        task_description_message = {"role": "assistant", "content": f"{sub_agent_name} response : \n\n\n {final_response }"}

        return Command(  
            goto=st_name,  
            update={"messages": [tool_message] + [task_description_message]},  
            graph=Command.PARENT,  
        )
        

    return handoff_tool


itinerary_agent_response_to_supervisor = create_handoff_tool_sub_agent(
    supervisor_name="supervisor",
    sub_agent_name='itinerary_agent',
    description="response to the supervisor.",
)
experience_agent_response_to_supervisor = create_handoff_tool_sub_agent(
    supervisor_name="supervisor",
    sub_agent_name='experience_agent',
    description="response to the supervisor.",
)


def create_handoff_tool_supervisor_to_exp_agent(*, supervisor_name: str, sub_agent_name: str, description: str | None = None):
    """
    A specialized custom handoff tool that allows a supervisor agent 
    to transfer control (along with the conversation context) to 
    experience agent.

    This can be further customized as needed for specific workflows 
    or domain requirements.
    """

    sbf_name = sub_agent_name.strip().replace(" ", "_")
    name = f"assign_to_{sbf_name}"

    @tool(name, description=description)
    def handoff_tool(
        # this is populated by the supervisor LLM
        task_description: Annotated[
            str,
            " A clear, internal description of what the Experience Agent should do. Always describe the action needed (e.g., Refer to conversation context and create a new travel plan by adding [countries, regions, cities , expereinces], Add/Remove/Update [countries, regions, cities , expereinces] in the current plan). The Experience Agent neither respond nor inetract with the user. So never include instructions to interact directly with the user. The Agent must return a structured result",
        ],
        # these parameters are ignored by the LLM
        state: Annotated[MessagesState, InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:

        tool_message = {
            "role": "tool",
            "content": f"Task successfully assigned to {sub_agent_name}",
            "name": name,
            "tool_call_id": tool_call_id,
        }

        content = f"{supervisor_name} requested a task from {sub_agent_name}. Task : {task_description}"

        return Command(  
            goto=sbf_name,  
            update={"messages": [tool_message] + [{"role": "assistant", "content": content}]},  
            graph=Command.PARENT,  
        )
    
    return handoff_tool


def create_handoff_tool_supervisor_to_itin_agent(*, supervisor_name: str, sub_agent_name: str, description: str | None = None):
    """
    A specialized custom handoff tool that allows a supervisor agent 
    to transfer control (along with the conversation context) to 
    itinerary agent.

    This can be further customized as needed for specific workflows 
    or domain requirements.
    """

    sbf_name = sub_agent_name.strip().replace(" ", "_")
    name = f"assign_to_{sbf_name}"

    @tool(name, description=description)
    def handoff_tool(
        # this is populated by the supervisor LLM
        task_description: Annotated[
            str,
            " A clear, internal description of what the Itinerary Agent should do. Always describe the action needed (e.g., Refer to conversation context and create a new day wise itineray , Update the current itinerary to reflect those [ updates user wants ] changes). The Experience Agent neither respond nor inetract with the user. So never include instructions to interact directly with the user. The Agent must return a structured result",
        ],
        # these parameters are ignored by the LLM
        state: Annotated[MessagesState, InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:

        tool_message = {
            "role": "tool",
            "content": f"Task successfully assigned to {sub_agent_name}",
            "name": name,
            "tool_call_id": tool_call_id,
        }

        content = f"{supervisor_name} requested a task from {sub_agent_name}. Task : {task_description}"

        return Command(  
            goto=sbf_name,  
            update={"messages": [tool_message] + [{"role": "assistant", "content": content}]},  
            graph=Command.PARENT,  
        )
    
    return handoff_tool



assign_to_itinerary_agent = create_handoff_tool_supervisor_to_itin_agent(
    supervisor_name="supervisor",
    sub_agent_name='itinerary_agent',
    description="assign a task to Itinerary Agent.",
)
assign_to_experience_agent = create_handoff_tool_supervisor_to_exp_agent(
    supervisor_name="supervisor",
    sub_agent_name='experience_agent',
    description="assign a task to Experience Agent.",
)




@tool("get_user_plan_itinerary_status")
def get_user_plan_itinerary_status(config: RunnableConfig):
    """
    Returns a natural language summary of the current user's Travel Plan and Itinerary status.
    
    Output (string) clearly states:
    - Whether a travel plan exists or not
    - Whether the travel plan can be created or updated
    - Whether an itinerary exists or not
    - Whether an itinerary can be created or updated

    The returned message should be treated as the single source of truth 
    for deciding if the Experience Agent or Itinerary Agent can be used.
    """

    try:
        config = config["configurable"]
        travelplan = config.get('experiences', None)  # raw experiences object is the travelplan
        itinerary = config.get('itinerary', None)
    except (KeyError, TypeError) as e:
        # If config structure is unexpected, assume no plan exists
        return (
            "User currently do not have a Travel Plan. "
            "A new Travel Plan can be created, but an Itinerary cannot be created until the Travel Plan exists."
        )

    #print(" [called]  plan itinerary status ")
    # Case 1: No travel plan at all
    if travelplan is None:
        return (
            "User currently do not have a Travel Plan. "
            "A new Travel Plan can be created , but an Itinerary cannot be created until the Travel Plan exists."
        )

    # Case 2: Travel plan exists, but no itinerary yet
    if travelplan is not None and itinerary is None:
        return (
            "User already have a Travel Plan, and it can be updated. "
            "No Itinerary exists yet, but one can be created."
        )

    # Case 3: Travel plan exists, itinerary exists
    if travelplan is not None and itinerary is not None:
        return (
            "User already have a Travel Plan, and it can be updated. "
            "User also have a Day-wise Itinerary, which can be updated or changed as needed."
        )


@tool("get_plan_id_name_map")
def get_plan_id_name_map(config: RunnableConfig):
    """
    Retrieve IDs and names of countries, cities, regions, and experiences in the user's current trip plan.

    Returns:
        dict:
            - If a plan exists: A mapping of element IDs to their names.
            - If no plan is found: An empty dictionary.
    """
    #print("[ called ] get_plan_id_name_map")
    config = config["configurable"]
    experiences = config['experiences']

    if experiences:
        experiences = simplify_experiences(experiences)
    else:
        experiences = {}
    #print("[ end ] get_plan_id_name_map")

    return experiences

@tool("get_day_wise_itinerary_id_name_map")
def get_day_wise_itinerary_id_name_map(config: RunnableConfig):
    """
    Retrieve IDs and names of all elements in the user's day-wise itinerary.

    This includes days, times, countries, cities, regions, and experiences.

    Returns:
        dict:
            - If an itinerary exists: A mapping of element IDs to their names.
            - If no itinerary is found: An empty dictionary.
    """
    #print("[ called ] get_day_wise_itinerary_id_name_map")

    config = config["configurable"]
    itinerary = config.get('itinerary')
    
    # ✅ FIX: Handle case where itinerary is None or not yet created
    if not itinerary:
        logger.warning("⚠️  No itinerary found in config - returning empty dict")
        return {}

    itinerary = simplify_itinerary(itinerary)
    #print("[ end ] get_day_wise_itinerary_id_name_map")

    return itinerary


@tool("get_user_profile_data")
async def get_user_profile_data(queries: List[str], config: RunnableConfig) -> str:
    """
    Retrieve user profile information using semantic search.

    This function uses the mem0 framework to perform semantic searches across
    stored user profile data (e.g., location, trip budget, time, family members, 
    likes, dislikes, and preferences). It returns information relevant to the 
    provided queries.

    Args:
        queries (List[str]): A list of semantic search queries representing the user information being requested.

    Returns:
        str: A formatted string containing relevant user profile details.

    """
    #print("[ called ] get_user_profile_data")
    config = config["configurable"]
    user_id = config['user_id']
    thread_id= config['thread_id']


    response = await search_memory_fun(queries, user_id, thread_id)
    #print("[ end ] get_user_profile_data")


    return response

@tool("internet_access")
def internet_access(queries: List[str]) -> str:
    """
    Perform internet searches for the given queries.

    Args:
        queries (List[str]): One or more free-text search queries. Each query should be self-contained and specific.

    Returns:
        str: Search results.
    """

    # TO BE IMPLEMENTED IF NEEDED:
    # Internet access may be required to provide the best user experience.
    # For example, a user might ask the chat agent for real-time information 
    # such as ticket prices for tourist attractions or other time-sensitive 
    # data that should not rely solely on the LLM's trained knowledge.
    
    return "Not implemented. use your knowledge"



@tool("get_plan_specific_context")
def get_plan_specific_context(
    config: RunnableConfig,
    countries_ids: list[str] = [],
    regions_ids: list[str] = [],
    cities_ids: list[str] = [],
    experiences_ids: list[str] = [],
) -> str:
    """
    Retrieves a filtered subset of current plan context dataset based on various ID lists.

    This function uses **OR-style matching**:
    If a country, region, city, or experience matches *any* of the provided filter lists,
    it (and its parent hierarchy) will be included in the result.

    Args:
        countries_ids (list[str], optional):
            Include all experiences under these countries.
        regions_ids (list[str], optional):
            Include all experiences under these regions.
        cities_ids (list[str], optional):
            Include all experiences under these cities.
        experiences_ids (list[str], optional):
            Include any experiences with matching IDs.

    Returns:
        list[dict]: Filtered experience data, preserving hierarchy but only
        including matching branches and experiences.

    Notes:
        - OR-style matching ensures relevant results aren’t excluded
          if multiple filters are provided.
        - This function preserves parent hierarchy (country → region → city)
          so context is not lost.
        - Empty lists mean “no filter” for that category.
    """
    config = config["configurable"]
    experiences = config['experiences']

    #print("[ called ] get_plan_specific_context")

    countries_ids = countries_ids or []
    regions_ids = regions_ids or []
    cities_ids = cities_ids or []
    experiences_ids = experiences_ids or []

    filtered_result = []

    for country in experiences:
        include_country = country["id"] in countries_ids
        new_country = {**country, "regions": []}
        

        for region in country.get("regions", []):
            include_region = include_country or (region["id"] in regions_ids)
            new_region = {**region, "cities": []}
            

            for city in region.get("cities", []):
                include_city = include_region or (city["id"] in cities_ids)
                new_city = {**city, "experiences": []}

                for exp in city.get("experiences", []):
                    if include_city or exp["id"] in experiences_ids:
                        new_city["experiences"].append(exp)

                if new_city["experiences"]:
                    new_region["cities"].append(new_city)

            # In the new data structure, only check for cities
            if new_region["cities"]:
                new_country["regions"].append(new_region)

        # In the new data structure, only check for regions
        if new_country["regions"]:
            filtered_result.append(new_country)

    #print("[ end ] get_plan_specific_context")

    return filtered_result


@tool("get_itinerary_specific_context")
def get_itinerary_specific_context(
    config: RunnableConfig,
    days_ids: list[str] = [],
    block_ids: list[str] = [],
    countries_ids: list[str] = [],
    regions_ids: list[str] = [],
    cities_ids: list[str] = [],
    experiences_ids: list[str] = []
):
    """
    Retrieves a filtered subset of an itinerary dataset based on various ID lists.

    This function uses **OR-style matching**, meaning a block is included if it matches
    any of the provided filter lists. It is designed to preserve the top-level day structure
    while only including the relevant blocks.

    Args:
        config (dict): The configuration dictionary containing the itinerary.
        days_ids (list[str], optional):
            Day IDs for which all blocks should be returned.
        block_ids (list[str], optional):
            Block IDs to return.
        countries_ids (list[str], optional):
            Any block with a `country_id` in this list is returned.
        regions_ids (list[str], optional):
            Any block with a `region_id` in this list is returned.
        cities_ids (list[str], optional):
            Any block with a `city_id` in this list is returned.
        experiences_ids (list[str], optional):
            Any block containing any of these `experience_ids` is returned.

    Returns:
        dict: Filtered itinerary data, maintaining the same structure but
        only containing matching days/blocks.

    Notes:
        - The top-level "Day" structure is preserved so the caller knows
          which day each block belongs to.
        - OR-style logic avoids unintentionally excluding relevant blocks
          when multiple filters are passed.
        - No deduplication is performed within a day because grouping naturally
          happens by day.
    """
    #print("[ call ] get_itinerary_context")
    config = config["configurable"]
    itinerary = config['itinerary']

    # Ensure filters are lists (avoids NoneType errors during "in" checks)
    days_ids = days_ids or []
    block_ids = block_ids or []
    countries_ids = countries_ids or []
    regions_ids = regions_ids or []
    cities_ids = cities_ids or []
    experiences_ids = experiences_ids or []

    filters_provided = any([days_ids, block_ids, countries_ids, regions_ids, cities_ids, experiences_ids])
    filtered_itinerary = {}

    if not filters_provided:
        #print("[ end ] get_itinerary_context")
        return itinerary

    for day_name, day_data in itinerary.items():
        include_whole_day = days_ids and day_data["day_id"] in days_ids

        matching_blocks = []

        for block in day_data.get("blocks", []):
            matches = False
            
            # Extract experience IDs from the experiences_time_allocation dict keys
            block_experiences_ids = list(block.get("experiences_time_allocation", {}).keys())

            if include_whole_day:
                matches = True
            if block_ids and block["block_id"] in block_ids:
                matches = True
            if countries_ids and block.get("country_id") in countries_ids:
                matches = True
            if regions_ids and block.get("region_id") in regions_ids:
                matches = True
            if cities_ids and block.get("city_id") in cities_ids:
                matches = True
            if experiences_ids and any(eid in experiences_ids for eid in block_experiences_ids):
                matches = True

            if matches:
                matching_blocks.append(block)

        if matching_blocks:
            filtered_itinerary[day_name] = {
                "day_id": day_data["day_id"],
                "title": day_data.get("title"),
                "description": day_data.get("description"),
                "blocks": matching_blocks,
                
            }

    #print("[ end ] get_itinerary_context")
    return filtered_itinerary


@tool("suggest_experience")
async def suggest_experience(queries: List[str], config: RunnableConfig):
    """
    Suggest experiences based on broad or location-specific search queries.

    Args:
        queries (List[str]): A list of search queries describing the experiences to find.
            - Queries can be:
                * Broad: no location mentioned.
                  Example: ["rafting", "hiking", "diving"]
                * Location-specific: includes a country, region, or city.
                  Example: ["rafting in [country] beach sides",
                            "hiking in [country]",
                            "diving in [city] beaches"]

    Returns:
        str: A description of suggested experiences that match the given queries.
    """
    #print("[ call ] suggest_experience")
    #print(queries)
    config = config["configurable"]
    user_id = config['user_id']
    resposne = await call_suggest_experience(user_id, queries)
    #print("[ end ] suggest_experience")

    return resposne['results']



@tool("plan_experience")
async def plan_experience(
    config: RunnableConfig,
    user_preferences: list[str] = [],
    considerations: list[str] = [],
    add_experiences: list[str] = [],
    remove_experiences_ids: list[str] = [],
    add_countries: list[str] = [],
    remove_countries_ids: list[str] = [],
    add_regions: list[str] = [],
    remove_regions_ids: list[str] = [],
    add_cities: list[str] = [],
    remove_cities_ids: list[str] = [],
    include_accommodations: bool = True,  # Enable by default
):
    """
    Update the user's trip plan by adding or removing countries, regions, cities, or experiences.
    Optionally includes accommodation suggestions for each city/day based on budget and preferences.
    Note that all arguments are optional and list of strings

    Args:
        user_preferences : A list of general or location-specific , positive or negative preferences.
        considerations:  A list of any considerations to take into account
        add_experiences :  A list of free-text descriptions of experiences to add.
        remove_experiences_ids :  A list of eperiences to remove by ID.
        add_countries :  A list of free-text names of countries to add.
        remove_countries_ids :  A list of countries to remove by ID. This will also removes related regions, cities, and experiences
        add_regions : Free-text names of regions to add .
        remove_regions_ids : Regions to remove by ID. This will also removes related  cities and experiences
        add_cities : Free-text names of cities to add .
        remove_cities_ids : Cities to remove by ID. This will also removes related experiences
        include_accommodations : Whether to include accommodation suggestions (default: True).

    Returns:
        str: Summary of changes applied to the user's plan (including accommodation suggestions if requested).
    """
    config = config["configurable"]
    user_id = config['user_id']
    
    # Get trip context if available
    trip_context = config.get('trip_context', None)

    user_preferences = considerations or []
    considerations = considerations or []
    add_experiences = add_experiences or []
    remove_experiences_ids = remove_experiences_ids or []
    add_countries = add_countries or []
    remove_countries_ids = remove_countries_ids or []
    add_regions = add_regions or []
    remove_regions_ids = remove_regions_ids or []
    add_cities = add_cities or []
    remove_cities_ids = remove_cities_ids or []
    import logging
    logger = logging.getLogger("chat-service.agent_tools")
    
    logger.info(f"📞 plan_experience tool called with trip_context={trip_context is not None}")

    resposne = {" An error occured"}
    try:
        resposne = await call_plan_experience(
            user_id, 
            user_preferences, 
            considerations, 
            add_experiences, 
            remove_experiences_ids, 
            add_countries, 
            remove_countries_ids, 
            add_regions, 
            remove_regions_ids, 
            add_cities, 
            remove_cities_ids,
            include_accommodations=include_accommodations,
            trip_context=trip_context
        )
        logger.info(f"✅ call_plan_experience returned: {type(resposne)}, has_summary={('summarized_experience_response' in resposne if isinstance(resposne, dict) else False)}")
        
        # Check if error occurred
        if isinstance(resposne, dict) and 'error' in resposne:
            error_msg = resposne.get('summarized_experience_response', 'Unable to create plan')
            logger.error(f"❌ Plan creation failed: {error_msg}")
            return error_msg
        
        # Store the full plan data in global storage for retrieval by main handler
        # This allows the API response to include the complete itinerary
        if isinstance(resposne, dict) and 'itinerary' in resposne:
            # Use user_id as key since thread_id isn't available in trip_context
            # The main handler will try both thread_id and user_id
            storage_key = user_id
            _plan_storage[storage_key] = {
                "itinerary": resposne.get('itinerary', []),
                "accommodations": resposne.get('accommodations', []),
                "accommodation_summary": resposne.get('accommodation_summary'),
                "errors": resposne.get('errors', {})
            }
            logger.info(f"💾 Stored plan data for user_id={user_id}, activities={len(resposne.get('itinerary', []))}")
        
        # Build comprehensive response
        response_parts = [resposne.get('summarized_experience_response', '')]
        
        # Add accommodation summary if available
        if 'accommodation_summary' in resposne and resposne['accommodation_summary']:
            acc_summary = resposne['accommodation_summary']
            response_parts.append(
                f"\n\n🏨 Accommodation Suggestions:\n"
                f"• {acc_summary.get('total_cities', 0)} cities with accommodations\n"
                f"• {acc_summary.get('total_nights', 0)} total nights\n"
                f"• Estimated cost: ${acc_summary.get('estimated_accommodation_cost', 0):.2f}\n"
                f"• Budget: ${acc_summary.get('accommodation_budget', 0):.2f}\n"
                f"• Within budget: {'Yes ✓' if acc_summary.get('within_budget') else 'No (consider budget hotels)'}"
            )
        
        final_response = ''.join(response_parts)
        logger.info(f"📤 Returning to agent: {final_response[:200]}...")
        return final_response
    except Exception as e:
        logger.error(f"❌ Exception in plan_experience tool: {e}", exc_info=True)
        return f"An error occurred: {str(e)}"


def get_and_clear_plan_data(thread_id: str, user_id: str = None) -> Optional[Dict[str, Any]]:
    """
    Retrieve and remove plan data from storage.
    Called by the main handler after the agent workflow completes.
    
    Args:
        thread_id: The thread/conversation identifier
        user_id: The user identifier (fallback if thread_id not found)
    
    Returns:
        Plan data dict if available, None otherwise
    """
    # Try thread_id first, then user_id
    plan = _plan_storage.pop(thread_id, None)
    if not plan and user_id:
        plan = _plan_storage.pop(user_id, None)
    return plan


# ==============================================================================
# ACCOMMODATION SEARCH TOOL
# ==============================================================================

@tool("search_accommodations")
async def search_accommodations(
    city: Annotated[
        str,
        "City name to search for accommodations (e.g., 'Kandy', 'Colombo')"
    ],
    price_range: Annotated[
        Optional[str],
        "Price range filter: '$' (budget), '$$' (mid-range), '$$$' (luxury), '$$$$' (ultra-luxury). Leave empty for all prices."
    ] = None,
    stars_min: Annotated[
        Optional[int],
        "Minimum star rating (3, 4, or 5). Leave empty for all ratings."
    ] = None,
    checkin_date: Annotated[
        Optional[str],
        "Check-in date in YYYY-MM-DD format (optional)"
    ] = None,
    checkout_date: Annotated[
        Optional[str],
        "Check-out date in YYYY-MM-DD format (optional)"
    ] = None,
    guests: Annotated[
        int,
        "Number of guests (default: 2)"
    ] = 2,
    limit: Annotated[
        int,
        "Maximum number of results to return (default: 5)"
    ] = 5
) -> str:
    """
    Search for hotels and accommodations in a specific city using Google Places API.
    
    Returns detailed accommodation information including:
    - Hotel names and ratings
    - Photo URLs (up to 3 per hotel)
    - Price levels ($ to $$$$)
    - Addresses and contact information
    - Google Maps links
    
    Use this tool when:
    - User asks for hotel recommendations
    - User wants accommodation suggestions for their trip
    - User needs to find places to stay
    - After creating a trip plan, offer to find accommodations
    
    Important: This is a SEPARATE feature from trip planning. Only use when user
    explicitly requests accommodation information or after trip plan is complete.
    """
    logger.info(f"🏨 Tool: search_accommodations called | city: {city} | price: {price_range} | stars: {stars_min}+")
    
    try:
        # Call the accommodation service
        result = await call_search_accommodations(
            city=city,
            checkin_date=checkin_date,
            checkout_date=checkout_date,
            guests=guests,
            price_range=price_range,
            stars_min=stars_min,
            limit=limit
        )
        
        # Check for errors
        if "error" in result:
            error_msg = result.get("message", result["error"])
            logger.error(f"❌ Accommodation search failed: {error_msg}")
            
            # Provide helpful error messages
            if "connection" in error_msg.lower():
                return (
                    f"❌ I'm having trouble connecting to the accommodation service. "
                    f"This might be temporary. Please try again in a moment."
                )
            elif "api" in error_msg.lower() or "key" in error_msg.lower():
                return (
                    f"❌ The accommodation service is not fully configured yet. "
                    f"I can help you with trip planning, sightseeing, dining, and transport recommendations. "
                    f"For accommodations, you may want to check Booking.com or Hotels.com directly."
                )
            else:
                return f"❌ Unable to search accommodations: {error_msg}"
        
        # Format the results
        results = result.get("results", [])
        total_found = result.get("total_found", len(results))
        
        if not results:
            return (
                f"🔍 I couldn't find any accommodations in {city} matching your criteria. "
                f"Try adjusting your filters (price range or star rating) or search in a nearby city."
            )
        
        # Build formatted response
        response_parts = [
            f"🏨 **Accommodation Options in {city}**",
            f"Found {len(results)} options (out of {total_found} total):\n"
        ]
        
        for idx, hotel in enumerate(results, 1):
            name = hotel.get("name", "Unknown Hotel")
            rating = hotel.get("rating", 0)
            rating_count = hotel.get("user_rating_count", 0)
            price_level = hotel.get("price_level", "N/A")
            address = hotel.get("address", "Address not available")
            map_url = hotel.get("map_url", "")
            phone = hotel.get("phone", "")
            website = hotel.get("website", "")
            images = hotel.get("images", [])
            
            # Format rating display
            stars = "⭐" * int(rating) if rating else "No rating"
            rating_display = f"{rating:.1f}/5.0 ({rating_count} reviews)" if rating else "No rating yet"
            
            hotel_info = [
                f"\n**{idx}. {name}**",
                f"   📍 {address}",
                f"   {stars} {rating_display}",
                f"   💰 Price: {price_level}",
            ]
            
            if phone:
                hotel_info.append(f"   📞 {phone}")
            if website:
                hotel_info.append(f"   🌐 Website: {website}")
            if map_url:
                hotel_info.append(f"   🗺️ View on Maps: {map_url}")
            if images:
                hotel_info.append(f"   📸 {len(images)} photo(s) available")
            
            response_parts.extend(hotel_info)
        
        # Add helpful footer
        response_parts.append(
            f"\n💡 **Tip**: Click the map links to see exact locations and explore nearby amenities. "
            f"You can also call the hotels directly using the phone numbers provided."
        )
        
        return "\n".join(response_parts)
        
    except Exception as e:
        logger.error(f"❌ Unexpected error in search_accommodations tool: {e}")
        return (
            f"❌ An unexpected error occurred while searching for accommodations. "
            f"Please try again or let me help you with other aspects of your trip planning."
        )


# ==============================================================================
# DEPRECATED: manage_day_wise_itinerary tool - Endpoint removed in v1.3.0
# Use plan_experience tool instead for creating/updating itineraries
# ==============================================================================
# @tool("manage_day_wise_itinerary")
# async def manage_day_wise_itinerary(...):
#     """DEPRECATED - Use plan_experience instead"""
#     pass
# ==============================================================================




