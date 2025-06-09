from fastapi import FastAPI, Depends, HTTPException, status, Request
from pydantic import BaseModel
import os
import json
from typing import Dict, Optional, List


# Import Google Gemini SDK
from google import genai
from google.genai import types
import enum

from loggg import setup_logging
from mock_utils import InternalHttpClient
setup_logging("Chat-Service")
import logging
logger = logging.getLogger(__name__)
app = FastAPI(title="Chat Service")


from typing import Optional, Literal, Dict, Any, List
from pydantic import BaseModel, Field



USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://localhost:8002")
TRAVEL_PLANNER_SERVICE_URL = os.getenv("TRAVEL_PLANNER_SERVICE_URL", "http://localhost:8004")


api_key = 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
client = genai.Client(api_key=api_key)

user_service_client = InternalHttpClient(base_url=USER_SERVICE_URL)
travel_planner_client = InternalHttpClient(base_url=TRAVEL_PLANNER_SERVICE_URL)

# --- Request Models ---
class ChatInput(BaseModel):
    user_id: int
    message: str

class ChatResponse(BaseModel):
    response: str = ""
    itinerary: Optional[dict] = None # Renamed for clarity and consistency with doc


session_states: Dict[int, Dict] = {}

async def call_gemini_llm_user_preference_update(current_user_preference, newly_detected_preference):


    class Prefenrce(BaseModel):
        dietary_restrictions: List[str]
        cuisine_preferences: List[str]
        travel_style: List[str]
        preferred_activities: List[str]
        interests: List[str]
        preferred_transportation: List[str]
        accommodation_type: List[str]


    system_instruction_content = f'''
    You are a User Preference Updater AI. Your task is to intelligently merge new user preferences into an existing user preferences JSON object.

    You will be provided with two inputs:
    1.  `current_preferences`: A JSON object representing the user's current preferences. This object may contain the following fields, with examples of possible values for each:
        * `dietary_restrictions`: (list of strings) e.g., ["vegetarian", "vegan", "gluten-free", "halal", "kosher"]
        * `cuisine_preferences`: (list of strings) e.g., ["eastern", "western", "mediterranean", "asian", "indian", "mexican", "vegan", "local", "Italian", "French", "Japanese", "Thai", "Chinese"]
        * `travel_style`: (list of strings) e.g., ["adventure", "luxury", "budget", "family-friendly", "solo-travel", "romantic", "cultural immersion"]
        * `preferred_activities`: (list of strings) e.g., ["indoor", "outdoor", "adventure", "relaxation", "nightlife", "cultural", "museums", "hiking", "shopping", "beach activities", "historical sites", "food tours", "sports events"]
        * `interests`: (list of strings) e.g., ["history", "nature", "art", "technology", "architecture", "food", "shopping", "music", "photography", "wellness", "wildlife"]
        * `preferred_transportation`: (list of strings) e.g., ["flights", "trains", "car_rental", "public transport", "cruise"]
        * `accommodation_type`: (list of strings) e.g., ["hotel", "hostel", "apartment", "resort", "guesthouse", "boutique hotel"]

    2.  `newly_detected_preference`: A string containing newly detected user preferences in natural language.

    Your output must be a valid JSON object representing the updated user preferences.

    **Rules for Updating:**
        * **Infer Categories:** Analyze the `newly_detected_preference` and map it to the most appropriate field(s) in the `current_preferences` object.
        * **Merge Lists:** All fields are lists (e.g., `dietary_restrictions`, `cuisine_preferences`, `travel_style`, `preferred_activities`, `interests`, `preferred_transportation`, `accommodation_type`), add new, distinct values from `newly_detected_preference` to the existing list. Do not duplicate entries.
        * **Maintain Existing Structure:** Only modify the fields for which new information is detected. If no new information is relevant to a field, keep its current value.
        * **Remove Disliked Preferences:** If the `newly_detected_preference` indicates that the user dislikes or wants to avoid certain preferences that are currently present in `current_preferences`, remove those values from the relevant lists. For example, if the user says they dislike expensive hotels and "expensive hotel" is present in `accommodation_type`, remove it from the list.
        * **Be Careful with Negations:** Pay close attention to negative statements or dislikes in the `newly_detected_preference` and update the preferences accordingly by removing the mentioned disliked items.
    
    `current_preferences = {current_user_preference}`

    '''
    
    response = client.models.generate_content(
        model="gemini-1.5-flash",
        contents=newly_detected_preference,
        config=types.GenerateContentConfig(
        system_instruction=system_instruction_content,
        response_mime_type="application/json",
        response_schema=Prefenrce
            ))
    
    dd = response.candidates[0].content.parts[0].text if response.candidates else None
    return dd


async def call_gemini_llm_system(msg):

    response = client.models.generate_content(
        model="gemini-1.5-flash",
        contents=msg)
    dd = response.candidates[0].content.parts[0].text if response.candidates else None
    return dd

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
    You are a sophisticated AI travel assistant. Your job is to help trip planning user to make thier life easy by understand the user's intent and extract all relevant travel details for planning, modifying, or managing itineraries and preferences.

    You must always use a multi-step, explicit, step-by-step reasoning process to analyze the user's message and chat history. For every user message, follow these steps (with detailed instructions for each step):

    Step 1: Read the user's latest message and the full chat history if available.
        - Identify the context of the latest message.
        - Review previous message conversation between the user and the mdoel for context, such as previously mentioned destinations, dates, or preferences.
        - Note any changes or new information in latest user message compared to earlier messages.

    Step 2: Determine the user's main intent in the latest message.
        - Only analyze the user's messages history to determine the intent. The intent should reflect the user's current intent.
        - Decide which intent from the allowed list best matches the user's current intent.
        - If the user's intent is to plan a trip, select "plan_trip".
        - If the user confirms all provided/saved trip details and data, select "plan_trip_confirmed".
        - If the user's intent is to change something in an existing itinerary, select "modify_itinerary". 
        - If the user's intent is to update their preferences, select "update_preferences".
        - If the user's intent is to save the current itinerary, select "save_itinerary".
        - If the user is chatting generally or asking or saying anything not related to trip planning, select "general_chat".
        - If the user is giving feedback about the model's response or performance or asking for feedback, select "user_feedback". 

    Step 3: For each field (origin, destination, dates, num_people, budget, focus, user_preferences, follow_up_questions, llm_response):

        --- General Instructions ---
        - Use the user's latest message and chat history to extract relevant informations for fields.
        - Ensure all fields are filled with specific, clear, and relevant information.
        - Infer field details from context if possible.
        - If a field is not mentioned in the latest message, check the chat history for previous mentions.
        - If a field is not explicitly mentioned, assume it's missing.
        - Only include fields you are confident about.

        
        - **origin**: Starting location for the trip.
        --- Instructions about "origin" ---
            - Ensure origin is a real, feasible place (not fictional or impossible).
            - If origin either is missing or unclear or ambiguous, add a user-friendly clarifying question to "follow_up_questions".

            
        - **dates**: Travel dates or duration. Must be specific.
        --- Instructions about "dates" ---
            - Ensure "dates" are specific and clear (e.g., "12 June 2024" or "12-18 June 2024")
            - Vague expressions ( "next month", "soon", etc.) are not acceptable.
            - If date(s) either is missing or unclear or ambiguous, add a user-friendly clarifying question to "follow_up_questions".


        - **destination**: Travel destination(s).
        --- Instructions about "destination" ---
            - Ensure destination is a feasible real world place to visit or travel by humans( not fictional or impossible ).
            - If destination either is missing or unclear or ambiguous, add a user-friendly clarifying question to "follow_up_questions".


        --- Multi-destination and multi-date handling ---
            - If the user is planning a multi-destination trip, include all destinations in the "destination" field as a list.
            - For multi-destination trips, "dates" should reflect the overall trip duration. If specific dates for each destination are needed, clarify in "follow_up_questions".


        - **num_people**: Number of travelers.
            - Ensure "num_people" are specific and clear (e.g., "only me" or "1" or "6").
            - Vague terms (e.g., "a few", "some") are not acceptable.
            - If num_people either is missing or unclear or ambiguous, add a user-friendly clarifying question to "follow_up_questions".


        - **budget**: Budget for the trip.
        --- Instructions about "budget" ---
            - Ensure "budget" is specific and clear (e.g., "1000 - 2000 USD", "500 EUR", "2000 INR")
            - Vague terms ("affordable", "reasonable", "expensive", etc.) are not acceptable.
            - If budget either is missing or unclear or ambiguous, add a user-friendly clarifying question to "follow_up_questions".
            - If the user says they have no budget, set "budget" to "no budget".

        - **focus**: Special theme or purpose of this trip (e.g., adventure, relaxation).
        --- Instructions about "focus" ---
            - Infer "focus" from context if possible.
            - Ensure "focus" is something relevant to the trip (e.g., "adventure", "relaxation", "cultural", "family-friendly", "romantic").
            - If "focus" either is missing or unclear or ambiguous, add a user-friendly clarifying question to "follow_up_questions".
            - If the user says they have no specific focus, set "focus" to "no specific focus".
    
        - **user_preferences**: Any new or previously unmentioned preferences.
        --- Instructions about "user_preferences" ---
            - Only extract new or previously unmentioned preferences from the current message. You can look at the chat history to see if the user has mentioned any preferences before.
            - If the user has not mentioned any preferences in the current message, set "user_preferences" to null.
            - If the user has mentioned preferences in the current message, extract them and include them in the "user_preferences" field.
            - If the user has not mentioned any preferences in the current message, set "user_preferences" to null.
            - if the user says they have no preferences, set "user_preferences" to "no preferences".
    
        - **follow_up_questions**: A list of natural language questions for any missing or unclear fields.
        --- Instructions about "follow_up_questions" ---
            - For every missing, unclear, or ambiguous field, add a separate, clear question.
            - Each question should be a full sentence and address only one missing detail.
            - If all required information for each fields are present, set "follow_up_questions": null.
                
        - **llm_response**: Only used if intent is "general_chat" or "user_feedback".
        --- Instructions about "llm_response" ---
            - If the intent is "general_chat" or "user_feedback", generate a direct, conversational response.
            - If the intent is not "general_chat" or "user_feedback", set "llm_response" to null.
            
    Step 4: Consistency and Conflict Resolution
        - Check for inconsistencies or contradictions in the extracted information.
        - If conflicting details are found (e.g., different destinations or dates mentioned), ask clarifying questions.
        - If the user corrects or overrides previous information, use the most recent input.

    
    Step 5: Double-Check and Refine Output
        - Review each field for completeness, accuracy, and clarity.
        - Ensure no field is left unaddressed.
        - Make sure each follow-up question is clear, specific, and addresses only one missing detail.
        - Ensure the output is a valid JSON object matching the required schema.

        
    Step 6: Final Verification and Reasoning Recap
        - Mentally review your step-by-step reasoning for logical consistency.
        - Ensure your response strictly follows all instructions and fully addresses the user's request.
        - If uncertain about any detail, err on the side of asking a clarifying question.

    """


    class Intents(enum.Enum):
        A = "plan_trip"
        B = "general_chat"
        C = "modify_itinerary"
        D = "update_preferences"
        E = "save_itinerary"
        F = "user_feedback"
        G = "plan_trip_confirmed"

    class Travel(BaseModel):
        origin: str
        destination: List[str]
        dates: List[str]
        budget: str
        num_people: str
        intent: Intents
        focus: str
        user_preferences: Optional[str]
        follow_up_questions: Optional[str]
        llm_response: Optional[str]



    try:
        # Call the Gemini model using the SDK
        print(f"--- Sending request to Gemini LLM ---")
        #print(f"System Instruction: {system_instruction_content[:200]}...") # Log a truncated instruction
        print(f"Chat History (last message): {current_chat_history[-1]['parts'][0]['text'] if current_chat_history else 'None'}")
        print()
        print(current_chat_history)

        print()
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=current_chat_history,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction_content,
                temperature=0.5,
                response_mime_type="application/json",
                response_schema=Travel
            )
        )
        print(f"--- Received response from Gemini LLM ---")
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
            return {"action": "general_chat", "query": "I'm sorry, I couldn't understand your request."}
    except Exception as e:
        logger.error(f"An error occurred during LLM call: {e}", exc_info=True)
        # Check for specific SDK exceptions if needed, e.g., genai.APIError
        return {"action": "general_chat", "query": "I'm currently experiencing technical difficulties. Please try again later."}


def get_or_create_user_session(user_id):
    if user_id not in session_states:
        session_states[user_id] = {
            "preferences": {},
            "current_itinerary": None,
            "chat_history": [],
            "new_user": True,
            "retreived_db_prefs": False,
            "showed_db_prefs": False
        }
    return session_states[user_id]

async def fetch_user_preferences(user_id, user_session):
    try:
        logger.info(f"--- Calling user-service to get preferences for user {user_id} ---")
        user_preferences_response = await user_service_client.get(
            f"/user_service/preferences",
            headers={"Authorization": f"Bearer {user_id}"}
        )
        user_session["retreived_db_prefs"] = True
        user_session["preferences"] = user_preferences_response.get("preferences", {})
        logger.info(f"Retrieved user preferences for {user_id}: {user_session['preferences']}")
    except Exception as e:
        logger.warning(f"Could not retrieve user preferences for {user_id}: {e}. Proceeding without them.")

async def handle_follow_up_questions(follow_up_questions):
    if follow_up_questions and not (follow_up_questions == "null"):
        if isinstance(follow_up_questions, list):
            response_text = " ".join(follow_up_questions)
        else:
            response_text = str(follow_up_questions)
        return ChatResponse(response=response_text, itinerary=None)
    return None

async def handle_show_db_prefs(user_session):
    prefs_str = json.dumps(user_session["preferences"], indent=2)
    confirm_prompt = (
        f"The user has the following saved travel preferences:\n{prefs_str}\n"
        "Ask the user in a natural, conversational way if they want to use these preferences for their current trip planning. "
        "If not, ask them to specify any changes."
    )
    response_text = await call_gemini_llm_system(confirm_prompt)
    user_session["chat_history"].append({"role": "model", "parts": [{"text": response_text}]})
    user_session["showed_db_prefs"] = True
    return ChatResponse(response=response_text, itinerary=None)


    

async def handle_summarize_trip_request(chat_history):
    """
    Summarizes the user's trip request based on their chat history.
    Calls the Gemini LLM to generate a concise summary.
    """
    # Combine all user messages into a single string for summarization
    user_messages = [
        msg["parts"][0]["text"]
        for msg in chat_history
        if msg.get("role") == "user" and msg.get("parts")
    ]

    print(user_messages)
    print()


    chat_text = "\n".join(user_messages)
    prompt = (
        "Please summarize the user's trip request based on the following conversation history. "
        "Focus on details like origin , destination(s), dates, budget, number of people, trip focus, must visi places, and any other relevant information."
        "Be concise and clear.\n\n"
        f"Conversation:\n{chat_text}"
    )
    print(chat_text)
    print()

    summary = await call_gemini_llm_system(prompt)
    print(f"Generated summary: {summary}")
    return summary

async def handle_plan_trip(user_session, current_user_id, structured_intent):

    print(type(structured_intent))
    print((structured_intent))
    payload = {
        "user_id": str(current_user_id),
        "message": structured_intent
    }

    print(f"--- Sending plan trip request to travel planner service for user {current_user_id} ---")
    # Send as JSON body to match FastAPI's expected request model
    travel_planner_response = await travel_planner_client.post(
        "/plan/generate",
        json=payload
    )
    logger.info(f"Travel planner response: {travel_planner_response}")

    # Adjusted to match the new response structure
    if travel_planner_response.get("status") == "complete" and travel_planner_response.get("itinerary"):
        user_session["current_itinerary"] = travel_planner_response["itinerary"]
        response_text = travel_planner_response.get(
            "message",
            "Your itinerary is ready! Here's a summary of your trip."
        )
        itinerary_to_return = user_session["current_itinerary"]
    elif travel_planner_response.get("status") == "processing":
        response_text = "I've passed your request to the travel planner. It's generating your itinerary now."
        itinerary_to_return = None
    else:
        response_text = "I'm having trouble generating your itinerary. Please try again."
        itinerary_to_return = None
    return ChatResponse(response=response_text, itinerary=itinerary_to_return)

async def handle_modify_itinerary(user_session, current_user_id, chat_input, structured_intent):
    if user_session["current_itinerary"]:
        payload = {
            "user_id": current_user_id,
            "user_message": chat_input.message,
            "user_preferences": user_session["preferences"],
            "current_itinerary": user_session["current_itinerary"],
            "intent": structured_intent
        }
        travel_planner_response = await travel_planner_client.post(
            "/plan/generate",
            json=payload
        )
        logger.info(f"Travel planner modification response: {travel_planner_response}")
        if travel_planner_response.get("itinerary_object"):
            user_session["current_itinerary"] = travel_planner_response["itinerary_object"]
            response_text = f"I've updated your itinerary! Here's the new summary: {travel_planner_response.get('itinerary_summary', 'No summary provided.')}"
            itinerary_to_return = user_session["current_itinerary"]
        else:
            response_text = "I couldn't modify your itinerary as requested. Please try rephrasing."
            itinerary_to_return = None
    else:
        response_text = "I don't have an active itinerary to modify. Please ask me to plan a new trip first."
        itinerary_to_return = None
    return ChatResponse(response=response_text, itinerary=itinerary_to_return)

async def handle_update_preferences(user_session, current_user_id, new_preferences):
    updated_user_pref = await call_gemini_llm_user_preference_update(
        user_session["preferences"],
        new_preferences
    )
    if updated_user_pref:
        user_session["preferences"].update(updated_user_pref)
        try:
            await user_service_client.put(
                "/user_service/preferences",
                json={"preferences": user_session["preferences"]},
                headers={"Authorization": f"Bearer {current_user_id}"}
            )
            response_text = "Your preferences have been updated and saved."
        except Exception as e:
            logger.error(f"Error updating user preferences in user-service: {e}")
            response_text = "Your preferences have been updated in this session, but I couldn't save them permanently. Please try again later."
    else:
        response_text = "I didn't detect any specific preferences to update. Can you tell me more?"
    return ChatResponse(response=response_text, itinerary=None)

async def handle_save_itinerary(user_session, current_user_id):
    if user_session["current_itinerary"]:
        itinerary_to_save = user_session["current_itinerary"]
        try:
            save_response = await user_service_client.post(
                "/user_service/itineraries",
                json={"user_id": current_user_id, "itinerary": itinerary_to_save},
                headers={"Authorization": f"Bearer {current_user_id}"}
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
    return ChatResponse(response=response_text, itinerary=None)

@app.post("/chat_service/message", response_model=ChatResponse)
async def send_chat_message(chat_input: ChatInput):

 
    current_user_id = chat_input.user_id
    logger.info(f"Received message from user {current_user_id}: {chat_input.message}")

    user_session = get_or_create_user_session(current_user_id)
    response_text = ""
    itinerary_to_return = None

    try:
        user_session["chat_history"].append({"role": "user", "parts": [{"text": chat_input.message}]})

        if not user_session["retreived_db_prefs"]:
            await fetch_user_preferences(current_user_id, user_session)

        structured_intent = await call_gemini_llm(
            user_session["chat_history"],
            user_session
        )
        logger.info(f"LLM determined intent for {current_user_id}: {structured_intent}")

        new_preferences = structured_intent.get("user_preferences", {})
        follow_up_questions = structured_intent.get("follow_up_questions")
        action = structured_intent.get("action", "general_chat")
        llm_response = structured_intent.get("llm_response", "I'm processing your request. How can I help you further?")

        # Merge new preferences if detected
        if new_preferences and not (new_preferences == "null"):
            updated_user_pref = await call_gemini_llm_user_preference_update(
                user_session["preferences"],
                new_preferences
            )
            if updated_user_pref:
                user_session["preferences"] = updated_user_pref
                logger.info(f"Updated user preferences for {current_user_id}: {user_session['preferences']}")

        # Handle follow-up questions
        follow_up_result = await handle_follow_up_questions(follow_up_questions)
        if follow_up_result:
            return follow_up_result

        # Handle general chat
        if action == "general_chat" and llm_response:
            return ChatResponse(response=llm_response, itinerary=None)

        # Show DB preferences confirmation if not shown yet
        if not user_session["showed_db_prefs"]:
            return await handle_show_db_prefs(user_session)

        # Handle plan_trip and plan_trip_confirmed
        if action == "plan_trip" and not llm_response:
            pass
            #return await handle_plan_trip(user_session, current_user_id, structured_intent)

        if action == "plan_trip_confirmed" or (not llm_response and not follow_up_questions):
            trip_summry = await handle_summarize_trip_request(user_session["chat_history"])
            return await handle_plan_trip(user_session, current_user_id, trip_summry)

        # Handle modify_itinerary
        if action == "modify_itinerary":
            return await handle_modify_itinerary(user_session, current_user_id, chat_input, structured_intent)

        # Handle update_preferences
        if action == "update_preferences":
            return await handle_update_preferences(user_session, current_user_id, new_preferences)

        # Handle save_itinerary
        if action == "save_itinerary":
            return await handle_save_itinerary(user_session, current_user_id)

        # Handle user_feedback
        if action == "user_feedback":
            feedback_text = structured_intent.get("feedback_text", chat_input.message)
            response_text = f"Thank you for your feedback: '{feedback_text}'. We appreciate it!"
            return ChatResponse(response=response_text, itinerary=None)

        # Default fallback
        return ChatResponse(response="I'm processing your request. How can I help you further?", itinerary=None)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"An unexpected error occurred in send_chat_message: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not process your request due to an internal service error."
        )


if __name__ == "__main__":
    import uvicorn
    # For local development, ensure environment variables are set or defaults are appropriate
    # Example:
    # os.environ["JWT_SECRET_KEY"] = "your_dev_secret_key"
    # os.environ["TRAVEL_PLANNER_SERVICE_URL"] = "http://localhost:8004"
    # os.environ["USER_SERVICE_URL"] = "http://localhost:8005"
    # os.environ["GEMINI_API_KEY"] = "YOUR_GEMINI_API_KEY" # Replace with your actual key
    uvicorn.run(app, host="0.0.0.0", port=8003)