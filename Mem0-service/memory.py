def add_to_memory(memory, model_response: str, user_response: str, user_id, thread_id=None) -> None:
    """
    Store a user-assistant interaction into persistent memory for future recall.

    This function is used to append a conversation turn (user's message and the model's reply) 
    into the memory store, enabling semantic search and context continuity in later interactions.

    Args:
        model_response (str): The AI model's generated reply to the user.
        user_response (str): The user's original message.
        thread_id (str): Unique identifier for the user's conversation thread, 
                         used for scoped memory storage.

    Why:
        Persistent memory allows the system to:
        - Retrieve relevant past interactions via semantic search.
        - Maintain user context across sessions.
        - Personalize responses based on stored preferences.

    Returns:
        None
    """
    try:
        #print("[add_to_memory] memry save triggered")
        # Prepare the conversation turn in the correct format for the memory store.
        messages = [
            {"role": "user", "content": user_response},
            {"role": "assistant", "content": model_response}
        ]

        memory.add(messages, user_id=user_id, run_id=thread_id, infer=True)
        #print("[add_to_memory] memry finished")
    except Exception as e:
        # Log the error for debugging; avoid crashing the app.
        # In production, replace print() with a proper logger.
        print(f"[ERROR] Failed to add messages to memory for thread {thread_id}: {e}")


def search_memory(memory, queries, user_id, thread_id=None):
    """
    Perform a semantic search over stored conversation memory for a given thread.

    This function queries the persistent memory store to find relevant past 
    interactions that match one or more search queries. The results can 
    be used to maintain conversation context, recall prior user preferences, 
    or retrieve specific facts the model has seen before.

    Args:
        queries (List[str]): One or more search phrases to look up in memory. 
                           Supports free-text and semantic similarity search.
        thread_id (str): Unique identifier for the user's conversation thread.

    Why:
        Persistent memory search allows:
        - Dynamic retrieval of relevant past context.
        - More coherent and personalized responses.
        - Reduced need for the user to repeat themselves.

    Returns:
        List[Dict[str, Any]]: Search results containing stored messages and metadata.
    """
    try:
        # Run the semantic search in memory for the given user thread.
        # Using `user_id` ensures the search is scoped to the correct conversation.
        #print("[search_memory]  triggered")

        query_results = {}

        for query in queries:

            result = memory.search(query=query, user_id=user_id, run_id=thread_id, threshold=None) # low threshold , more relevant
            #print(query)
            #print(result)
            #print()
            query_results[query] = extract_memories_with_score(result)
        
        #print("[search_memory]  ended")

        return query_results

    except Exception as e:
        # Log error and return empty results to prevent conversation failure.
        # Replace print() with proper logging in production.
        print(f"[ERROR] Memory search failed for thread {thread_id}: {e}")
        return []
    



def extract_memories_with_score(data, min_score=None):
    memories = []
    for item in data.get("results", []):
        mem = item.get("memory")
        score = item.get("score")

        if not mem:  # Skip if memory is missing or empty
            continue

        # If min_score is set, filter by it
        if min_score is not None:
            if isinstance(score, (int, float)) and score >= min_score:
                memories.append(mem)
        else:
            memories.append(mem)

    return memories