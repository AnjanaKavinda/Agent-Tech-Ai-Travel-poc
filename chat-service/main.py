# main.py
from fastapi import FastAPI
from multi_agents import invoke_agent
from typing import Dict
from agent_prompts_schemas import ChatResponse, ChatInput
from utility_funcs import call_get_updated_state, connect_database_and_get_a_thread_id, save_conversation_thread_to_db, fetch_conversation_thread_from_db
app = FastAPI()

# Global temp state storage for all users
session_states: Dict[str, dict] = {}

def get_or_create_user_session(user_id):
    if user_id not in session_states:
        session_states[user_id] = {
            "thread_id": None,
            "conversation_thread_history": None,
            "user_config": {
                "user_id" : user_id,
                "thread_id" : None,
                "experiences": None,
                "itinerary": None,
            }
        }
    return session_states[user_id]

@app.post("/chat_service/message", response_model=ChatResponse)
async def send_chat_message(chat_input: ChatInput):

    # Conversation Thread Handling Notes:
    #
    # - There is a separate microservice endpoint responsible for populating a user's previous
    #   conversation thread whenever the user switches between old threads.
    #
    # - This endpoint:
    #     * Receives the user ID and the old conversation thread ID.
    #     * Fetches the conversation history associated with that thread ID for the user.
    #     * Sends the conversation history back to the client.
    #
    # - The client then populates and displays the fetched conversation history.
    #
    # - After the history is loaded, any new user message is sent to the /chat_service/message endpoint, along with:
    #     * User ID
    #     * Thread ID
    #     * User message text
    #
    # - When a user switches to an old thread or starts a new conversation thread,
    #   the current conversation history and related metadata — which are maintained
    #   in the global state of the /chat_service/message microservice endpoint — are saved to the database.
    #
    # - For a new conversation thread:
    #     * There is no need to populate the global state.
    #     * The user ID, new thread ID, and user message text are sent directly to the /chat_service/message endpoint.
    #
    # - For an old conversation thread:
    #     * The global state is populated with the conversation history and metadata
    #       for the selected old thread ID.

    # Session: A time period user is connected (online) with the client app.
    # During a session, user can start new conversation threads or switch between old threads.
    
    user_id = chat_input.user_id
    thread_id = chat_input.thread_id  # Can be None for new thread
    message = chat_input.message


    # 1. User session not in global state → new session or fresh start
    if user_id not in session_states:
        if thread_id == "None":
            print("New conversation thread for this user - fresh global state")
            session_states[user_id] = get_or_create_user_session(user_id)
            # Assign a new thread ID (simulate DB thread creation) # NOTE that this thread id must be global unique thread id in table
            new_thread_id = connect_database_and_get_a_thread_id()
            session_states[user_id]['thread_id'] = new_thread_id
            session_states[user_id]['conversation_thread_history'] = []
            session_states[user_id]['user_config']['thread_id'] = new_thread_id
        else:
            print("Old conversation thread selected, fetch from DB")
            # Dummy placeholder: fetch conversation history and user config from DB
            # Replace with real DB call
            db_record = fetch_conversation_thread_from_db(user_id, thread_id)
            if db_record is None:
                raise Exception("Thread not found for user")
            session_states[user_id] = get_or_create_user_session(user_id)

            session_states[user_id]['thread_id'] = thread_id
            session_states[user_id]['conversation_thread_history'] = db_record['conversation_history']
            session_states[user_id]['user_config'] = db_record['user_config']



    else:
        # 2. User session exists - check if thread switched or new thread started
        current_thread_id = session_states[user_id]['thread_id']

        if thread_id == current_thread_id:
            print("Continuing the same thread - nothing special to do")
            pass

        elif thread_id == "None":
            print("New conversation thread started in same session")
            # Save current thread to DB before resetting global state
            save_conversation_thread_to_db(
                user_id=user_id,
                thread_id=current_thread_id,
                conversation_history=session_states[user_id]['conversation_thread_history'],
                user_config=session_states[user_id]['user_config']
            )
            # Reset global state for new thread
            new_thread_id = connect_database_and_get_a_thread_id()
            session_states[user_id]['thread_id'] = new_thread_id
            session_states[user_id]['conversation_thread_history'] = []
            session_states[user_id]['user_config']['thread_id'] = new_thread_id

        elif thread_id != current_thread_id:
            print("User switched to a different old thread")
            # Save current thread's conversation + config to DB
            save_conversation_thread_to_db(
                user_id=user_id,
                thread_id=current_thread_id,
                conversation_history=session_states[user_id]['conversation_thread_history'],
                user_config=session_states[user_id]['user_config']
            )
            # Load requested thread from DB
            db_record = fetch_conversation_thread_from_db(user_id, thread_id)
            if db_record is None:
                raise Exception(status_code=404, detail="Thread not found for user")
            session_states[user_id]['thread_id'] = thread_id
            session_states[user_id]['conversation_thread_history'] = db_record['conversation_history']
            session_states[user_id]['user_config'] = db_record['user_config']

    # TODO: Implement cleanup of the global state when a user session ends.
    # This should include:
    #   1. Persisting the user's state to the database.
    #   2. Clearing the user's state from the global in-memory state store.

    # 3. Now send user message to multi-agent LLM system
    user_session = session_states[user_id]
    thread_id = user_session["thread_id"]
    user_config = user_session["user_config"]

    #print(f" user id {user_id}  thread id {user_session["thread_id"]}  user_config  {user_config}")
    #print(f" user id {user_id}  thread id {user_session["thread_id"]} ")


    raw_llm_response, prompt_list = await invoke_agent(message, user_config)

    # 4. Append user message and agent response to conversation history in global state
    user_session['conversation_thread_history'].append({
        "user": message,
        "agent": raw_llm_response
    })

    # 5. Update user_config
    updated_config, travel_data_objects = await call_get_updated_state(user_id, user_config)
    user_session['user_config'] = updated_config

    # 6. Return response
    return ChatResponse(
        user_id = user_id,
        thread_id = thread_id,
        response=raw_llm_response,
        prompt_suggestion=prompt_list,
        travel_data_objects = travel_data_objects
    )



if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)