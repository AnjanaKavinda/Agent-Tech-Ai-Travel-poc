"""
Example integration of FollowUpGenerator with chat-service

This file demonstrates how to integrate the intelligent follow-up question
generator into the existing chat service workflow.
"""

from typing import Dict, Any, Optional, List
from datetime import date
from follow_up_generator import FollowUpGenerator, TripPlanningContext


# ===========================
# Session State Enhancement
# ===========================

def enhance_session_state():
    """
    Add follow-up generator to session state.
    
    In main.py, update _ensure_user_session():
    """
    example_session_state = {
        "user_config": {},
        "current_thread_id": None,
        "conversation_thread_history": [],
        "last_interaction": None,
        # ADD THIS:
        "follow_up_generator": FollowUpGenerator(),  # Track trip planning context
    }
    return example_session_state


# ===========================
# Entity Extraction from LLM
# ===========================

async def extract_trip_entities_from_message(message: str, llm_model) -> Dict[str, Any]:
    """
    Use LLM to extract trip planning entities from user message.
    
    This should be called BEFORE the main agent invocation to extract
    structured information for the follow-up generator.
    
    Args:
        message: User's message text
        llm_model: The chat LLM model (from multi_agents.py)
        
    Returns:
        Dictionary of extracted entities
    """
    extraction_prompt = f"""Extract trip planning information from this message. Return ONLY valid JSON.

Message: "{message}"

Extract any of these fields if mentioned (use null for missing):
{{
  "destination": "city/country name",
  "origin": "departure city",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "budget": number,
  "budget_currency": "USD/EUR/etc",
  "num_travelers": number,
  "accommodation_type": "hotel/hostel/airbnb",
  "interests": ["culture", "food", "adventure"],
  "dietary_restrictions": ["vegetarian", "vegan", "gluten-free"],
  "activity_pace": "relaxed/moderate/packed"
}}

Return ONLY the JSON object, no explanation."""

    try:
        response = await llm_model.ainvoke(extraction_prompt)
        import json
        # Parse JSON from response
        content = response.content if hasattr(response, 'content') else str(response)
        # Try to extract JSON from markdown code blocks
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()
        
        entities = json.loads(content)
        
        # Convert date strings to date objects
        if entities.get('start_date'):
            try:
                entities['start_date'] = date.fromisoformat(entities['start_date'])
            except:
                entities['start_date'] = None
        
        if entities.get('end_date'):
            try:
                entities['end_date'] = date.fromisoformat(entities['end_date'])
            except:
                entities['end_date'] = None
        
        return entities
    except Exception as e:
        print(f"Entity extraction error: {e}")
        return {}


# ===========================
# Enhanced Message Handler
# ===========================

async def handle_message_with_followup(
    user_id: str,
    message: str,
    session_state: Dict[str, Any],
    llm_model,
    agent_invoke_func
) -> Dict[str, Any]:
    """
    Enhanced message handler that includes follow-up question generation.
    
    This replaces/enhances the main message handling logic in /message endpoint.
    
    Args:
        user_id: User identifier
        message: User's message text
        session_state: Current session state for this user
        llm_model: The chat LLM model
        agent_invoke_func: Function to invoke the main agent
        
    Returns:
        Response dictionary with agent_response and optional follow_up_questions
    """
    
    # Get or create follow-up generator
    if "follow_up_generator" not in session_state:
        session_state["follow_up_generator"] = FollowUpGenerator()
    
    generator = session_state["follow_up_generator"]
    
    # Step 1: Extract trip entities from message
    extracted_entities = await extract_trip_entities_from_message(message, llm_model)
    
    # Step 2: Update trip planning context
    generator.update_context_from_message(message, extracted_entities)
    
    # Step 3: Check if user is asking about trip planning
    message_lower = message.lower()
    is_trip_planning = any(keyword in message_lower for keyword in [
        'trip', 'travel', 'plan', 'visit', 'vacation', 'holiday', 
        'itinerary', 'destination', 'book', 'fly'
    ])
    
    # Step 4: Invoke main agent as usual
    agent_response = await agent_invoke_func(message, session_state)
    
    # Step 5: Generate follow-up questions if needed
    follow_up_questions = []
    needs_followup = False
    
    if is_trip_planning:
        # Check completion status
        completion = generator.get_completion_percentage()
        is_ready = generator.is_ready_for_planning()
        
        if not is_ready:
            # Missing required information
            follow_up_questions = generator.generate_follow_up_questions(max_questions=2)
            needs_followup = True
        elif completion < 70:
            # Have required but missing recommended
            follow_up_questions = generator.generate_follow_up_questions(max_questions=1)
            needs_followup = True
        
        # Add context summary if we have some information
        if completion > 20:
            context_summary = generator.generate_confirmation_summary()
        else:
            context_summary = None
    else:
        context_summary = None
    
    # Step 6: Validate before calling planner service
    if is_trip_planning and generator.is_ready_for_planning():
        is_valid, validation_errors = generator.validate_for_planner_service()
        
        if not is_valid:
            # Return validation errors instead of calling planner
            return {
                "agent_response": agent_response,
                "validation_errors": validation_errors,
                "follow_up_questions": [],
                "trip_context": context_summary,
                "ready_for_planning": False
            }
    
    # Step 7: Build response
    response = {
        "agent_response": agent_response,
        "follow_up_questions": follow_up_questions if needs_followup else [],
        "trip_context": context_summary if is_trip_planning else None,
        "ready_for_planning": is_ready if is_trip_planning else False,
        "completion_percentage": generator.get_completion_percentage() if is_trip_planning else 0
    }
    
    return response


# ===========================
# Planner Service Integration
# ===========================

async def call_planner_with_context(
    generator: FollowUpGenerator,
    service_client,
    user_id: str
) -> Dict[str, Any]:
    """
    Call travel planner service with validated trip context.
    
    This should replace direct planner calls in agent_tools.py
    
    Args:
        generator: FollowUpGenerator instance with trip context
        service_client: ServiceClient instance for HTTP calls
        user_id: User identifier
        
    Returns:
        Planner service response
    """
    
    # Validate context first
    is_valid, errors = generator.validate_for_planner_service()
    if not is_valid:
        return {
            "success": False,
            "error": "Invalid trip context",
            "validation_errors": errors
        }
    
    # Convert to planner request format
    planner_request = generator.to_planner_request()
    planner_request["user_id"] = user_id
    
    try:
        # Call planner service
        response = await service_client.post_json(
            path="/plan",
            json=planner_request,
            timeout=120.0,  # Longer timeout for complex trips
            retries=3
        )
        
        return {
            "success": True,
            "data": response
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# ===========================
# Integration into main.py
# ===========================

def integration_guide():
    """
    Step-by-step guide to integrate into main.py
    """
    
    steps = """
    INTEGRATION STEPS:
    
    1. Import FollowUpGenerator in main.py:
       ```python
       from follow_up_generator import FollowUpGenerator
       ```
    
    2. Enhance _ensure_user_session() to include generator:
       ```python
       def _ensure_user_session(user_id: str):
           if user_id not in session_states:
               session_states[user_id] = {
                   "user_config": {},
                   "current_thread_id": None,
                   "conversation_thread_history": [],
                   "last_interaction": _dt.datetime.now(tz=_dt.timezone.utc),
                   "follow_up_generator": FollowUpGenerator(),  # ADD THIS
               }
       ```
    
    3. In /message endpoint, BEFORE invoking agent (around line 330):
       ```python
       # Extract trip entities
       from chat_integration_example import extract_trip_entities_from_message
       
       generator = session_states[user_id]["follow_up_generator"]
       
       # Extract and update context
       try:
           from multi_agents import model_chat  # Your chat model
           entities = await extract_trip_entities_from_message(
               payload.message, 
               model_chat
           )
           generator.update_context_from_message(payload.message, entities)
       except Exception as e:
           print(f"Entity extraction error: {e}")
       ```
    
    4. AFTER agent invocation, add follow-up logic (around line 360):
       ```python
       # Check if trip planning and generate follow-ups
       message_lower = payload.message.lower()
       is_trip_planning = any(kw in message_lower for kw in 
           ['trip', 'travel', 'plan', 'visit', 'vacation', 'itinerary'])
       
       follow_up_questions = []
       if is_trip_planning and not generator.is_ready_for_planning():
           follow_up_questions = generator.generate_follow_up_questions(max_questions=2)
       ```
    
    5. Update response to include follow-ups:
       ```python
       return {
           "thread_id": thread_id,
           "response": agent_response_text,
           "follow_up_questions": follow_up_questions,  # ADD THIS
           "trip_context_complete": generator.is_ready_for_planning() if is_trip_planning else None,
       }
       ```
    
    6. In agent_tools.py, update plan_experience() to use validation:
       ```python
       async def plan_experience(config, user_preferences=[], ...):
           # Get generator from session
           user_id = config.get('configurable', {}).get('user_id')
           generator = session_states[user_id]["follow_up_generator"]
           
           # Validate before calling planner
           is_valid, errors = generator.validate_for_planner_service()
           if not is_valid:
               return {
                   "error": "Missing required trip information",
                   "validation_errors": errors,
                   "follow_up_questions": generator.generate_follow_up_questions()
               }
           
           # Use generator context for planner request
           planner_request = generator.to_planner_request()
           # ... rest of planner call
       ```
    
    TESTING:
    
    1. Start with incomplete message:
       "I want to plan a trip to Paris"
       
       Expected: Agent responds + follow-up questions about dates, travelers
    
    2. Provide more info:
       "From June 1 to June 5, 2 people"
       
       Expected: Updated context + follow-ups about budget, interests
    
    3. Complete information:
       "Budget is $2000, interested in culture and food"
       
       Expected: Confirmation summary + ready to plan
    
    4. Trigger planning:
       "Yes, create the itinerary"
       
       Expected: Call to planner service with validated context
    """
    
    return steps


# ===========================
# Example Usage
# ===========================

if __name__ == "__main__":
    print(integration_guide())
    
    # Example conversation flow
    print("\n=== EXAMPLE CONVERSATION FLOW ===\n")
    
    generator = FollowUpGenerator()
    
    # Turn 1
    print("User: I want to visit Tokyo")
    generator.update_context_from_message(
        "I want to visit Tokyo",
        {"destination": "Tokyo"}
    )
    print(f"Ready: {generator.is_ready_for_planning()}")
    print(f"Follow-ups: {generator.generate_follow_up_questions()}\n")
    
    # Turn 2
    print("User: From March 10 to March 15")
    generator.update_context_from_message(
        "From March 10 to March 15",
        {
            "start_date": date(2024, 3, 10),
            "end_date": date(2024, 3, 15)
        }
    )
    print(f"Ready: {generator.is_ready_for_planning()}")
    print(f"Follow-ups: {generator.generate_follow_up_questions()}\n")
    
    # Turn 3
    print("User: Just me, solo travel")
    generator.update_context_from_message(
        "Just me, solo travel",
        {"num_travelers": 1}
    )
    print(f"Ready: {generator.is_ready_for_planning()}")
    print(f"Completion: {generator.get_completion_percentage():.0f}%")
    print(f"Follow-ups: {generator.generate_follow_up_questions()}\n")
    
    # Turn 4 - Confirm
    print("Summary:")
    print(generator.generate_confirmation_summary())
    
    is_valid, errors = generator.validate_for_planner_service()
    print(f"\nValid for planning: {is_valid}")
    if is_valid:
        print("\nPlanner request:")
        import json
        print(json.dumps(generator.to_planner_request(), indent=2, default=str))
