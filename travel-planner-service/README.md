# Travel Planner Microservice

This microservice serves as the **gateway and stateful coordinator** between the **Travel Assistance / Chat Agent** and the other core travel services:
- **Travel Itinerary Microservice**
- **Sightseeing Microservice**
- **Mem0 Microservice**

While it acts as a request/response router, it is **not just a pass-through**.  
It maintains **state** for each user’s travel data objects, enabling quick retrieval and consistent UI population.

---

## Overview

### Request Routing
1. **Receive Request from Chat Agent**
   - Identifies the target microservice(s) based on request type.
   - Forwards the request to:
     - **Travel Itinerary Microservice** — for day-wise itinerary operations.
     - **Sightseeing Microservice** — for country/region/city/experience operations.
     - **Mem0 Microservice** — for context retrieval or storage.

2. **Receive Response from Target Service**
   - Retrieves data objects returned by the called microservice.

3. **State Management**
   - Stores the **Sightseeing/Experiences object** and **Day-wise Itinerary object** in internal state for the associated `user_id`.
   - Maintains consistent and up-to-date travel data for UI rendering.

4. **Return to Chat Agent**
   - Sends the original microservice response plus any requested travel data objects from its state.
   - Enables the Chat Agent to provide rich, contextual responses with relevant UI-ready data.

---

## Internal Data Model (State)

For each `user_id`:

| Key | Description |
| --- | ----------- |
| `raw_experience_response` | Structured data for countries, regions, cities, and experiences from Sightseeing service |
| `raw_itinerary_response` | Structured day-by-day itinerary from Travel Itinerary service |
---

## Notes
- **Stateful Gateway**:
  - Not just routing — actively stores and manages travel data objects for quick retrieval.
- **Data Consistency**:
  - Always ensures stored travel data matches the latest responses from other microservices.
- **UI Population**:
  - Primary source for UI components to fetch the most recent itinerary and experience objects.
- **Microservice Coordination**:
  - Ensures all calls to downstream services are properly tracked and their outputs are cached for the current session.

---

## UI Integration Considerations
- **Single Source of Truth**:
  - The Travel Planner holds the canonical versions of itinerary and experience data for a user session.
- **Rapid Data Access**:
  - Stored objects can be quickly appended to Chat Agent responses without re-querying downstream services.
- **Partial Updates**:
  - UI can request only updated portions of the travel plan rather than reloading all data.
- **Error Handling**:
  - If a downstream microservice is temporarily unavailable, cached objects can still be served.
