Here’s a **production-ready README** for your new **Sightseeing Microservice**, rewritten from the ground up to match your current codebase (real Google Places v1 + Gemini integration, no mocks, stateful design).

---

# 🗺️ Sightseeing Microservice (Production)

## Overview

The **Sightseeing Microservice** is responsible for discovering, describing, and enriching travel experiences (countries → regions → cities → experiences) using **real-world data** from **Google Places API v1** and **Google Gemini LLM**.

It provides three fully functional API endpoints:

| Endpoint                        | Description                                                                                                                                                 |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`POST /search`**              | Retrieves real sightseeing places for a given city using Google Places Text Search.                                                                         |
| **`POST /suggest_experiences`** | Uses Gemini LLM to generate name→description recommendations from free-text user queries.                                                                   |
| **`POST /plan_experiences`**    | Generates or updates a hierarchical travel dataset (countries, regions, cities, experiences) using Gemini LLM, then verifies coordinates via Google Places. |

A lightweight in-memory cache and per-user state are used in the MVP; Redis can be added for distributed scaling.

---

## 🧩 Architecture & Workflow

### 1️⃣ Search Endpoint (`/search`)

**Purpose:** Fetch sightseeing candidates for a city.

**Flow:**

1. Receive request `{ city, prefs, limit }`.
2. Build a text query (e.g. `tourist attractions in Paris vegan`).
3. Call **Google Places v1 Text Search** with pagination and rate-limit pacing.
4. Normalize results into `Item` objects:

   ```json
   {
     "id": "ChIJLU7jZClu5kcR4PcOOO6p3I0",
     "title": "Eiffel Tower",
     "lat": 48.85837,
     "lng": 2.29448,
     "tags": ["sightseeing", "tourist_attraction", "rating:4.7"]
   }
   ```
5. Cache for `CACHE_TTL_SEC` seconds (default 300).

---

### 2️⃣ Suggest Endpoint (`/suggest_experiences`)

**Purpose:** Generate real-world attraction descriptions using Gemini.

**Flow:**

1. Accepts `{ user_id, queries[] }`.
2. Sends queries to **Gemini 2.5 Flash** with a carefully engineered prompt (`prompts/suggest.txt`).
3. Returns a pure JSON dictionary:

   ```json
   {
     "Eiffel Tower": "An iconic iron landmark offering panoramic views of Paris.",
     "Louvre Museum": "The world’s largest art museum, home to the Mona Lisa."
   }
   ```

This output is used by the Planner Service to build human-readable daily itineraries.

---

### 3️⃣ Plan Experiences Endpoint (`/plan_experiences`)

**Purpose:** Build or update the user’s travel experience dataset.

**Flow:**

1. Accepts a request with user preferences, considerations, and optional add/remove instructions.
2. Invokes Gemini with the **structured JSON generator prompt** (`prompts/structured_gen.txt`).
3. Gemini returns a full nested structure:

   ```
   Country → Regions → Cities → Experiences
   ```
4. Extract all `fixed_location=true` experiences and enrich them with **real coordinates** from Google Places.
5. Re-apply any necessary consistency updates:

   * Remove invalid coords (set `fixed_location=false`).
   * Update coordinates and metadata.
6. Return:

   * `raw_response` (full enriched dataset)
   * `summarized_response` (IDs + coords stripped for UI display)
   * `updates` (diff between previous and new datasets)

---

## ⚙️ Environment Variables

| Variable                       | Description                                         |
| ------------------------------ | --------------------------------------------------- |
| `GOOGLE_MAPS_API_KEY`          | API key for Google Places v1 Text Search            |
| `GEMINI_GENERATE_KEY`          | Gemini API key for structured dataset generation    |
| `GEMINI_SUGGEST_KEY`           | Gemini API key for experience suggestion            |
| `REQUEST_TIMEOUT_SECS`         | (Optional) Timeout per request, default 10 s        |
| `CACHE_TTL_SEC`                | (Optional) Cache TTL in seconds, default 300        |
| `GOOGLE_PAGINATION_DELAY_SECS` | (Optional) Delay between paged calls, default 1.2 s |

---

## 📦 Project Structure

```
sightseeing/
├── main.py                # FastAPI entrypoint, routes, orchestrations
├── utils.py               # Shared helpers (cache, Places, diff, etc.)
└── prompts/
    ├── structured_gen.txt # Gemini prompt for plan_experiences
    └── suggest.txt        # Gemini prompt for suggest_experiences
```

---

## 🚀 Running Locally

### 1️⃣ Set up env vars

Create a `.env` file:

```
GOOGLE_MAPS_API_KEY=YOUR_GOOGLE_PLACES_KEY
GEMINI_GENERATE_KEY=YOUR_GEMINI_KEY_FOR_DATASET
GEMINI_SUGGEST_KEY=YOUR_GEMINI_KEY_FOR_SUGGESTIONS
```

### 2️⃣ Install deps

```bash
pip install fastapi uvicorn httpx google-genai python-dotenv
```

### 3️⃣ Run the service

```bash
uvicorn sightseeing.main:app --reload --port 8004
```

### 4️⃣ Health check

```bash
curl http://localhost:8004/health
```

---

## 🧠 Prompt Loading Mechanism

Prompts are externalized for versioning:

```python
from pathlib import Path
def load_prompt(name):
    base = Path(__file__).parent / "prompts"
    return (base / f"{name}.txt").read_text(encoding="utf-8")

SYSTEM_PROMPT = load_prompt("structured_gen")
SUGGEST_PROMPT = load_prompt("suggest")
```

This design allows future prompt tuning without redeploying the app.

---

## 🧱 Tech Stack

| Layer            | Technology                         |
| ---------------- | ---------------------------------- |
| Web Framework    | FastAPI                            |
| HTTP Client      | httpx (async)                      |
| LLM              | Google Gemini 2.5 Flash            |
| Place Data       | Google Places API v1               |
| Caching          | In-memory TTL (Redis-ready)        |
| Concurrency      | asyncio                            |
| Deployment Ready | Docker / Google Cloud Run / Render |

---

## 🧩 Data Flow Summary

```
[ User / Planner Service ]
          │
          ▼
   ┌──────────────────────┐
   │ Sightseeing Service  │
   │ ├── /search          │──► Google Places API
   │ ├── /suggest_exp...  │──► Gemini LLM (prompt :suggest)
   │ └── /plan_exp...     │──► Gemini LLM (prompt :structured_gen)
   │                      │──► Google Places API (for coords)
   └──────────────────────┘
          │
          ▼
   [ Structured JSON Dataset / Itinerary Suggestions ]
```

---

## 🧰 Key Functions

| Function                     | Purpose                                         |
| ---------------------------- | ----------------------------------------------- |
| `_google_search()`           | Fetches and paginates Google Places Text Search |
| `_normalize_items()`         | Normalizes raw Places data to `Item` models     |
| `_gemini_suggest()`          | Calls Gemini with `SUGGEST_PROMPT`              |
| `_gemini_generate_dataset()` | Calls Gemini with `SYSTEM_PROMPT`               |
| `_resolve_text_to_coords()`  | Maps experience names to coordinates            |
| `diff_experiences_data()`    | Compares two datasets to compute updates        |

---

## 🔐 Security Notes

* Never check keys into version control.
* Limit Google key by IP or domain.
* Gemini keys should use least-privilege scopes.
* Add HTTPS and authentication middleware before production release.

---

## 🧭 Future Improvements

* Replace in-memory cache & state with **Redis**.
* Add **circuit-breaker / retry** around Places & Gemini.
* Log structured telemetry (OpenTelemetry).
* Include **rate-limiting** for /search (prevent API abuse).
* Stream responses for large datasets.

---

## ✅ Summary

The **Sightseeing Service** is now:

* 100 % LLM + real-API-driven (no mocks).
* Designed for **real-time**, **stateful**, **coordinate-verified** experience data.
* Ready for **integration with the Travel Planner** and **Transport Service** in your multi-microservice architecture.

---

🐳 Docker Setup
1️⃣ Dockerfile

Place this file in the service root (/sightseeing):

# --- Stage 1: Build dependencies ---
FROM python:3.11-slim AS builder

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- Stage 2: Final image ---
FROM python:3.11-slim

WORKDIR /app
COPY --from=builder /usr/local/lib/python3.11 /usr/local/lib/python3.11
COPY . /app

# Set env vars (override in runtime)
ENV PORT=8004
ENV REQUEST_TIMEOUT_SECS=12
ENV CACHE_TTL_SEC=300
ENV GOOGLE_PAGINATION_DELAY_SECS=1.2

EXPOSE 8004
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8004"]

2️⃣ requirements.txt
fastapi
uvicorn
httpx
google-genai
python-dotenv

3️⃣ Build & run locally
docker build -t sightseeing-service .
docker run -p 8004:8004 --env-file .env sightseeing-service

☁️ Deploying to Google Cloud Run
Step 1: Push to Artifact Registry
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/sightseeing-service

Step 2: Deploy to Cloud Run
gcloud run deploy sightseeing-service \
  --image gcr.io/YOUR_PROJECT_ID/sightseeing-service \
  --platform managed \
  --region asia-south1 \
  --allow-unauthenticated \
  --memory 1Gi \
  --max-instances 3 \
  --set-env-vars GOOGLE_MAPS_API_KEY=$GOOGLE_MAPS_API_KEY \
  --set-env-vars GEMINI_GENERATE_KEY=$GEMINI_GENERATE_KEY \
  --set-env-vars GEMINI_SUGGEST_KEY=$GEMINI_SUGGEST_KEY

Step 3: Verify
curl https://sightseeing-service-xxxxxx.run.app/health

🔐 Security Notes

Never hardcode API keys in code or Dockerfiles.

Use Google Secret Manager for production credentials.

Restrict Google Maps API key by domain/IP.

Gemini API key should have least-privilege scope.

Add HTTPS, JWT auth, and request logging before production release.

🧰 Observability & Hardening

Caching: Replace in-memory TTL with Redis (for horizontal scaling).

Retries: Add exponential backoff for Google/Gemini API calls.

Metrics: Integrate OpenTelemetry / Prometheus for latency tracking.

Rate-limiting: Apply per-IP or per-user throttles.

Structured Logging: Include request IDs for debugging.

📊 Summary

✅ Real APIs only — no mocks.
✅ Modular prompt structure (/prompts).
✅ Gemini + Google Places integration verified.
✅ Docker + Cloud Run deployable.
✅ Fully compatible with Planner and Transport microservices.