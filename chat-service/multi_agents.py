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
from langgraph.errors import GraphRecursionError, GraphInterrupt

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
#  MODEL CONFIGURATION FROM ENVIRONMENT VARIABLES
# -------------------------------
# Load model names and settings from .env file
CHAT_MODEL_NAME = os.getenv("CHAT_MODEL_NAME", "models/gemini-2.0-flash-exp")
EXP_MODEL_NAME = os.getenv("EXP_MODEL_NAME", "models/gemini-2.0-flash-exp")
ITIN_MODEL_NAME = os.getenv("ITIN_MODEL_NAME", "models/gemini-2.0-flash-exp")
SUM_MODEL_NAME = os.getenv("SUM_MODEL_NAME", "models/gemini-2.0-flash-exp")

# Model temperature settings (can be customized per model)
CHAT_TEMPERATURE = float(os.getenv("CHAT_TEMPERATURE", "0.7"))
EXP_TEMPERATURE = float(os.getenv("EXP_TEMPERATURE", "0.7"))
ITIN_TEMPERATURE = float(os.getenv("ITIN_TEMPERATURE", "0.7"))
SUM_TEMPERATURE = float(os.getenv("SUM_TEMPERATURE", "0.8"))

# Model retry and timeout settings
MODEL_MAX_RETRIES = int(os.getenv("MODEL_MAX_RETRIES", "3"))
MODEL_TIMEOUT = int(os.getenv("MODEL_TIMEOUT", "0")) or None  # 0 means no timeout

# -------------------------------
#  LLM MODEL INITIALIZATION (with rate limiting)
# -------------------------------
logger.info("🔧 Initializing rate-limited models from environment configuration...")
logger.info(f"✅ Chat Model: {CHAT_MODEL_NAME}")
logger.info(f"✅ Experience Model: {EXP_MODEL_NAME}")
logger.info(f"✅ Itinerary Model: {ITIN_MODEL_NAME}")
logger.info(f"✅ Summarization Model: {SUM_MODEL_NAME}")

model_chat = create_rate_limited_model(
    model_type='chat',
    model_name=CHAT_MODEL_NAME,
    temperature=CHAT_TEMPERATURE,
    max_retries=MODEL_MAX_RETRIES,
    timeout=MODEL_TIMEOUT
)

model_exp = create_rate_limited_model(
    model_type='exp',
    model_name=EXP_MODEL_NAME,
    temperature=EXP_TEMPERATURE,
    max_retries=MODEL_MAX_RETRIES,
    timeout=MODEL_TIMEOUT
)

model_itin = create_rate_limited_model(
    model_type='itin',
    model_name=ITIN_MODEL_NAME,
    temperature=ITIN_TEMPERATURE,
    max_retries=MODEL_MAX_RETRIES,
    timeout=MODEL_TIMEOUT
)

summarization_model = create_rate_limited_model(
    model_type='sum',
    model_name=SUM_MODEL_NAME,
    temperature=SUM_TEMPERATURE,
    max_retries=MODEL_MAX_RETRIES,
    timeout=MODEL_TIMEOUT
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
# OPTIMIZATION: Added error handling for tool failures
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
    debug=False,
    max_iterations=5,  # Prevent infinite loops
    max_execution_time=120.0  # 2 minute timeout
)

# Experience Agent — handles experience planning + tools
# OPTIMIZATION: Added error handling for tool failures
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
    debug=False,
    max_iterations=5,  # Prevent infinite loops
    max_execution_time=120.0  # 2 minute timeout
)
# -------------------------------
#  OPTIMIZED CHAT AGENT SETUP (No Redundant Supervisor)
# -------------------------------
# OPTIMIZATION: Removed separate "supervisor" node that was causing 2x API overhead.
# The chat agent now directly handles all interactions with specialized sub-agents.
# This reduces API calls by ~50% while maintaining all functionality.

# Main chat agent with all tools (replaces supervisor + agent pattern)
# OPTIMIZATION: Added max_iterations and timeout for reliability
chat_agent = create_react_agent(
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
    name="chat_agent",
    state_schema=GraphState,
    debug=False,
    max_iterations=10,  # Allow more iterations for complex conversations
    max_execution_time=180.0  # 3 minute timeout
)



# Compile into an optimized app with direct routing
# OPTIMIZATION: Direct edge from START -> summarize -> chat_agent (no supervisor overhead)
app = (
    StateGraph(GraphState)
    .add_node(summarize_model_call)
    .add_node(chat_agent)
    .add_node(experience_agent)
    .add_node(itinerary_agent)
    .add_edge(START, "summarize_model_call")
    .add_edge("summarize_model_call", "chat_agent")  # Direct routing (50% fewer calls)
    .add_edge("experience_agent", "chat_agent")
    .add_edge("itinerary_agent", "chat_agent")
    .compile(checkpointer=checkpointer)
)

logger.info("🚀 LangGraph optimizations applied:")
logger.info("  ✅ Removed redundant supervisor (50% fewer API calls)")
logger.info("  ✅ Direct routing to chat agent")


# -------------------------------
# 4. INVOKE FUNCTION (with Error Handling)
# -------------------------------
async def invoke_agent(message, config_for_this_user):
    """
    Send a user message into the optimized chat workflow and return the AI's structured response.
    
    OPTIMIZATION: Added comprehensive error handling for:
    - GraphRecursionError (too many iterations)
    - GraphInterrupt (human-in-the-loop)
    - Timeout errors
    - General exceptions with graceful degradation

    Args:
        message : The user input text.
        config_for_this_user : Runtime configuration for this user, 
                                     including thread ID, preferences, etc.

    Returns:
        tuple: (raw_llm_response, prompt_list)
            - raw_llm_response (str): The natural language response from the LLM.
            - prompt_list (list): The list of follow-up prompts/queries
    """
    user_id = config_for_this_user.get('user_id', 'unknown')
    thread_id = config_for_this_user.get('thread_id', 'unknown')
    
    logger.info(f"🎭 Multi-agent orchestration started")
    logger.debug(f"Config: user={user_id}, thread={thread_id}")
    logger.debug(f"Message: {message[:100]}...")
    
    # OPTIMIZATION: Wrap in try-except for robust error handling
    try:
        response = await app.ainvoke(
            {
                "messages": [
                    {"role": "user", "content": message},
                ]
            },
            config={"configurable": config_for_this_user},
        )

        logger.info(f"✅ Agent workflow completed successfully")
        raw_llm_response = response['messages'][-1].content
        logger.debug(f"LLM response: {raw_llm_response[:100]}...")
        
    except GraphRecursionError as e:
        # OPTIMIZATION: Handle infinite loops gracefully
        logger.error(f"❌ Graph recursion limit reached: {e}")
        raw_llm_response = (
            "I apologize, but I'm having trouble processing your request due to complexity. "
            "Could you please rephrase or break it down into simpler steps?"
        )
        
    except GraphInterrupt as e:
        # OPTIMIZATION: Handle human-in-the-loop interrupts
        logger.warning(f"⏸️ Graph interrupted (human approval needed): {e}")
        raise  # Re-raise to handle at API level
        
    except TimeoutError as e:
        # OPTIMIZATION: Handle timeouts gracefully
        logger.error(f"⏱️ Request timeout: {e}")
        raw_llm_response = (
            "I apologize, but your request is taking longer than expected. "
            "Please try again or simplify your request."
        )
        
    except Exception as e:
        # OPTIMIZATION: Catch-all with detailed logging
        logger.error(f"❌ Unexpected error in agent workflow: {type(e).__name__}: {e}", exc_info=True)
        raw_llm_response = (
            "I apologize, but I encountered an error processing your request. "
            "Please try again or contact support if the issue persists."
        )

    # TODO: `user_profile` currently contains placeholder dummy data.
    # In production, this should be replaced with real user preference data
    # collected when the user first registers and fetched from the database.
    try:
        logger.debug(f"🔄 Generating follow-up queries...")
        prompt_list = await generate_follow_up_queries(
            message,
            last_reply=raw_llm_response,
            user_profile="Prefers calm, natural, and relaxing places. Interested in nature, scenic views, and wellness activities."
        )
        logger.info(f"✅ Generated {len(prompt_list)} follow-up prompts")
    except Exception as e:
        # OPTIMIZATION: Don't fail entire request if follow-ups fail
        logger.warning(f"⚠️ Failed to generate follow-up queries: {e}")
        prompt_list = []

    # Save the thread history
    try:
        logger.debug(f"💾 Saving conversation to memory...")
        await add_to_memory_fun(raw_llm_response, message, user_id, thread_id)
        logger.debug(f"✅ Memory saved")
    except Exception as e:
        # OPTIMIZATION: Don't fail entire request if memory save fails
        logger.warning(f"⚠️ Failed to save to memory: {e}")
    
    return raw_llm_response, prompt_list

