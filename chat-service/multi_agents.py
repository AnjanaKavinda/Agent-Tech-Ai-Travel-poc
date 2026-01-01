import os
from pathlib import Path
from dotenv import load_dotenv
import logging

from typing import Optional, Any, Annotated
from typing_extensions import TypedDict

from langchain_core.messages import AIMessage, RemoveMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import InMemorySaver

from langmem.short_term import RunningSummary, summarize_messages

# Setup logger
logger = logging.getLogger("chat-service.agents")

# Load environment variables with explicit path
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)
logger.debug(f"Loaded environment from: {env_path}")

# Initialize checkpointer (in production, use a separate DB)
checkpointer = InMemorySaver()

from agent_tools import get_user_plan_itinerary_status, assign_to_itinerary_agent, assign_to_experience_agent, itinerary_agent_response_to_supervisor, experience_agent_response_to_supervisor, get_plan_specific_context, internet_access, suggest_experience, plan_experience, get_user_profile_data, get_plan_id_name_map, manage_day_wise_itinerary, get_day_wise_itinerary_id_name_map, get_itinerary_specific_context
from agent_prompts_schemas import chat_agent_prompt, experience_agent_prompt, itinerary_agent_prompt
from utility_funcs import add_to_memory_fun

from utility_funcs import generate_follow_up_queries


class GraphState(TypedDict):
    messages: Annotated[list[Any], add_messages]
    remaining_steps: Optional[int]
    summary: RunningSummary | None # for each suer thread running summury



# Import rate-limited model factory
from model_factory import create_rate_limited_model, get_quota_status

# -------------------------------
#  LLM MODEL CONFIGURATION (with rate limiting)
# -------------------------------
# Using gemini-1.5-flash as fallback due to gemini-2.5-flash daily quota (20 req/day)
logger.info("🔧 Initializing rate-limited models...")
logger.warning("⚠️  Using gemini-1.5-flash due to gemini-2.5-flash quota limits")
model_chat = create_rate_limited_model(
    model_type='chat',
    model_name="models/gemini-1.5-flash",  # Changed from 2.5 to 1.5
    temperature=0.7,
    max_retries=3,
    timeout=None
)

model_exp = create_rate_limited_model(
    model_type='exp',
    model_name="models/gemini-1.5-flash",  # Changed from 2.5 to 1.5
    temperature=0.7,
    max_retries=3,
    timeout=None
)

model_itin = create_rate_limited_model(
    model_type='itin',
    model_name="models/gemini-1.5-flash",  # Changed from 2.5 to 1.5
    temperature=0.7,
    max_retries=3,
    timeout=None
)

summarization_model = create_rate_limited_model(
    model_type='sum',
    model_name="models/gemini-1.5-flash",  # Changed from 2.5 to 1.5
    temperature=0.8,
    max_retries=3,
    timeout=None
)

# NOTE : in production , pre cache the system insturctoins for each agent model. google context cache
# https://ai.google.dev/gemini-api/docs/caching?lang=python
# https://python.langchain.com/api_reference/google_genai/chat_models/langchain_google_genai.chat_models.ChatGoogleGenerativeAI.html#langchain_google_genai.chat_models.ChatGoogleGenerativeAI.cached_content

# -------------------------------
#  AGENT DEFINITIONS
# -------------------------------


max_summary_tokens = 500
summarization_model.bind(max_tokens=max_summary_tokens)
def summarize_model_call(state: GraphState):
    """
    Summarize the conversation history in a LangGraph multi-agent system.

    This function is triggered on every user input. However, an actual
    summarization is only performed when the accumulated conversation
    history exceeds a configured token threshold. This ensures that the
    system can retain essential context while preventing the conversation
    state from becoming too large for efficient processing.
    """
    state_messages = state["messages"]
    


    first_human_msg_id = None
    last_human_msg_id = None # 

    for msg in state_messages:
        if isinstance(msg, HumanMessage):
            if first_human_msg_id is None:
                first_human_msg_id = msg.id  # set only once
            last_human_msg_id = msg.id      # keeps updating




    # Get the set of previously summarized message IDs
    running_summary = state.get("summary")
    summarized_ids = set()
    if running_summary:
        summarized_ids = running_summary.summarized_message_ids

    # Filter out messages that are already summarized
    # Create a new list with only unsummarized messages
    unsummarized_messages = [
        msg for msg in state["messages"] 
        if msg.id not in summarized_ids
    ]


    summarization_result = summarize_messages(  
        unsummarized_messages,
        # IMPORTANT: Pass running summary, if any
        running_summary=running_summary,  
        model=summarization_model, 
        max_tokens=1000,  # This is the max token budget for the resulting list of messages after summarization. 
        max_tokens_before_summary=1000,  
        max_summary_tokens=max_summary_tokens # how long the summry shold be
    )


    messeges = summarization_result.messages # this is always ture and have the meseges list to feed to llm
    running_summary = summarization_result.running_summary
    to_remove = []
    rnn_smry  = None

    # TO DO . remove the old running summury meseges as it casues the model confuse if that present

    # remove summurized meseges from the state
    if running_summary:
        rnn_smry = running_summary
        existing_ids = {msg.id for msg in state_messages}
        for m_id in running_summary.summarized_message_ids:
            # make sure that we are not removing the latest user messege as it must present
            if m_id != last_human_msg_id and m_id in existing_ids and (last_human_msg_id!=first_human_msg_id):
                to_remove.append(RemoveMessage(id=m_id))

    # remove any previous system summary meseges and summrized mesege ids
    # the agents gets the latest running summury + user mesege
    state_update = {"messages": to_remove + messeges, 
                    "summary": rnn_smry}

    return state_update




# Itinerary Agent — handles day-wise itinerary + tools
itinerary_agent = create_react_agent(
    model=model_itin,
    tools=[
        manage_day_wise_itinerary,
        get_day_wise_itinerary_id_name_map,
        get_itinerary_specific_context,
        get_user_profile_data,
        itinerary_agent_response_to_supervisor
    ],
    pre_model_hook=None,
    name="itinerary_agent",
    prompt=itinerary_agent_prompt,
    debug=False
)

# Experience Agent — handles experience planning + tools
experience_agent = create_react_agent(
    model=model_exp,
    tools=[
        plan_experience,
        get_plan_id_name_map,
        get_plan_specific_context,
        get_user_profile_data,
        experience_agent_response_to_supervisor
    ],
    pre_model_hook=None,
    name="experience_agent",
    prompt=experience_agent_prompt,
    debug=False
)
# -------------------------------
#  SUPERVISOR SETUP
# -------------------------------


# Chat/ supervisor Agent — has internet access + tools
supervisor = create_react_agent(
    model=model_chat,
    prompt=chat_agent_prompt,
    tools=[
        internet_access,
        suggest_experience,
        get_user_profile_data,
        get_user_plan_itinerary_status,
        get_day_wise_itinerary_id_name_map,
        get_itinerary_specific_context,
        get_plan_id_name_map,
        get_plan_specific_context,
        assign_to_experience_agent,
        assign_to_itinerary_agent
    ],
    name="supervisor",
    state_schema=GraphState,
    debug=False
)



# Compile into an app
app = (
    StateGraph(GraphState)
    .add_node(summarize_model_call)
    .add_node(supervisor)
    .add_node(experience_agent)
    .add_node(itinerary_agent)
    .add_edge(START, "summarize_model_call")
    .add_edge("summarize_model_call", "supervisor")
    .add_edge("experience_agent", "supervisor")
    .add_edge("itinerary_agent", "supervisor")
    .compile(checkpointer=checkpointer)
)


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
    user_id = config_for_this_user.get('user_id', 'unknown')
    thread_id = config_for_this_user.get('thread_id', 'unknown')
    
    logger.info(f"🎭 Multi-agent orchestration started")
    logger.debug(f"Config: user={user_id}, thread={thread_id}")
    logger.debug(f"Message: {message[:100]}...")
    
    response = await app.ainvoke(
        {
            "messages": [
                {"role": "user", "content": message},
            ]
        },
        config={"configurable": config_for_this_user},
    )

    logger.info(f"✅ Agent workflow completed")
    raw_llm_response = response['messages'][-1].content
    logger.debug(f"LLM response: {raw_llm_response[:100]}...")

    # TODO: `user_profile` currently contains placeholder dummy data.
    # In production, this should be replaced with real user preference data
    # collected when the user first registers and fetched from the database.
    logger.debug(f"🔄 Generating follow-up queries...")
    prompt_list = await generate_follow_up_queries(
        message,
        last_reply=raw_llm_response,
        user_profile="Prefers calm, natural, and relaxing places. Interested in nature, scenic views, and wellness activities."
    )
    logger.info(f"✅ Generated {len(prompt_list)} follow-up prompts")

    # save the thread histry
    logger.debug(f"💾 Saving conversation to memory...")
    await add_to_memory_fun(raw_llm_response, message, user_id, thread_id)
    logger.debug(f"✅ Memory saved")
    
    return raw_llm_response, prompt_list

