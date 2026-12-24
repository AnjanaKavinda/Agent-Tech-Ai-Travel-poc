import os
from pathlib import Path
from dotenv import load_dotenv
import logging

from typing import Optional, Any, Annotated
from typing_extensions import TypedDict

from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage, SystemMessage
from langchain_core.runnables import RunnableLambda
from langchain_google_genai import ChatGoogleGenerativeAI

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import REMOVE_ALL_MESSAGES, add_messages
from langgraph.prebuilt import create_react_agent
from langgraph.errors import GraphRecursionError, GraphInterrupt

# Setup logger
logger = logging.getLogger("chat-service.agents")

# Try to import PostgreSQL checkpointer (optional dependency)
try:
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import AsyncConnectionPool
    POSTGRES_AVAILABLE = True
    logger.info("✅ PostgreSQL checkpointer package available")
except ImportError:
    logger.warning("⚠️  langgraph.checkpoint.postgres not available. Install with: pip install langgraph-checkpoint-postgres")
    logger.warning("⚠️  Falling back to MemorySaver (conversations will not persist across restarts)")
    POSTGRES_AVAILABLE = False

from langgraph.checkpoint.memory import MemorySaver

from langmem.short_term import RunningSummary, summarize_messages

# Load environment variables with explicit path
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)
logger.debug(f"Loaded environment from: {env_path}")

# -------------------------------
#  CHECKPOINTER (PostgreSQL or Memory fallback)
# -------------------------------
# OPTIMIZATION: Use PostgreSQL for persistent conversation history
# This ensures conversations survive service restarts and enables horizontal scaling
# Falls back to MemorySaver if PostgreSQL package not installed

# Get PostgreSQL connection string from environment
POSTGRES_URI = os.getenv(
    "CHAT_POSTGRES_URI",
    "postgresql://postgres:postgres@localhost:5432/travel_agent_chat"
)

# Initialize checkpointer (PostgreSQL or Memory)
checkpointer = None  # Will be initialized async in main.py startup
_checkpoint_pool = None  # Stays open while the app runs; closed by close_checkpointer()


async def _open_postgres_checkpointer():
    global _checkpoint_pool
    pool = AsyncConnectionPool(
        POSTGRES_URI,
        min_size=1,
        max_size=int(os.getenv("CHAT_DB_POOL_SIZE", "10")),
        open=False,
        check=AsyncConnectionPool.check_connection,  # replace connections the server dropped
        # Settings AsyncPostgresSaver requires on its connections
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
    )
    try:
        await pool.open(wait=True, timeout=10)
        saver = AsyncPostgresSaver(pool)
        await saver.setup()  # Create tables if needed
    except BaseException:
        await pool.close()
        raise
    _checkpoint_pool = pool
    return saver


async def close_checkpointer():
    """Close the database connections. Called during FastAPI shutdown."""
    global checkpointer, _checkpoint_pool
    pool, _checkpoint_pool, checkpointer = _checkpoint_pool, None, None
    if pool is not None:
        await pool.close()


async def get_checkpointer():
    """
    Get or create the checkpointer (PostgreSQL or Memory fallback).
    Called during FastAPI startup to ensure DB connection is ready.
    """
    global checkpointer, app
    if checkpointer is None:
        if POSTGRES_AVAILABLE:
            logger.info("🔧 Initializing PostgreSQL checkpointer...")
            try:
                checkpointer = await _open_postgres_checkpointer()
                logger.info("✅ PostgreSQL checkpointer initialized successfully")
            except Exception as e:
                logger.error(f"❌ PostgreSQL checkpointer failed: {e}")
                logger.warning("⚠️  Falling back to MemorySaver")
                checkpointer = MemorySaver()
        else:
            logger.warning("⚠️  Using MemorySaver (in-memory only, no persistence)")
            checkpointer = MemorySaver()
        
        # Rebuild app with initialized checkpointer
        logger.info("🔄 Rebuilding LangGraph app with checkpointer...")
        app = build_app(checkpointer_instance=checkpointer)
        logger.info("✅ App rebuilt with checkpointer support")
    
    return checkpointer

from agent_tools import get_user_plan_itinerary_status, assign_to_itinerary_agent, assign_to_experience_agent, itinerary_agent_response_to_supervisor, experience_agent_response_to_supervisor, get_plan_specific_context, internet_access, suggest_experience, plan_experience, get_user_profile_data, get_plan_id_name_map, get_day_wise_itinerary_id_name_map, get_itinerary_specific_context, search_accommodations
from agent_prompts_schemas import chat_agent_prompt, experience_agent_prompt, itinerary_agent_prompt
from utility_funcs import add_to_memory_fun

from utility_funcs import generate_follow_up_queries

# 🎯 PHASE 1: Import context enrichment module
from context_enrichment import detect_festival_month, enrich_message_with_context

# 🎯 PHASE 2: Import conversation highlights extraction
from conversation_highlights import get_conversation_context

# Get current date for intelligent date recommendations
from datetime import datetime
CURRENT_DATE = datetime.now().strftime("%B %d, %Y")  # e.g., "January 18, 2026"
CURRENT_YEAR = datetime.now().year  # e.g., 2026

# Initialize Festival Calendar Service for accurate festival dates
try:
    from festival_api_integration import FestivalCalendarService
    festival_service = FestivalCalendarService(api_provider='calendarific')
    FESTIVAL_SERVICE_AVAILABLE = True
    logger = logging.getLogger("chat-service.multi_agents")
    logger.info("✅ Festival Calendar Service initialized")
except Exception as e:
    FESTIVAL_SERVICE_AVAILABLE = False
    logger = logging.getLogger("chat-service.multi_agents")
    logger.warning(f"⚠️ Festival Calendar Service not available: {e}")

# Format chat agent prompt with current date context
formatted_chat_agent_prompt = chat_agent_prompt.format(
    current_date=CURRENT_DATE,
    current_year=CURRENT_YEAR
)


def message_text(msg) -> str:
    """Text of a message. Gemini 3 models return content as a list of blocks, not a string."""
    return str(getattr(msg, "text", "") or "")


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
CHAT_MODEL_NAME = os.getenv("CHAT_MODEL_NAME", "gemini-3.6-flash")
EXP_MODEL_NAME = os.getenv("EXP_MODEL_NAME", "gemini-3.6-flash")
ITIN_MODEL_NAME = os.getenv("ITIN_MODEL_NAME", "gemini-3.6-flash")
SUM_MODEL_NAME = os.getenv("SUM_MODEL_NAME", "gemini-3.6-flash")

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


def summarize_model_call(state: GraphState):
    """
    Replace older messages with a running summary once the conversation gets long.

    Runs on every user message, but only calls the summarization model when the
    messages that are not summarized yet exceed the token threshold.
    """
    running_summary = state.get("summary")
    summarized_ids = running_summary.summarized_message_ids if running_summary else set()

    # The only system messages in the state are earlier summaries, which
    # running_summary already covers. The agent adds its own prompt separately.
    messages = [
        msg for msg in state["messages"]
        if msg.id not in summarized_ids and not isinstance(msg, SystemMessage)
    ]

    try:
        result = summarize_messages(
            messages,
            running_summary=running_summary,
            # The summary must be plain text, not Gemini's list of content blocks
            model=summarization_model | RunnableLambda(lambda msg: AIMessage(message_text(msg))),
            max_tokens=1000,  # budget for the summary plus the messages kept
            max_tokens_before_summary=1000,
            max_summary_tokens=max_summary_tokens,
        )
    except Exception as e:
        logger.warning(f"⚠️ Summarization failed, continuing with the full conversation: {e}")
        return {}

    if not result.running_summary:
        return {}

    # The agent must always see the user's latest message, even if it was summarized
    kept = list(result.messages)
    latest = next((msg for msg in reversed(messages) if isinstance(msg, HumanMessage)), None)
    if latest and all(msg.id != latest.id for msg in kept):
        kept.append(latest)

    return {
        "messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES)] + kept,
        "summary": result.running_summary,
    }


# Itinerary Agent — handles day-wise itinerary modifications + tools
# Note: Initial plan creation now handled by experience_agent using plan_experience
itinerary_agent = create_react_agent(
    model=model_itin,
    tools=[
        get_day_wise_itinerary_id_name_map,
        get_itinerary_specific_context,
        get_user_profile_data,
        itinerary_agent_response_to_supervisor
    ],
    prompt=itinerary_agent_prompt,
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
    prompt=experience_agent_prompt,
)

# -------------------------------
#  OPTIMIZED CHAT AGENT SETUP (No Redundant Supervisor)
# -------------------------------
# Main chat agent with all tools (replaces supervisor + agent pattern)
chat_agent = create_react_agent(
    model=model_chat,
    tools=[
        internet_access,
        suggest_experience,
        search_accommodations,
        get_user_profile_data,
        get_user_plan_itinerary_status,
        get_day_wise_itinerary_id_name_map,
        get_itinerary_specific_context,
        get_plan_id_name_map,
        get_plan_specific_context,
        assign_to_experience_agent,
        assign_to_itinerary_agent
    ],
    prompt=formatted_chat_agent_prompt,  # ✅ Use formatted prompt with current date
    state_schema=GraphState,
)



# Compile into an optimized app with direct routing
# OPTIMIZATION: Direct edge from START -> summarize -> chat_agent (no supervisor overhead)
# NOTE: create_react_agent returns compiled graphs, we add them as named nodes
def build_app(checkpointer_instance=None):
    """
    Build the LangGraph app with the given checkpointer.
    This allows us to recompile the app after checkpointer initialization.
    """
    return (
        StateGraph(GraphState)
        .add_node("summarize_model_call", summarize_model_call)
        .add_node("chat_agent", chat_agent)
        .add_node("experience_agent", experience_agent)
        .add_node("itinerary_agent", itinerary_agent)
        .add_edge(START, "summarize_model_call")
        .add_edge("summarize_model_call", "chat_agent")  # Direct routing (50% fewer calls)
        .add_edge("experience_agent", "chat_agent")
        .add_edge("itinerary_agent", "chat_agent")
        .compile(checkpointer=checkpointer_instance)
    )

# Initial compilation (without checkpointer)
app = build_app(checkpointer_instance=None)

logger.info("🚀 LangGraph optimizations applied:")
logger.info("  ✅ Removed redundant supervisor (50% fewer API calls)")
logger.info("  ✅ Direct routing to chat agent")


# -------------------------------
# 4. INVOKE FUNCTION (with Error Handling)
# -------------------------------
async def invoke_agent(message, config_for_this_user, trip_context_summary=None):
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
        trip_context_summary (str, optional): Summary of trip context already provided (dates, budget, interests, etc.)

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
    
    # 🗓️ Add verified festival context when user mentions a month or asks about dates
    enhanced_message = message
    if FESTIVAL_SERVICE_AVAILABLE:
        message_lower = message.lower()
        
        # Try to extract month/year from message
        import re
        month_names = ['january', 'february', 'march', 'april', 'may', 'june',
                      'july', 'august', 'september', 'october', 'november', 'december']
        
        detected_month = None
        detected_year = CURRENT_YEAR
        
        # First, check if user mentioned a specific month name
        for i, month_name in enumerate(month_names, 1):
            if month_name in message_lower:
                detected_month = i
                break
        
        # NEW: Check if user mentions specific festivals (map festivals to months)
        festival_month_mapping = {
            'esala perahera': 7,  # July
            'esala poya': 7,      # July
            'perahera': 7,        # Assume Kandy Esala Perahera (most famous)
            'vesak': 5,           # May
            'poson': 6,           # June
            'kandy festival': 7,  # July
        }
        
        if not detected_month:
            for festival_keyword, month_num in festival_month_mapping.items():
                if festival_keyword in message_lower:
                    detected_month = month_num
                    logger.info(f"🎉 Detected festival keyword '{festival_keyword}' → fetching {month_names[month_num-1].title()} festival data")
                    break
        
        # Also check if user is asking about trip context that mentions a month
        if not detected_month and trip_context_summary:
            trip_lower = trip_context_summary.lower()
            for i, month_name in enumerate(month_names, 1):
                if month_name in trip_lower:
                    detected_month = i
                    logger.info(f"� Detected month from trip context: {month_names[i-1].title()}")
                    break
        
        # Fetch festival data if user mentions a month OR festival name
        if detected_month:
            logger.info(f"🗓️ Fetching verified festival dates for {month_names[detected_month-1].title()} {detected_year}...")
            try:
                festivals = festival_service.get_festivals_in_month('LK', detected_year, detected_month)
                if festivals:
                    festival_context = festival_service.format_for_ai_prompt(festivals)
                    enhanced_message = f"{message}\n\n{festival_context}\n\n⚠️ CRITICAL: Use ONLY the verified festival dates listed above when recommending dates in {month_names[detected_month-1].title()}. Do NOT guess or state different dates for these festivals."
                    logger.info(f"✅ Added {len(festivals)} verified festival dates for {month_names[detected_month-1].title()} to context")
                else:
                    logger.info(f"⚠️ No festivals found for {month_names[detected_month-1].title()} {detected_year}")
            except Exception as e:
                logger.warning(f"❌ Failed to fetch festival data: {e}")
        else:
            logger.info("ℹ️ No specific month or festival detected in message")
    
    # 🎯 PHASE 1: ENHANCED CONTEXT ENRICHMENT
    # Auto-detect interests and enrich message with intelligent context
    trip_context = config_for_this_user.get('trip_context')
    
    # 🎯 PHASE 2: CONVERSATION HIGHLIGHTS EXTRACTION
    # Extract key facts from conversation history for better context awareness
    logger.info("🔍 PHASE 2: Starting conversation highlights extraction")
    conversation_highlights_text = ""
    try:
        # Get conversation history from checkpointer (if available)
        thread_id = config_for_this_user.get('thread_id')
        
        # Access global checkpointer (not app.checkpointer which is None from compile time)
        global checkpointer
        
        # Debug logging
        logger.info(f"🔍 Phase 2 check: thread_id={thread_id}")
        logger.info(f"🔍 Global checkpointer type: {type(checkpointer).__name__ if checkpointer else 'None'}")
        
        if thread_id and checkpointer:
            # Get state from checkpointer directly
            config_dict = {"configurable": {"thread_id": thread_id}}
            logger.info(f"🔍 Attempting to get state for thread: {thread_id}")
            
            try:
                # List checkpoints for this thread to get the latest checkpoint
                checkpoints = []
                async for checkpoint_tuple in checkpointer.alist(config_dict):
                    checkpoints.append(checkpoint_tuple)
                
                logger.info(f"🔍 Found {len(checkpoints)} checkpoints for thread")
                
                if checkpoints:
                    # Get the most recent checkpoint (first in list)
                    latest_checkpoint = checkpoints[0]
                    logger.info(f"🔍 Latest checkpoint has {len(latest_checkpoint.checkpoint.get('channel_values', {}).get('messages', []))} messages")
                    
                    # Extract messages from checkpoint
                    messages = latest_checkpoint.checkpoint.get('channel_values', {}).get('messages', [])
                    
                    if messages:
                        # Convert to dict format
                        message_history = []
                        for msg in messages:
                            if hasattr(msg, 'content') and hasattr(msg, 'type'):
                                role = 'user' if msg.type == 'human' else 'assistant'
                                message_history.append({
                                    'role': role,
                                    'content': message_text(msg)
                                })
                        
                        # Extract highlights
                        if len(message_history) > 0:
                            highlights_dict, conversation_highlights_text = get_conversation_context(
                                message_history,
                                max_messages=10
                            )
                            
                            if conversation_highlights_text:
                                logger.info(f"📝 Extracted conversation highlights: {len(highlights_dict)} fact categories")
                            else:
                                logger.info("ℹ️ No highlights extracted (empty result)")
                    else:
                        logger.info("ℹ️ Checkpoint has no messages")
                else:
                    logger.info("ℹ️ No checkpoints found for thread")
                    
            except Exception as state_ex:
                logger.warning(f"⚠️ Error getting state from checkpointer: {state_ex}", exc_info=True)
        else:
            if not thread_id:
                logger.info("ℹ️ No thread_id provided")
            if not checkpointer:
                logger.info("ℹ️ Global checkpointer not initialized yet")
    except Exception as e:
        logger.warning(f"⚠️ Could not extract conversation highlights: {e}", exc_info=True)
    
    if trip_context:
        # NOTE: Interest detection removed - interests should ONLY come from:
        # 1. Validated LLM entity extraction (main.py _extract_trip_entities with evidence check)
        # 2. Explicit user answers to interest questions in conversational flow
        # Auto-guessing interests from keywords led to incorrect personalization.
        
        # Step 2: Enrich message with interests context
        # Extract festival context from enhanced_message if it was added
        festival_ctx = None
        if enhanced_message != message:
            # Festival context was added, extract it
            parts = enhanced_message.split('\n\n')
            if len(parts) > 1:
                festival_ctx = '\n\n'.join(parts[1:])
        
        # Re-enrich with comprehensive context (interests + festivals + conversation highlights)
        enhanced_message, num_blocks = enrich_message_with_context(
            message,
            trip_context,
            festival_context=festival_ctx
        )
        
        # Step 3: Add conversation highlights if available
        if conversation_highlights_text:
            enhanced_message = f"{enhanced_message}\n\n{conversation_highlights_text}"
            num_blocks += 1
            logger.info(f"📝 Added conversation highlights block")
        
        # Step 4: Add semantic memory context from past trips (Phase 3)
        memory_context = config_for_this_user.get("memory_context", [])
        memory_context_text = config_for_this_user.get("memory_context_text", "")
        
        if memory_context:
            try:
                from memory_enrichment import (
                    extract_user_preferences, 
                    generate_memory_summary,
                    should_inject_memory,
                    extract_key_insights
                )
                
                # Check if memories are relevant enough to inject
                if should_inject_memory(memory_context, min_relevance=0.7):
                    preferences = extract_user_preferences(memory_context)
                    memory_summary = generate_memory_summary(preferences, memory_context)
                    
                    if memory_summary:
                        enhanced_message = f"{enhanced_message}\n{memory_summary}"
                        num_blocks += 1
                        
                        # Log insights for debugging
                        insights = extract_key_insights(memory_context)
                        logger.info(
                            f"🧠 Added semantic memory context: "
                            f"{insights.get('total_memories', 0)} memories, "
                            f"{insights.get('high_relevance_count', 0)} high relevance, "
                            f"avg score {insights.get('avg_relevance', 0):.2f}"
                        )
                        if insights.get('destinations_found'):
                            logger.info(f"   Past destinations: {', '.join(insights['destinations_found'])}")
                        if insights.get('interests_found'):
                            logger.info(f"   Known interests: {', '.join(insights['interests_found'])}")
                else:
                    logger.info(f"ℹ️ Semantic memory found but relevance too low (skipped)")
            except Exception as mem_ex:
                logger.warning(f"⚠️ Error enriching with semantic memory: {mem_ex}", exc_info=True)
        
        logger.info(f"✅ Context enrichment complete: {len(trip_context.interests)} interests, {num_blocks} context blocks")
    
    # OPTIMIZATION: Wrap in try-except for robust error handling
    try:
        response = await app.ainvoke(
            {
                "messages": [
                    {"role": "user", "content": enhanced_message},
                ]
            },
            config={"configurable": config_for_this_user},
        )

        logger.info(f"✅ Agent workflow completed successfully")
        
        # DEBUG: Log full response to understand what's being returned
        logger.info(f"🔍 Response structure: {list(response.keys())}")
        logger.info(f"🔍 Number of messages: {len(response.get('messages', []))}")
        
        if response.get('messages'):
            # Find the last user-facing AI message (chat agent's final response)
            # Skip internal agent-to-agent communication
            messages = response['messages']
            raw_llm_response = ""
            
            # Log all messages for debugging
            for i, msg in enumerate(messages):
                msg_type = type(msg).__name__
                content = message_text(msg)
                logger.info(f"🔍 [{i}] type={msg_type}, content_length={len(content)}, preview={content[:80]}...")
            
            # Strategy: Find the LAST AIMessage that doesn't contain ONLY internal keywords
            internal_only_patterns = [
                'supervisor requested a task',
                'task successfully assigned',
                'successfully responded to supervisor'
            ]
            
            # Patterns that indicate agent response labels (need to extract content after them)
            agent_response_patterns = [
                'experience_agent response:',
                'experience_agent response :',
                'itinerary_agent response:',
                'itinerary_agent response :'
            ]
            
            # Patterns to remove from user-facing content
            supervisor_instruction_patterns = [
                'supervisor, please present',
                'please present these changes to the user',
                'in accordance with your system instructions',
                '(tone, style, and persona)'
            ]
            
            for msg in reversed(messages):
                if type(msg).__name__ == 'AIMessage':
                    content = message_text(msg)
                    if content and len(content.strip()) > 0:
                        # Check if this is ONLY internal communication (no user content)
                        is_internal_only = any(pattern in content.lower() for pattern in internal_only_patterns)
                        
                        if is_internal_only:
                            continue
                        
                        # ✅ FIX: If content starts with agent response label, extract the actual content
                        extracted_content = content
                        for pattern in agent_response_patterns:
                            if pattern in content.lower():
                                # Extract everything after the pattern
                                parts = content.split(':', 1)
                                if len(parts) > 1:
                                    extracted_content = parts[1].strip()
                                    logger.info(f"✅ Extracted content after agent label: {extracted_content[:200]}...")
                                break
                        
                        # ✅ NEW: Remove supervisor instructions from the content
                        for sup_pattern in supervisor_instruction_patterns:
                            if sup_pattern in extracted_content.lower():
                                # Split and take everything before the supervisor instruction
                                parts = extracted_content.lower().split(sup_pattern)
                                if len(parts) > 0:
                                    # Find the actual position in original text (case-sensitive)
                                    idx = extracted_content.lower().find(sup_pattern)
                                    if idx > 0:
                                        extracted_content = extracted_content[:idx].strip()
                                        logger.info(f"✂️ Removed supervisor instruction, new content: {extracted_content[:200]}...")
                                break
                        
                        if extracted_content and len(extracted_content.strip()) > 0:
                            raw_llm_response = extracted_content
                            logger.info(f"✅ Found user-facing AI message: {extracted_content[:200]}...")
                            break
            
            # If we only found internal messages, use a friendly fallback
            if not raw_llm_response:
                logger.warning("⚠️ Only found internal agent messages, using enhanced fallback")
                # Check if we extracted any trip info
                if messages and len(messages) > 0:
                    raw_llm_response = "Great! Let's plan your trip. To create the perfect itinerary, I'd love to know more about your preferences and interests!"
                else:
                    raw_llm_response = "I'd be happy to help you plan your trip! Could you tell me more about what you're looking for?"
        else:
            logger.warning("⚠️ No messages in response, using fallback")
            raw_llm_response = "I'm ready to help you plan your trip! Could you tell me more about your preferences?"
        
        logger.info(f"🔍 Final LLM response length: {len(raw_llm_response)} characters")
        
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
            user_profile="Prefers calm, natural, and relaxing places. Interested in nature, scenic views, and wellness activities.",
            trip_context=trip_context_summary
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

