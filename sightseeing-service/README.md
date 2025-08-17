# Sightseeing Microservice

This microservice recommends and manages **countries**, **regions**, **cities**, and **experiences** for a user’s travel plan. It exposes two main endpoints:
- **Recommendation Endpoint** — Suggests relevant experiences options (currently stateless with dummy data, but intended to be stateful in production).
- **Update Endpoint** — Modifies the user’s travel plan hierarchy (`country → region → city → experiences`).

In production, this service will:
- Maintain **stateful** user context for persistent recommendations.
- Use **external APIs** (Google Maps API, trip-activity APIs) and **LLM-based logic** to enhance accuracy and personalization.

---

## Overview

### Recommendation Endpoint
1. **Receive User Context**
   - Current version: returns **dummy data** without persistent storage.
   - Production version: will be **stateful**, storing user history.

2. **Generate Sightseeing Suggestions**
   - Use LLM with external APIs to retrieve relevant **countries, regions, cities, and experiences**.
   - Recommendations will be personalized based user profile.

3. **Return Suggestions**
   - A structured response of suggested locations and experiences.
   - No updates are made to the stored travel plan in the current version.

---

### Update Endpoint
1. **Receive Update Request**
   - Modify the user’s travel plan following the hierarchy:
     - `country → region → city → experiences`
   - Supports multiple entries at each level (e.g., multiple cities per region).

2. **Apply Changes**
   - Current version: returns **dummy data**.
   - Production version: will:
     - Make external API calls (Google Maps, trip-activity APIs).
     - Use LLM logic to add, remove, or modify itinerary elements.

3. **Persist State**
   - Updated plan will be stored to allow future retrieval and modifications.
   - Data includes:
     - Countries and their IDs
     - Regions per country
     - Cities per region
     - Experiences per city

4. **Return Updated Plan**
   - Structured and ordered to reflect the current travel plan hierarchy.

---


## Notes
- **Current Implementation**: Both endpoints return dummy data for testing purposes.
- **Planned Statefulness**:
  - Recommendation endpoint will track user history and preferences.
  - Update endpoint already stateful in design; will store persistent travel plans.
- **External API Use**:
  - Google Maps API for geolocation, travel time, and place details.
  - Third-party trip/experience APIs for curated activity suggestions.
- **LLM Integration**:
  - To refine recommendations and contextualize experiences for each location.
- **Partial Updates**:
  - Requests can target only specific parts of the plan without overwriting everything.

---

## UI Integration Considerations
- **Grouping**:
  - Ensure that countries, regions, cities, and experiences are displayed in the correct hierarchy.
- **Experience Metadata**:
  - May include ratings, prices, photos, and booking links.
- **Dynamic Filtering**:
  - UI may allow filtering experiences by category (adventure, culture, food, etc.).
- **User Feedback Loop**:
  - UI could allow users to mark experiences as "interested" or "skip", feeding back into recommendations.
