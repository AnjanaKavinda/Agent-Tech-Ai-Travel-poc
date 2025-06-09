from fastapi import FastAPI, Depends, HTTPException, status, Request
from pydantic import BaseModel
import os
import json
from typing import Dict, Optional, List
from jose import jwt, JWTError
from fastapi.security import OAuth2PasswordBearer
import httpx # Keep httpx for other internal service calls if InternalHttpClient uses it


# Import Google Gemini SDK
from google import genai
from google.genai import types

#  shared.utils.logging and shared.clients.http are available
from shared.utils.logging import setup_logging
from shared.clients.http import InternalHttpClient
setup_logging("Chat-Service")
import logging
logger = logging.getLogger(__name__)
app = FastAPI(title="Chat Service")

# --- JWT Configuration (copied from auth-service for consistency) ---
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "super-secret-secret-key-change-this-in-production")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth_service/login")

# --- Internal Service URLs ---
# These should point to your mock services during development
TRAVEL_PLANNER_SERVICE_URL = os.getenv("TRAVEL_PLANNER_SERVICE_URL", "http://localhost:8004")
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://localhost:8005")
# GEMINI_API_URL is no longer directly used for generate_content with the SDK
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "") # Leave empty for Canvas to provide at runtime
client = genai.Client(api_key="GEMINI_API_KEY")

travel_planner_client = InternalHttpClient(base_url=TRAVEL_PLANNER_SERVICE_URL)
user_service_client = InternalHttpClient(base_url=USER_SERVICE_URL)


# --- Temporary Session State (In-memory for demonstration) ---
# In a production environment, consider a more robust, distributed state management
# solution like Redis, a dedicated session store, or a database, especially for
# multi-instance deployments.
# Key: user_id, Value: {"preferences": {...}, "current_itinerary": {...}, "chat_history": [...]}
session_states: Dict[str, Dict] = {}

# --- Dependency to validate JWT and get user_id ---
async def get_current_user_id(token: str = Depends(oauth2_scheme)) -> str:
    """
    Validates the JWT from the Authorization header and extracts the user_id.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("user_id")
        if user_id is None:
            raise credentials_exception
        return user_id
    except JWTError:
        raise credentials_exception

# --- Request Models ---
class ChatInput(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str = ""
    itinerary: Optional[dict] = None # Renamed for clarity and consistency with doc

# --- LLM Interaction Function ---
async def call_gemini_llm(
    current_chat_history: List[Dict],
    current_session_state: Dict
) -> Dict:
    """
    Calls the Google Gemini LLM using the Python SDK to understand user intent and extract entities.
    Leverages system_instruction and response_schema for structured JSON output.
    """

    system_instruction_content = f"""
    You are an AI travel assistant. Your goal is to understand user intent from their messages
    and extract relevant entities to help plan, modify, or manage travel itineraries and preferences.
    You should respond with a structured JSON object according to the provided schema.

    Current user session state:
    Preferences: {json.dumps(current_session_state.get('preferences', {}))}
    Current Itinerary: {"Exists" if current_session_state.get('current_itinerary') else "None"}

    Based on the conversation history and the current user message, determine the primary 'action'
    and extract all relevant entities.

    Possible 'action' values are:
    - 'plan_trip': User wants to create a new itinerary.
    - 'modify_itinerary': User wants to change an existing itinerary (likely the one in session).
    - 'update_preferences': User wants to update their travel preferences.
    - 'save_itinerary': User explicitly asks to save the current itinerary.
    - 'generic_query': User is asking a general question not related to planning/modifying/saving.
    - 'user_feedback': User is providing feedback.

    For 'plan_trip', extract 'destination', 'dates', 'budget', 'num_people', 'focus'.
    For 'modify_itinerary', identify specific changes.
    For 'update_preferences', extract new preferences as a JSON object (e.g., {{"dietary": "vegetarian", "budget": "moderate"}}).
    For 'save_itinerary', identify if they refer to the current session's itinerary or a specific ID.
    For 'generic_query' or 'user_feedback', provide a conversational response directly in the 'query' or 'feedback_text' field.

    Example for update_preferences: {{"action": "update_preferences", "preferences_to_update": {{"dietary": "vegetarian", "budget": "moderate"}}}}
    Example for plan_trip: {{"action": "plan_trip", "destination": "Paris", "dates": "September 10th, 2025", "budget": "$1500", "num_people": 2, "focus": "food-focused"}}
    """

    response_schema = {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "enum": ["plan_trip", "modify_itinerary", "update_preferences", "save_itinerary", "generic_query", "user_feedback"]},
            "destination": {"type": "STRING", "nullable": True},
            "dates": {"type": "STRING", "nullable": True},
            "budget": {"type": "STRING", "nullable": True},
            "num_people": {"type": "INTEGER", "nullable": True},
            "focus": {"type": "STRING", "nullable": True},
            "preferences_to_update": {
                "type": "OBJECT",
                "additionalProperties": True,
                "nullable": True
            },
            "itinerary_id_to_save": {"type": "STRING", "nullable": True},
            "query": {"type": "STRING", "nullable": True},
            "feedback_text": {"type": "STRING", "nullable": True}
        },
        "required": ["action"],
        "propertyOrdering": [
            "action",
            "destination",
            "dates",
            "budget",
            "num_people",
            "focus",
            "preferences_to_update",
            "itinerary_id_to_save",
            "query",
            "feedback_text"
        ]
    }

    try:
        # Call the Gemini model using the SDK
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=current_chat_history,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction_content,
                candidate_count=1,
                max_output_tokens=500,
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=response_schema
            )
        )

        # Access the text from the response
        if response.candidates and response.candidates[0].content and \
           response.candidates[0].content.parts and \
           response.candidates[0].content.parts[0].text:
            json_string = response.candidates[0].content.parts[0].text
            logger.info(f"LLM Raw JSON Response: {json_string}")
            parsed_json = json.loads(json_string)
            return parsed_json
        else:
            logger.error(f"Unexpected LLM response structure: {response}")
            return {"action": "generic_query", "query": "I'm sorry, I couldn't understand your request."}
    except Exception as e:
        logger.error(f"An error occurred during LLM call: {e}", exc_info=True)
        # Check for specific SDK exceptions if needed, e.g., genai.APIError
        return {"action": "generic_query", "query": "I'm currently experiencing technical difficulties. Please try again later."}


@app.post("/chat_service/message", response_model=ChatResponse)
async def send_chat_message(
    chat_input: ChatInput,
    current_user_id: str = Depends(get_current_user_id),
    token: str = Depends(oauth2_scheme)
):
    logger.info(f"Received message from user {current_user_id}: {chat_input.message}")

    # Initialize session state for the user if it doesn't exist
    if current_user_id not in session_states:
        session_states[current_user_id] = {
            "preferences": {},
            "current_itinerary": None,
            "chat_history": [] # Initialize chat history for multi-turn
        }

    user_session = session_states[current_user_id]
    response_text = ""
    itinerary_to_return = None

    try:
        # Append the current user message to the chat history before sending to LLM
        user_session["chat_history"].append({"role": "user", "parts": [{"text": chat_input.message}]})

        # --- Call LLM for intent extraction and context understanding ---
        # Pass the entire chat history to the LLM
        structured_intent = await call_gemini_llm(
            user_session["chat_history"], # Pass the full history
            user_session # Pass current session state for context in prompt
        )
        logger.info(f"LLM determined intent for {current_user_id}: {structured_intent}")

        action = structured_intent.get("action", "generic_query")

        if action == "plan_trip":
            # Call user-service to retrieve user's stored preferences
            try:
                user_preferences_response = await user_service_client.get(
                    f"/user_service/preferences",
                    headers={"Authorization": f"Bearer {token}"}
                )
                # Update session preferences with fetched ones
                user_session["preferences"] = user_preferences_response.get("preferences", {})
                logger.info(f"Retrieved user preferences for {current_user_id}: {user_session['preferences']}")
            except Exception as e:
                logger.warning(f"Could not retrieve user preferences for {current_user_id}: {e}. Proceeding without them.")

            # Send user's message and retrieved preferences to travel-planner-service
            payload = {
                "user_id": current_user_id,
                "user_message": chat_input.message, # Keep original message for travel planner
                "user_preferences": user_session["preferences"],
                "intent": structured_intent # Pass the structured intent from LLM
            }
            travel_planner_response = await travel_planner_client.post(
                "/plan/generate",
                json=payload
            )
            logger.info(f"Travel planner response: {travel_planner_response}")

            if travel_planner_response.get("itinerary_object"):
                # Update temporary session state with the new itinerary
                user_session["current_itinerary"] = travel_planner_response["itinerary_object"]
                response_text = f"Your itinerary is ready! Here's a summary: {travel_planner_response.get('itinerary_summary', 'No summary provided.')}"
                itinerary_to_return = user_session["current_itinerary"]
            elif travel_planner_response.get("status") == "processing":
                response_text = "I've passed your request to the travel planner. It's generating your itinerary now."
            else:
                response_text = "I'm having trouble generating your itinerary. Please try again."

        elif action == "modify_itinerary":
            if user_session["current_itinerary"]:
                # Pass the current itinerary from session state for modification
                # Also pass the original user message and LLM's structured intent
                payload = {
                    "user_id": current_user_id,
                    "user_message": chat_input.message, # Keep original message for travel planner
                    "user_preferences": user_session["preferences"], # Include preferences for context
                    "current_itinerary": user_session["current_itinerary"], # Pass the existing itinerary
                    "intent": structured_intent # Pass the structured intent from LLM
                }
                travel_planner_response = await travel_planner_client.post(
                    "/plan/generate", # travel-planner-service handles modification via this endpoint
                    json=payload
                )
                logger.info(f"Travel planner modification response: {travel_planner_response}")

                if travel_planner_response.get("itinerary_object"):
                    # Update temporary session state with the modified itinerary
                    user_session["current_itinerary"] = travel_planner_response["itinerary_object"]
                    response_text = f"I've updated your itinerary! Here's the new summary: {travel_planner_response.get('itinerary_summary', 'No summary provided.')}"
                    itinerary_to_return = user_session["current_itinerary"]
                else:
                    response_text = "I couldn't modify your itinerary as requested. Please try rephrasing."
            else:
                response_text = "I don't have an active itinerary to modify. Please ask me to plan a new trip first."

        elif action == "update_preferences":
            new_preferences = structured_intent.get("preferences_to_update", {})
            if new_preferences:
                # Merge new preferences with existing session preferences
                user_session["preferences"].update(new_preferences)
                try:
                    # Call user-service to persist updated preferences
                    await user_service_client.put(
                        "/user_service/preferences",
                        json={"preferences": user_session["preferences"]},
                        headers={"Authorization": f"Bearer {token}"}
                    )
                    response_text = "Your preferences have been updated and saved."
                except Exception as e:
                    logger.error(f"Error updating user preferences in user-service: {e}")
                    response_text = "Your preferences have been updated in this session, but I couldn't save them permanently. Please try again later."
            else:
                response_text = "I didn't detect any specific preferences to update. Can you tell me more?"

        elif action == "save_itinerary":
            if user_session["current_itinerary"]:
                # In a real scenario, the LLM might extract an itinerary_id_to_save
                # if the user refers to a previously generated itinerary.
                # For now, we assume it's the current session's itinerary.
                itinerary_to_save = user_session["current_itinerary"]
                try:
                    # Call user-service to save the itinerary
                    save_response = await user_service_client.post(
                        "/user_service/itineraries", # Assuming this endpoint exists for saving
                        json={"user_id": current_user_id, "itinerary": itinerary_to_save},
                        headers={"Authorization": f"Bearer {token}"}
                    )
                    if save_response.get("status") == "success":
                        response_text = "Your current itinerary has been successfully saved!"
                    else:
                        response_text = "I encountered an issue saving your itinerary. Please try again."
                except Exception as e:
                    logger.error(f"Error saving itinerary to user-service: {e}")
                    response_text = "Sorry, I couldn't save your itinerary at the moment due to an internal error."
            else:
                response_text = "There's no active itinerary in our conversation to save."

        elif action == "user_feedback":
            feedback_text = structured_intent.get("feedback_text", chat_input.message)
            response_text = f"Thank you for your feedback: '{feedback_text}'. We appreciate it!"
            # In a real app, you might log this feedback to a separate system or database.

        else: # generic_query
            # For generic queries, the LLM itself should provide the conversational response.
            # The 'query' field in the structured_intent will contain the LLM's direct answer.
            response_text = structured_intent.get("query", "I'm processing your request. How can I help you further?")


    except HTTPException:
        # Re-raise HTTPExceptions (e.g., 401 from JWT validation, 500 from service errors)
        raise
    except Exception as e:
        logger.error(f"An unexpected error occurred in send_chat_message: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not process your request due to an internal service error."
        )

    # Append the model's response to the chat history
    # For structured responses, we might append the generated text or a summary.
    # For simplicity, we'll append the 'response_text' that is returned to the user.
    user_session["chat_history"].append({"role": "model", "parts": [{"text": response_text}]})

    return ChatResponse(response=response_text, itinerary=itinerary_to_return)

if __name__ == "__main__":
    import uvicorn
    # For local development, ensure environment variables are set or defaults are appropriate
    # Example:
    # os.environ["JWT_SECRET_KEY"] = "your_dev_secret_key"
    # os.environ["TRAVEL_PLANNER_SERVICE_URL"] = "http://localhost:8004"
    # os.environ["USER_SERVICE_URL"] = "http://localhost:8005"
    # os.environ["GEMINI_API_KEY"] = "YOUR_GEMINI_API_KEY" # Replace with your actual key
    uvicorn.run(app, host="0.0.0.0", port=8003)
