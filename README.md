AI Travel Assistance System - Backend

This repository contains the backend services for the AI Travel Assistance System, built using a microservice architecture. The system leverages LangGraph for orchestrating AI workflows and integrates with various external APIs (e.g., Amadeus, TripAdvisor, Google Places, Uber) to provide comprehensive travel planning capabilities.


Project Overview
The backend is composed of several independent microservices, each responsible for a specific domain:
API Gateway: Handles request routing, authentication stub, and cross-origin policies.
Auth Service: Manages user authentication (login, registration, JWT token issuance).
User Service: Stores user profiles, preferences, and saved itineraries.
Chat Service: Processes user natural language input from the frontend chat and translates it into structured intent for the travel planner.
Travel Planner Service: The central orchestrator using LangGraph, managing complex itinerary generation workflows and supervising other sub-agents.
Flight Service: Integrates with Amadeus API for flight search.
Accommodation Service: Integrates with Amadeus and TripAdvisor for hotel/accommodation search.
Sightseeing Service: Integrates with TripAdvisor and Google Places for points of interest suggestions.
Dining Service: Integrates with TripAdvisor and Google Places for restaurant suggestions, including dietary filtering.
Transport Service: Integrates with Uber and Google Places for intra-day transport estimates and route optimization.

Local Development Setup

This section guides you through setting up the entire microservice environment for local development using Docker Compose.

Prerequisites
Docker Desktop: Ensure Docker Engine and Docker Compose are installed and running.


1. Project Structure
The project follows a modular structure, with each service in its own directory and a shared/ directory for common utilities.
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
│   ├── clients/
│   │   └── http.py
│   ├── schemas/
│   │   └── itinerary.py
│   └── utils/
│       └── logging.py
├── .env                  # Environment variables (do not commit!)
├── docker-compose.yml    # Docker Compose configuration
├── README.md             # This file
└── requirements.txt      # Root-level Python dependencies (for setup)


2. Environment Variables (.env)
Create a .env file in the root ai-travel-system/ directory. This file will hold all your sensitive API keys and configuration settings. Do not commit this file to your version control system.
# Example .env content (replace with your actual values)

# JWT Secret Key (for auth-service and API Gateway validation)
JWT_SECRET_KEY="your_secure_jwt_secret_key_here"
JWT_ALGORITHM="HS256"
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Azure SQL for user-service (for local development, can use SQLite fallback or local SQL Server container)
# USER_DB_CONNECTION_STRING="mssql+pyodbc://user:password@server/database?driver=ODBC+Driver+17+for+SQL+Server"
USER_DB_CONNECTION_STRING="sqlite:///./user_service.db" # Local SQLite for quick start

# External API Keys
AMADEUS_API_KEY="your_amadeus_api_key"
AMADEUS_API_SECRET="your_amadeus_api_secret"
TRIPADVISOR_API_KEY="your_tripadvisor_api_key"
GOOGLE_PLACES_API_KEY="your_google_places_api_key"
UBER_CLIENT_ID="your_uber_client_id"
UBER_CLIENT_SECRET="your_uber_client_secret"

# Azure AD B2C/MSAL (Authentication Service) - for production, populate these
# AZURE_AD_B2C_TENANT_NAME="your_tenant_name"
# AZURE_AD_B2C_CLIENT_ID="your_client_id"
# AZURE_AD_B2C_POLICY_SIGNUP_SIGNIN="your_policy_signup_signin"

# API Gateway Port
API_GATEWAY_PORT=8000

# Internal Service URLs (used by API Gateway and Travel Planner)
# These are Docker internal DNS names and ports
AUTH_SERVICE_URL="http://auth-service:8001"
USER_SERVICE_URL="http://user-service:8002"
CHAT_SERVICE_URL="http://chat-service:8003"
TRAVEL_PLANNER_SERVICE_URL="http://travel-planner-service:8004"
FLIGHT_SERVICE_URL="http://flight-service:8005"
ACCOMMODATION_SERVICE_URL="http://accommodation-service:8006"
SIGHTSEEING_SERVICE_URL="http://sightseeing-service:8007"
DINING_SERVICE_URL="http://dining-service:8008"
TRANSPORT_SERVICE_URL="http://transport-service:8009"


3. Install Root Dependencies (Optional, for tooling/local scripts)
A root requirements.txt can be useful for developer tools or scripts that operate across the entire project.
pip install -r requirements.txt


4. Build and Run Services with Docker Compose
Navigate to the ai-travel-system/ root directory in your terminal and run:
docker-compose up --build

This command will:
Build Docker images for each service based on their Dockerfiles.
Start containers for all services.
Mount your local service directories into the containers, allowing for live code changes without rebuilding (for most changes).


5. Accessing the API Gateway
Once all services are up, you can access the API Gateway, which routes requests to the individual microservices:
API Gateway URL: http://localhost:8000 (or the port specified in API_GATEWAY_PORT in your .env)
Example endpoints you might test (these are routed by the API Gateway):
http://localhost:8000/auth/token (POST for authentication)
http://localhost:8000/users/ (POST for creating a user)
http://localhost:8000/chat/message (POST to interact with the chat service)


Contributing
[Add guidelines for contributing to the project, coding standards, pull request process, etc.]
License
[Specify your project's license.]
=======