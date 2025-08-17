# Travel Assistance / Chat Agent Microservice

This microservice serves as the **core conversational interface** of the AI travel system. It provides a **chat agent endpoint** that interacts directly with the user client, handling:
- **Session & conversation thread management**
- **Multi-agent orchestration** via LangGraph supervisor architecture
- Integration with other microservices for itinerary and experience management

The service is **stateful**, tracking:
- User sessions
- Multiple conversation threads
- Conversation history for each thread

---

## Overview

### Conversation Handling
1. **Receive User Request**
   - User messages are sent to a single chat endpoint.
   - Each request is associated with an active session and conversation thread.

2. **Conversation & Session Management**
   - Tracks all active conversation threads for each user.
   - Supports:
     - Switching between old threads
     - Continuing existing threads
     - Starting new threads

3. **Route Request to Multi-Agent System**
   - LangGraph supervisor manages multiple specialized agents:
     - **Experience Agent**:
       - Updates user’s travel plan.
       - Interacts with the **Sightseeing Microservice**.
       - Has dedicated tools for experience management.
     - **Itinerary Agent**:
       - Manages day-wise itineraries.
       - Interacts with the **Travel Itinerary Microservice**.
       - Has its own set of tools.

4. **Context Retrieval**
   - Instead of appending the entire history to every request, a **Mem0 Microservice** is used to:
     - Retrieve only conversation context relevant to the current thread.
     - Retrieve user profile context relevant to the conversation.
   - Context is provided to the appropriate agent(s) for generating a response.

5. **Return Response**
   - Final agent response is returned to the user along with any additional travel data objects.
   - Conversation history is updated and stored.

---

## Internal Data Model (State)

For each `user_id`:

| Key | Description |
| --- | ----------- |
| `thread_id` | Active conversation thread ID per user |
| `conversation_thread_history` | Stored messages per conversation thread |
| `user_config` | A custom Dict of conversation metadata |

---

## Notes
- **Multi-Agent System**:
  - Supervisor agent routes tasks between specialized agents.
  - Common tools available to all agents, plus agent-specific tools.
- **Mem0 Integration**:
  - Two endpoints in Mem0 service:
    - **Save** conversation history and context.
    - **Get** relevant context for current thread.
  - Vector database integration for storing long-term conversation vectors.
- **Statefulness**:
  - Fully persistent session and thread tracking.
  - Ability to resume any past conversation thread seamlessly.
- **External Service Dependencies**:
  - Travel Planner Microservice
  - Sightseeing Microservice
  - Travel Itinerary Microservice
  - Mem0 Microservice

---

## UI Integration Considerations
- **Thread Switching**:
  - UI must allow users to select old threads or create new ones.
- **Live Context Updates**:
  - Context retrieval happens dynamically per message.
- **Conversation Display**:
  - UI should display both agent responses and associated travel data objects.
- **Agent Transparency**:
  - Optional UI feature to show which agent handled each part of the conversation.
