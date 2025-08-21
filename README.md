# AI Travel System – Master README

## Overview

This repository contains a **modular AI-powered travel system** composed of five independently running microservices.  
Each microservice serves a specific role, but together they provide a complete travel planning, recommendation, and conversational assistance experience.

The system is currently **for local testing and development only** — not production-ready.

---

## Architecture

### Microservices

1. **Travel Assistance / Chat Agent Microservice**
   - Core conversational interface for interacting with the user.
   - Manages sessions and conversation threads.
   - Routes user requests to the appropriate service(s) via the **Travel Planner Microservice**.
   - Uses multi-agent LangGraph supervisor architecture.

2. **Travel Planner Microservice**
   - Gateway between the Chat Agent and the other core services.
   - Routes requests and responses.
   - Maintains **stateful storage** of the most recent **itinerary** and **experiences** objects for each user.

3. **Travel Itinerary Microservice**
   - Generates and updates **day-by-day travel itineraries**.
   - Works with **LLM + external sources** for itinerary creation.

4. **Sightseeing Microservice**
   - Suggests and manages **countries, regions, cities, and experiences**.
   - Provides recommendation and update endpoints.

5. **Mem0 Microservice**
   - Handles **conversation history and user profile context**.
   - Provides short-term and long-term memory retrieval using a vector database.

---

## System Flow

1. **User sends a message** to the Chat Agent microservice.
2. **Session & conversation thread** are managed by the Chat Agent.
3. **Chat Agent routes request** to the Travel Planner Microservice.
4. **Travel Planner**:
   - Determines which microservice(s) should handle the request.
   - Forwards the request to **Travel Itinerary**, **Sightseeing**, or **Mem0** as needed.
   - Stores the returned **travel data objects** in its state.
5. **Travel Planner returns** the downstream service response plus any stored travel data objects back to the Chat Agent.
6. **Chat Agent responds to the user** with both a conversational answer and relevant travel information.

---

## Architecture Diagram

```mermaid
flowchart LR
    User[User Client] --> ChatAgent[Travel Assistance / Chat Agent]
    ChatAgent --> Planner[Travel Planner Microservice]
    Planner --> Itinerary[Travel Itinerary Microservice]
    Planner --> Sightseeing[Sightseeing Microservice]
    ChatAgent --> Mem0[Mem0 Microservice]
    Itinerary --> Planner
    Sightseeing --> Planner
    Mem0 --> ChatAgent
    Planner --> ChatAgent
```



---

## Local Development & Testing Setup


> **Note:** This setup is intended for **local development only**. The system is not production-ready. Setup runs all microservices independently for development purposes.

---

## Important Testing Guidelines

1. **Avoid triggering sub-agents during testing**
   - The **Chat Agent Microservice** supervises two sub-agents:
     - **Experience Agent** (for sightseeing/experience updates)
     - **Itinerary Agent** (for itinerary management)
   - These Itinerary Agent is still under testing.  
     **Do not** send queries that would cause the Chat Agent to invoke that.
   - Refer the provided user_smaple_requests.txt for testing.  


2. **Thread ID usage for testing**
   - When sending a **first-time** user request, set:
     ```json
     "thread_id": "None"
     ```
   - When sending **subsequent follow-up requests** in the same conversation thread:
     - Keep the `user_id` the same.
     - Set `thread_id` to the value returned from the **agent’s first response**.
     - Example flow:

       **First request:**
       ```json
       {
         "user_id": "535",
         "thread_id": "None",
         "message": "initial first user message"
       }
       ```
       **Agent response:**
       ```json
       {
         "user_id": "535",
         "thread_id": "51",
         "response": "agent response",
         "prompt_suggestion": [
           "prompt 1 to display on UI",
           "prompt 2 to display on UI",
           "prompt 3 to display on UI",
           "prompt 4 to display on UI"
         ],
         "travel_data_objects": {
           "experiences_object": [],
           "day_wise_itinerary_object": {}
         }
       }
       ```

       **Follow-up request:**
       ```json
       {
         "user_id": "535",
         "thread_id": "51",
         "message": "user reply to agent response"
       }
       ```

       **Another follow-up:**
       ```json
       {
         "user_id": "535",
         "thread_id": "51",
         "message": "user reply to another agent response"
       }
       ```



3. **Environment File Generator And Gemini API Keys**

  - Each microservice requires its own `.env` file containing **Google Gemini API keys**.
  - To simplify setup, we provide a Python script that **automatically generates** the correct `.env` files for each service with placeholder values.
  - From the **root directory** of the project, run:
    ```bash
    python generate_env_files.py
    ```
  - #### 🔑 About the API Keys

    - All API keys in the `.env` files are **Google Gemini API keys**.  
    - You can create them easily using **Google AI Studio**:

    - 🔗 [Google AI Studio](https://aistudio.google.com/)


  - #### 📌 Important – Google Cloud Project Strategy

    - When generating API keys, keep these rules in mind:

      1. **Each Google Gemini API key should belongs to single Google Cloud Project.**
      2. You can create **unlimited API keys per project**, but **rate limits & quotas are shared** between them.
      3. If you create all 12 required API keys in the **same Google Cloud Project**, you'll hit **rate limits** very quickly.
      4. **Best practice:**
          - Create **one separate Google Cloud Project for each API key**.
          - This ensures each key has its **own quota**.
      5. **Google account limits:**
          - One Google account can have **up to 10 unique Google Cloud Projects**.
          - Our services require **12 API keys**.
          - This means you will need **at least two Google accounts** to create enough projects for all keys.


---

## Step-by-Step Setup Instructions

### 1. Create Independent Python Virtual Environments
For each microservice folder:
```bash
python -m venv venv
```
Activate the environment:
```bash
# macOS / Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```
Install dependencies from that microservice’s `requirements.txt`:
```bash
pip install -r requirements.txt
```

---

### 2. Open Separate VS Code Instances
- Open **each microservice folder** in its own VS Code window.
- You will have **5 separate VS Code projects**, each linked to its own Python virtual environment.

---

### 3. Run Each Microservice
With the correct virtual environment activated, run:
```bash
python main.py
```
Each service will run independently as a **FastAPI** app using **uvicorn**.

Example for the **Chat Agent Microservice**:
```python
uvicorn.run(app, host="0.0.0.0", port=8003)
```

---

### 4. Sending Test Requests
- For **initial requests**:
  - Set `"thread_id": "None"`
  - Use `"user_id"` consistently for the same test session.
- For **follow-ups**:
  - Keep the same `"user_id"`.
  - Set `"thread_id"` to the value returned by the first agent response.

---

### 5. Accessing Microservices
All microservices will be available via `localhost` on their assigned ports.  
Example:
- Chat Agent: `http://localhost:8003`
- Other services will have different ports as configured in their respective `main.py`.

---

## Notes
- This setup allows **isolated debugging** of each microservice.
- Avoid sending inputs that invoke the **Experience Agent** or **Itinerary Agent** until their workflows are fully tested.
- Data persistence is local and temporary — restarting a service will reset its state unless otherwise configured.

---


## ⚙️ Multi-Turn Conversation Management

LangGraph provides **built-in multi-turn memory** via:
- `thread_id`: unique identifier for each conversation.
- `checkpointer`: manages persistence of messages across turns (default: `InMemorySaver()`).

By default:
- **Entire conversation history** is saved and sent to the agents on each call.
- When the **Chat Agent** invokes another agent (e.g., `Itinerary Agent`), the *entire history* is passed along as well.

This is **okay for development**, but it becomes problematic in **production**.

---

## 🚨 The Context Window Problem

LLMs have a **token context window** (e.g., 16K, 128K, or 200K tokens).  
Every turn of conversation adds to this history. Over time:
- The **conversation history grows very large**.
- Eventually, the **context window is exceeded**.
- Important details may be truncated or dropped.
- Agents spend tokens reprocessing irrelevant old messages.

In production, this leads to:
- **Wasted compute costs**.
- **Slower responses**.
- **Loss of continuity** in conversations.

---

## ✅ Production Strategy: Summarization-Based Memory

Instead of sending the full raw history every time, we compress older turns into **summaries** using a dedicated LLM.  

### How it works
1. **Short-term memory**  
   - Keep the most recent `N` turns verbatim (e.g., last 3–5 exchanges).
2. **Long-term memory**  
   - Once history exceeds a threshold (by turn count or token count),  
     pass old messages through a **summarization LLM**.
   - Replace the raw history with a **running summary**.
   - Store the summary in `context` alongside the fresh turns.
3. **Hybrid recall (optional)**  
   - For more detail, integrate a **vector store** to retrieve specific past facts.

### Benefits
- Keeps **conversation alive indefinitely** without hitting token limits.
- Ensures agents always see a **compressed but coherent view** of history.
- Reduces **costs** and improves **latency** in production.

---

## 🛠 Development vs. Production

### Development (current)
- Uses LangGraph’s **default memory** (`InMemorySaver`) with `thread_id`.
- Every agent receives the **entire conversation history** each call.
- Good for **debugging and iteration**.

### Production (planned)
- Introduce **SummarizationNode** (or custom summarization logic).
- Summarize conversation after:
  - **N turns**, or
  - **Token threshold** (e.g., >4K tokens).
- Agents receive:
  - Latest turns in full detail.
  - A running summary of earlier context.