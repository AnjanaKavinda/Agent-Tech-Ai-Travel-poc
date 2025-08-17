
from langchain_core.runnables import RunnableConfig
from typing import List, Optional
from agent_prompts_schemas import ManageDayWiseItinerarySchema, PlanExperienceSchema, PastConversationContextSchema, SearchQueriesSchema, SearchQueriesSchema, ItineraryContextSchema, ExperienceContextSchema
from utility_funcs import call_manage_day_wise_itinerary, call_plan_experience, call_suggest_experience, search_memory_fun, simplify_experiences, simplify_itinerary



from langgraph.types import Send
from typing import Annotated
from langchain_core.tools import tool, InjectedToolCallId
from langgraph.prebuilt import InjectedState
from langgraph.graph import StateGraph, START, MessagesState
from langgraph.types import Command

def create_task_description_handoff_tool(
    *, agent_name: str, description: str | None = None
):
    name = f"transfer_to_{agent_name}"
    description = description or f"Ask {agent_name} for help."

    @tool(name, description=description)
    def handoff_tool(
        # this is populated by the supervisor LLM
        task_description: Annotated[
            str,
            "Description of what the next agent should do, including all of the relevant context. And explicitly mention to always return a response",
        ],
        # these parameters are ignored by the LLM
        state: Annotated[MessagesState, InjectedState],
    ) -> Command:
        task_description_message = {"role": "user", "content": task_description}
        print()
        print()
        print()
        print(state)
        print()
        print()
        print()
        agent_input = {**state, "messages": [task_description_message]}
        return Command(
            goto=[Send(agent_name, agent_input)],
            graph=Command.PARENT,
        )

    return handoff_tool

assign_to_itinerary_agent_with_description = create_task_description_handoff_tool(
    agent_name="itinerary_agent",
)
assign_to_experience_agent_with_description = create_task_description_handoff_tool(
    agent_name="experience_agent",
)





@tool("get_plan_id_name_map")
def get_plan_id_name_map(config: RunnableConfig):
    """
    Retrieve IDs and names of countries, cities, regions, and experiences in the user's current trip plan.

    Returns:
        str: Mapping of IDs to names for all itinerary elements in the user's plan.
    """
    print("[ called ] get_plan_id_name_map")
    config = config["configurable"]
    experiences = config['experiences']

    if experiences:
        experiences = simplify_experiences(experiences)
    else:
        experiences = {}
    print("[ end ] get_plan_id_name_map")

    return experiences

@tool("get_day_wise_itinerary_id_name_map")
def get_day_wise_itinerary_id_name_map(config: RunnableConfig):
    """
    Retrieve IDs and names of all elements in the user's day-wise itinerary.

    This includes days, times, countries, cities, regions, and experiences.


    Returns:
        str: Mapping of IDs to names for all elements in the itinerary.
    """
    print("[ called ] get_day_wise_itinerary_id_name_map")

    config = config["configurable"]
    itinerary = config['itinerary']

    itinerary = simplify_itinerary(itinerary)
    print("[ end ] get_day_wise_itinerary_id_name_map")

    return itinerary


@tool("get_user_profile_data", args_schema=PastConversationContextSchema)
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
    print("[ called ] get_user_profile_data")
    config = config["configurable"]
    user_id = config['user_id']
    thread_id= config['thread_id']


    response = await search_memory_fun(queries, user_id, thread_id)
    print(response)
    print("[ end ] get_user_profile_data")


    return response

@tool("internet_access", args_schema=SearchQueriesSchema)
def internet_access(queries: List[str]) -> str:
    """
    Perform internet searches for the given queries.

    Args:
        queries (List[str]): One or more free-text search queries. Each query should be self-contained and specific.

    Returns:
        str: Search results.
    """

    print("[ called ] internet_access")
    print(queries)
    return "Not implemented. use your knowledge"

@tool("get_plan_specific_context", args_schema=ExperienceContextSchema)
def get_plan_specific_context(
    countries_ids: Optional[List[str]],
    regions_ids: Optional[List[str]],
    cities_ids: Optional[List[str]],
    experiences_ids: Optional[List[str]],
    config: RunnableConfig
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
    experiences= config['experiences']
    
    print("[ called ] get_plan_specific_context")


    countries_ids = countries_ids or []
    regions_ids = regions_ids or []
    cities_ids = cities_ids or []
    experiences_ids = experiences_ids or []

    filtered_result = []

    for country in experiences:
        include_country = country["id"] in countries_ids
        new_country = {**country, "regions": [], "nationalExperiences": []}

        # Always check national-level experiences
        for exp in country.get("nationalExperiences", []):
            if include_country or exp["id"] in experiences_ids:
                new_country["nationalExperiences"].append(exp)

        for region in country.get("regions", []):
            include_region = include_country or (region["id"] in regions_ids)
            new_region = {**region, "cities": [], "regionalExperiences": []}

            # Check regional experiences
            for exp in region.get("regionalExperiences", []):
                if include_region or exp["id"] in experiences_ids:
                    new_region["regionalExperiences"].append(exp)

            for city in region.get("cities", []):
                include_city = include_region or (city["id"] in cities_ids)
                new_city = {**city, "experiences": []}

                # Check city experiences
                for exp in city.get("experiences", []):
                    if include_city or exp["id"] in experiences_ids:
                        new_city["experiences"].append(exp)

                # Only add city if it has matching experiences
                if new_city["experiences"]:
                    new_region["cities"].append(new_city)

            # Only add region if it has matching cities or regional experiences
            if new_region["cities"] or new_region["regionalExperiences"]:
                new_country["regions"].append(new_region)

        # Only add country if it has matching regions or national experiences
        if new_country["regions"] or new_country["nationalExperiences"]:
            filtered_result.append(new_country)

    print("[ end ] get_plan_specific_context")

    return filtered_result


@tool("get_itinerary_specific_context", args_schema=ItineraryContextSchema)
def get_itinerary_specific_context(
    days_ids: Optional[List[str]],
    time_ids: Optional[List[str]],
    countries_ids: Optional[List[str]],
    regions_ids: Optional[List[str]],
    cities_ids: Optional[List[str]],
    experiences_ids: Optional[List[str]],
    config: RunnableConfig
):
    """
    Retrieves a filtered subset of an itinerary dataset based on various ID lists.

    This function uses **OR-style matching**, meaning a timeslot is included if it matches
    any of the provided filter lists. It is designed to preserve the top-level day structure
    while only including the relevant timeslots.

    Args:
        days_ids (list[str], optional):
            Day IDs for which all timeslots should be returned.
        time_ids (list[str], optional):
            Timeslot IDs to return.
        countries_ids (list[str], optional):
            Any timeslot with a `country_id` in this list is returned.
        regions_ids (list[str], optional):
            Any timeslot with a `region_id` in this list is returned.
        cities_ids (list[str], optional):
            Any timeslot with a `city_id` in this list is returned.
        experiences_ids (list[str], optional):
            Any timeslot containing any of these `experience_ids` is returned.

    Returns:
        dict: Filtered itinerary data, maintaining the same structure but
        only containing matching days/timeslots.

    Notes:
        - The top-level "Day" structure is preserved so the caller knows
          which day each timeslot belongs to.
        - OR-style logic avoids unintentionally excluding relevant timeslots
          when multiple filters are passed.
        - No deduplication is performed within a day because grouping naturally
          happens by day.
    """
    print("[ call ] get_itinerary_context")
    

    config = config["configurable"]
    itinerary = config['itinerary']

    # Ensure filters are lists (avoids NoneType errors during "in" checks)
    days_ids = days_ids or []
    time_ids = time_ids or []
    countries_ids = countries_ids or []
    regions_ids = regions_ids or []
    cities_ids = cities_ids or []
    experiences_ids = experiences_ids or []

    filters_provided = any([days_ids, time_ids, countries_ids, regions_ids, cities_ids, experiences_ids])
    filtered_itinerary = {}

    for day_name, day_data in itinerary.items():
        include_whole_day = days_ids and day_data["day_id"] in days_ids

        matching_timeslots_dict = {}  # timeslot_id -> timeslot

        for ts in day_data.get("timeslots", []):
            matches = False

            if include_whole_day:
                matches = True
            if time_ids and ts["timeslot_id"] in time_ids:
                matches = True
            if countries_ids and ts["country_id"] in countries_ids:
                matches = True
            if regions_ids and ts["region_id"] in regions_ids:
                matches = True
            if cities_ids and ts["city_id"] in cities_ids:
                matches = True
            if experiences_ids and any(eid in experiences_ids for eid in ts.get("experience_ids", [])):
                matches = True

            if matches:
                matching_timeslots_dict[ts["timeslot_id"]] = ts  # dedup by ID

        if matching_timeslots_dict:
            filtered_itinerary[day_name] = {
                "day_id": day_data["day_id"],
                "timeslots": list(matching_timeslots_dict.values())
            }

    if not filters_provided:
        return itinerary

    print("[ end ] get_itinerary_context")

    return filtered_itinerary

@tool("suggest_experience", args_schema=SearchQueriesSchema)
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
    print("[ call ] suggest_experience")
    print(queries)
    config = config["configurable"]
    user_id = config['user_id']
    resposne = await call_suggest_experience(user_id, queries)
    print("[ end ] suggest_experience")

    return resposne['results']



@tool("plan_experience", args_schema=PlanExperienceSchema)
async def plan_experience(
    user_preferences: Optional[List[str]],
    considerations: Optional[List[str]],
    add_experiences: Optional[List[str]],
    remove_experiences_ids: Optional[List[str]],
    add_countries: Optional[List[str]],
    remove_countries_ids: Optional[List[str]],
    add_regions: Optional[List[str]],
    remove_regions_ids: Optional[List[str]],
    add_cities: Optional[List[str]],
    remove_cities_ids: Optional[List[str]],
    config: RunnableConfig
):
    """
    Update the user's trip plan by adding or removing countries, regions, cities, or experiences.
    Note that all arguments are optional and list of strings

    Args:
        user_preferences : General or location-specific , positive or negative preferences.
        considerations: Any considerations to take into account
        add_experiences : Free-text descriptions of experiences to add.
        remove_experiences_ids : Experiences to remove by ID.
        add_countries : Free-text names of countries to add.
        remove_countries_ids : Countries to remove by ID. This will also removes related regions, cities, and experiences
        add_regions : Free-text names of regions to add .
        remove_regions_ids : Regions to remove by ID. This will also removes related  cities and experiences
        add_cities : Free-text names of cities to add .
        remove_cities_ids : Cities to remove by ID. This will also removes related experiences

    Returns:
        str: Summary of changes applied to the user's plan.
    """
    config = config["configurable"]
    user_id = config['user_id']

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
    print("[ call ] plan_experience")

    resposne = await call_plan_experience(user_id, user_preferences, considerations, add_experiences, remove_experiences_ids, add_countries, remove_countries_ids, add_regions, remove_regions_ids, add_cities, remove_cities_ids)
    print("[ end ] plan_experience")

    return resposne['summarized_experience_response']



@tool("manage_day_wise_itinerary", args_schema=ManageDayWiseItinerarySchema)
async def manage_day_wise_itinerary(
    considerations: List[str],
    itinerary_country_updates: Optional[List[str]],
    itinerary_region_updates: Optional[List[str]],
    itinerary_city_updates: Optional[List[str]],
    itinerary_experience_updates: Optional[List[str]],
    config: RunnableConfig
):
    """
    Create or update a day-wise itinerary for the user.

    Args:
        considerations (List[str]): Rules or constraints to honor when creating or updating.
        itinerary_country_updates (List[str], optional): Country-level changes.
        itinerary_region_updates (List[str], optional): Region-level changes.
        itinerary_city_updates (List[str], optional): City-level changes.
        itinerary_experience_updates (List[str], optional): Experience-level changes.

    Returns:
        str: Summary of updates applied to the itinerary.
    """
    config = config["configurable"]
    user_id = config['user_id']

    considerations = considerations or []
    itinerary_country_updates = itinerary_country_updates or []
    itinerary_region_updates = itinerary_region_updates or []
    itinerary_city_updates = itinerary_city_updates or []
    itinerary_experience_updates = itinerary_experience_updates or []
    print("[ call ] manage_day_wise_itinerary")

    response = await call_manage_day_wise_itinerary(user_id, considerations, itinerary_country_updates, itinerary_region_updates, itinerary_city_updates, itinerary_experience_updates)
    print("[ end ] manage_day_wise_itinerary")

    return response['summarized_itinerary_response']
