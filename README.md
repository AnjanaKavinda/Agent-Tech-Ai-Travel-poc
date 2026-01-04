# AI Travel System – Master README

## 📚 **Quick Links**

- **[📖 Complete Documentation Index](./docs/INDEX.md)** - All documentation organized by category
- **[🚀 Quick Start Guide](./docs/setup/QUICK_START_GUIDE.md)** - Get started in 15 minutes
- **[⚡ Optimization Summary](./docs/optimization/OPTIMIZATION_SUMMARY.md)** - Latest performance improvements
- **[🧪 Test Suite](./tests/INDEX.md)** - All tests organized by category
- **[📋 Project Organization Rules](./PROJECT_ORGANIZATION_RULES.md)** - File organization guidelines

---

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
   - Forwards the request to **Travel Itinerary** or **Sightseeing** as needed.
   - Stores the returned **travel data objects** in its state.
5. **Travel Planner returns** the downstream service response plus any stored travel data objects back to the Chat Agent.
6. **Chat Agent responds to the user** with both a conversational answer and relevant travel information.

---

## Local Development & Testing Setup


> **Note:** This setup is intended for **local development only**. The system is not production-ready. Setup runs all microservices independently for development purposes.

---

## Important Testing Guidelines

1. **Thread ID usage for testing**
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
- Data persistence is local and temporary — restarting a service will reset its state unless otherwise configured.

---


## ⚙️ Multi-Turn Conversation Management

LangGraph provides **built-in multi-turn memory** via:
- `thread_id`: unique identifier for each conversation.
- `checkpointer`: manages persistence of messages across turns (default: `InMemorySaver()`).

---



# Understanding TPM, RPM, and API Keys for LLM Usage

When working with third-party LLM providers , API usage is governed by **rate limits**. The two most important limits are:

---

## 🔹 Tokens Per Minute (TPM)
- **Definition**: The maximum number of tokens (input + output combined) that can be processed per minute.
- **What is a token?** Roughly 4 characters in English. For example:
  - `"Hello world"` → 2 tokens  
  - A 1,000-word essay → ~750 tokens
- **Why it matters**: If we exceed the TPM limit, further requests will be rejected or throttled.

**Example**:  
If our plan allows **90k TPM**:
- We could send **9 requests of 10k tokens each**, or  
- **90 requests of 1k tokens each** per minute.  
Anything beyond that will fail.

---

## 🔹 Requests Per Minute (RPM)
- **Definition**: The maximum number of individual API calls allowed per minute.
- **Why it matters**: Even if requests are small, we cannot exceed this cap.

**Example**:  
If our plan allows **3,500 RPM**:
- We can make up to 3,500 separate API calls per minute.  
- If we try 4,000 calls (even tiny ones), we’ll hit the limit and get blocked.

---

## ⚖️ How TPM and RPM Work Together
Both limits apply at the same time:
- Large prompts/outputs → hit **TPM** first  
- Many small requests → hit **RPM** first  

Providers enforce both simultaneously, and whichever cap is hit first blocks further requests.



## ❌ Why a Single API Key Is Insufficient
Our system has **multiple microservices**, and each service:
- Makes its own LLM API calls.
- Has varying workloads (some may generate long outputs, others make many small requests).

If **all microservices share one API key**:
1. **Shared bottleneck** – All requests contribute to the same TPM and RPM pool. One heavy service can block others.  
2. **No isolation** – We can’t attribute or control usage per service. Debugging “who hit the limit” becomes impossible.  
3. **Scalability issues** – As traffic grows, a single key will quickly exhaust limits.  
4. **Operational risk** – If the shared key is rate-limited or suspended, all microservices fail together.


## Solutions

- **Separate API keys per microservice**  
  Each microservice uses its own API key, meaning it has an isolated TPM/RPM quota pool.  
  This prevents one service from starving the others.

- **Track usage per request**  
  Each service should:
  - Count tokens (input + output) for every request.
  - Count the number of requests sent per minute.
  - Compare usage against the allowed TPM/RPM for that API key.

- **Request queuing & retries**  
  When near the limit, queue or delay new requests to avoid hitting the cap.  
  Use retry logic with exponential backoff.

- **Load distribution**  
  Distribute requests intelligently across the minute instead of sending them all at once,  
  so that spikes don’t exceed RPM/TPM.

- **Monitoring & observability**  
  Log TPM and RPM usage per microservice.  
  Set alerts if a service consistently approaches its limits.

- **Scaling**  
  If traffic grows, request higher limits from the provider or allocate additional API keys  

---