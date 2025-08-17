
# 🧠 AI Travel Assistance System – Backend

This repository contains the **backend services** for the AI Travel Assistance System, built using a **microservice architecture**. It leverages **LangGraph** for AI workflow orchestration and integrates with external APIs like **Amadeus**, **TripAdvisor**, **Google Places**, and **Uber** to deliver a seamless travel planning experience.

---

## 📌 Project Overview

The backend is composed of independent microservices, each responsible for a specific domain:

| Service                | Responsibility                                                                 |
|------------------------|---------------------------------------------------------------------------------|
| **API Gateway**        | Routes requests, handles auth stubs, and manages CORS                          |
| **Auth Service**       | User login, registration, JWT issuance                                         |
| **User Service**       | Stores user profiles, preferences, itineraries                                 |
| **Chat Service**       | Converts user chat input into structured travel intents                        |
| **Travel Planner**     | Core orchestrator (LangGraph-based) managing travel planning workflows         |
| **Flight Service**     | Connects to Amadeus for flight search                                          |
| **Accommodation**      | Hotel/accommodation search via Amadeus and TripAdvisor                         |
| **Sightseeing**        | Suggests points of interest using TripAdvisor and Google Places                |
| **Dining Service**     | Recommends restaurants (diet-filtered) via TripAdvisor and Google Places       |
| **Transport Service**  | Estimates routes and travel via Uber and Google Places                         |

---

## 🛠 Local Development Setup

This section outlines how to run the backend locally using Docker Compose.

### ✅ Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop)

---

### 1. 📁 Project Structure
```
ai-travel-system/
├── api-gateway/
├── auth-service/
├── chat-service/
├── dining-service/
├── flight-service/
├── accommodation-service/
├── sightseeing-service/
├── transport-service/
├── travel-planner-service/
├── user-service/
├── shared/
│ ├── clients/http.py
│ ├── schemas/itinerary.py
│ └── utils/logging.py
├── .env
├── docker-compose.yml
├── README.md
└── requirements.txt
```

---

### 2. 🔐 Environment Variables

Create a `.env` file in the root directory. **Do not commit it** to version control.

```env
# JWT Configuration
JWT_SECRET_KEY="your_secure_jwt_secret_key_here"
JWT_ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Database
USER_DB_CONNECTION_STRING="sqlite:///./user_service.db"

# External API Keys
AMADEUS_API_KEY="your_amadeus_api_key"
AMADEUS_API_SECRET="your_amadeus_api_secret"
TRIPADVISOR_API_KEY="your_tripadvisor_api_key"
GOOGLE_PLACES_API_KEY="your_google_places_api_key"
UBER_CLIENT_ID="your_uber_client_id"
UBER_CLIENT_SECRET="your_uber_client_secret"

# API Gateway Config
API_GATEWAY_PORT=8000

# Internal Service URLs
AUTH_SERVICE_URL="http://auth-service:8001"
USER_SERVICE_URL="http://user-service:8002"
CHAT_SERVICE_URL="http://chat-service:8003"
TRAVEL_PLANNER_SERVICE_URL="http://travel-planner-service:8004"
FLIGHT_SERVICE_URL="http://flight-service:8005"
ACCOMMODATION_SERVICE_URL="http://accommodation-service:8006"
SIGHTSEEING_SERVICE_URL="http://sightseeing-service:8007"
DINING_SERVICE_URL="http://dining-service:8008"
TRANSPORT_SERVICE_URL="http://transport-service:8009"
```


---
### 3. 🚀 Run with Docker Compose

In the root directory, run:

```bash
docker-compose up --build
```
This will: 
- Build Docker images
- Start containers for each microservice
- Mount local code for hot-reloading (in most services)


---
### 4. 🌐 Accessing the API Gateway

Once running, access the API Gateway at:
```bash
http://localhost:8000
```


Example endpoints:
- POST /auth/token – authenticate
- POST /users/ – create a user
- POST /chat/message – send a chat message

---
🤝 Contributing
- [Add your contributing guidelines here: branching, PR strategy, code style, testing, etc.]

  
📄 License
- [Specify your license here, e.g., MIT, Apache 2.0, etc.]