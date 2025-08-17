from typing import Optional, TypedDict, Annotated, Any

# multi_agents.py
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.prebuilt import create_react_agent
from langgraph_supervisor import create_supervisor
from langgraph.graph.message import AnyMessage, add_messages
from typing_extensions import TypedDict
from typing import Annotated, Optional, List

from langgraph.checkpoint.memory import InMemorySaver

checkpointer = InMemorySaver()


from agent_tools import assign_to_itinerary_agent_with_description, assign_to_experience_agent_with_description,get_plan_specific_context, internet_access, suggest_experience, plan_experience, get_user_profile_data, get_plan_id_name_map, manage_day_wise_itinerary, get_day_wise_itinerary_id_name_map, get_itinerary_specific_context
from agent_prompts_schemas import SupervisorResponse, chat_agent_prompt, experience_agent_prompt, itinerary_agent_prompt
from utility_funcs import add_to_memory_fun


from dotenv import load_dotenv
import os
load_dotenv()  # loads .env
chat_key = os.getenv('chat')
exp_key = os.getenv('exp')
itin_key = os.getenv('itin')


# -------------------------------
#  LLM MODEL CONFIGURATION
# -------------------------------
model_chat = ChatGoogleGenerativeAI(
    cache=False,
    cached_content=None,
    include_thoughts=False,
    model="models/gemini-2.5-flash",
    temperature=0.7,
    google_api_key=chat_key,
    max_retries=3,
    n=1,
    timeout=None,

)

model_exp= ChatGoogleGenerativeAI(
    cache=False,
    cached_content=None,
    include_thoughts=False,
    model="models/gemini-2.5-flash",
    temperature=0.7,
    google_api_key=exp_key,
    max_retries=3,
    n=1,
    timeout=None,

)

model_itin = ChatGoogleGenerativeAI(
    cache=False,
    cached_content=None,
    include_thoughts=False,
    model="models/gemini-2.5-flash",
    temperature=0.7,
    google_api_key=itin_key,
    max_retries=3,
    n=1,
    timeout=None,

)
# NOTE : in production , pre cach the system insturctoins for each agent model. google context cache
# https://ai.google.dev/gemini-api/docs/caching?lang=python
# https://python.langchain.com/api_reference/google_genai/chat_models/langchain_google_genai.chat_models.ChatGoogleGenerativeAI.html#langchain_google_genai.chat_models.ChatGoogleGenerativeAI.cached_content

# -------------------------------
#  AGENT DEFINITIONS
# -------------------------------


# Itinerary Agent — handles day-wise itinerary + common tools
itinerary_agent = create_react_agent(
    model=model_itin,
    tools=[
        manage_day_wise_itinerary,
        get_day_wise_itinerary_id_name_map,
        get_itinerary_specific_context,
        get_user_profile_data,
    ],
    name="itinerary_agent",
    prompt=itinerary_agent_prompt,
    debug=True
)

# Experience Agent — handles experience planning + common tools
experience_agent = create_react_agent(
    model=model_exp,
    tools=[
        plan_experience,
        get_plan_id_name_map,
        get_plan_specific_context,
        get_user_profile_data,
    ],
    name="experience_agent",
    prompt=experience_agent_prompt,
    debug=True
)
# -------------------------------
#  SUPERVISOR SETUP
# -------------------------------
class State(TypedDict):
    messages: Annotated[list[Any], add_messages]
    remaining_steps: Optional[int]
    structured_response: SupervisorResponse  # Could make a TypedDict if needed


# Chat/ supervisor Agent — has internet access + all common tools
supervisor = create_supervisor(
    agents=[itinerary_agent, experience_agent],
    model=model_chat,
    prompt=chat_agent_prompt,
    tools=[
        internet_access,
        suggest_experience,
        get_user_profile_data,
        get_day_wise_itinerary_id_name_map,
        get_itinerary_specific_context,
        get_plan_id_name_map,
        get_plan_specific_context,
        assign_to_experience_agent_with_description,
        assign_to_itinerary_agent_with_description
    ],
    state_schema=State,
    response_format=SupervisorResponse,
    parallel_tool_calls=False,
    output_mode="last_message",
    supervisor_name="travel_assistant_supervisor",
    add_handoff_back_messages=None
)
# NOTE : LLM post-processing
# Structured output requires an additional call to the LLM to format the response according to the schema.


# Compile into an app
app = supervisor.compile(checkpointer=checkpointer)

# -------------------------------
# 4. INVOKE FUNCTION
# -------------------------------
async def invoke_agent(message, config_for_this_user):
    """
    Send a user message into the supervisor workflow and return the AI's structured response.

    Args:
        message : The user input text.
        config_for_this_user : Runtime configuration for this user, 
                                     including thread ID, preferences, etc.

    Returns:
        dict: A dictionary containing:
            - raw_llm_response (str): The natural language response from the LLM.
            - prompt_list (list): The list of prompts/queries
    """
    response = await app.ainvoke(
        {
            "messages": [
                {"role": "user", "content": message},
            ]
        },
        config={"configurable": config_for_this_user},
    )
    print("got final response")
    #print(response)
    structured_response = response['structured_response'] # retuurned structured_response is a object of SupervisorResponse class
    raw_llm_response = structured_response.llm_response
    prompt_list = structured_response.follow_up_queries


    # save the thread histry
    await add_to_memory_fun(raw_llm_response, message, config_for_this_user['user_id'], config_for_this_user['thread_id'])
    print("memry saved")
    return raw_llm_response, prompt_list

