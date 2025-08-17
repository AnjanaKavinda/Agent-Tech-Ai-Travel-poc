# Mem0 Microservice

This microservice manages **conversation context and user profile context** for the AI travel system.  
It is built on top of the **Mem0 memory management framework**, providing persistent storage and retrieval of relevant conversational data.

The service exposes two main endpoints:
- **Save Endpoint** — Stores conversation history, user profile details, and other context data.
- **Get Endpoint** — Retrieves only the **relevant context** for the active conversation thread (not the entire history).

---

## Overview

### Save Endpoint
1. **Receive Context to Store**
   - Conversation messages
   - User ID and Thread ID


2. **Vectorize and Store**
   - Data is transformed into vector embeddings for semantic search.
   - Stored in the **vector database** for efficient retrieval.

3. **Persistent Storage**
   - Supports long-term storage of multiple conversation threads per user.
   - Can store both short-term and long-term memory entries.

---

### Get Endpoint
1. **Receive Retrieval Request**
   - Semantic search queries
   - Includes identifiers for:
     - `user_id`
     - Active conversation thread

2. **Contextual Search**
   - Uses vector similarity search to find **only the relevant context** to the current conversation.
   - Filters out unrelated history and threads.

3. **Return Context**
   - Returns user conversation history and profile information related to the active thread.
   - Optimized to keep prompt size small for downstream agents.

---

## Notes
- **Optimized Context Retrieval**:
  - Avoids sending full history to agents.
  - Only thread-specific relevant data is returned.
- **Vector Database Integration**:
  - Enables semantic search for context matching.
- **Supports Multiple Conversation Threads**:
  - Each thread is independent and can be retrieved on demand.
- **Integration Points**:
  - **Chat Agent Microservice**: Uses the `get` endpoint to retrieve thread-specific context.
  - Can be used by other microservices for context-aware processing.

---

## UI Integration Considerations
- **Thread Selection**:
  - UI must provide a way for the user to switch between threads, triggering relevant context retrieval.
- **Privacy Controls**:
  - Ability for users to clear stored conversations or profile data on demand.
