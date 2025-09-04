# Travel Itinerary Microservice

This FastAPI-based microservice generates and updates personalized, day-by-day travel itineraries using:
- **LLM** (Large Language Model)
- **Grounded Google Search**
- Internal itinerary construction logic

The service is **stateful** — itineraries are tied to `user_id` and stored internally for subsequent updates.

---

## Overview

### First-Time Request (New User ID)
1. **Generate High-Level Itinerary**
   - The LLM (with grounded Google Search) creates a **high-level overview** of the trip.
   - This overview defines:
     - Visiting order of **countries → regions → cities**.
   - Result is stored as `high_level_itinerary` (a structured dictionary).

2. **Generate Day-Wise City Itineraries**
   - For each city in `high_level_itinerary`, the LLM generates a **day-wise itinerary** in chronological order.

3. **Merge & Return**
   - All city-level day-wise itineraries are merged following `high_level_itinerary` order.
   - The **final itinerary** is returned to the client.

---

### Update Request (Existing User ID)
1. **Update High-Level Itinerary**
   - Apply requested changes to the `high_level_itinerary`.

2. **Regenerate Updated Day-Wise Itineraries**
   - For any affected cities, regenerate day-wise itineraries.
   - Updates are applied independently at the city level.

3. **Merge & Return**
   - Updated itineraries are merged in chronological order and returned as the **latest version**.

---


## Notes
- **Grounded Google Search**: Used during high-level itinerary generation to ensure real-world accuracy for locations, routes, transport metadata, and seasonal considerations.
- **Partial Updates**: Requests can modify only a subset of itinerary elements — unaffected elements remain unchanged.
- **Merging Logic**: Always follows `high_level_itinerary` order to maintain chronological consistency.
- **Stateless vs Stateful**: This service is **stateful** — persistent storage is required to survive service restarts.

---

## UI Integration Considerations
The final structure of the returned itinerary may need **adjustments depending on the UI display format**:
- Grouping of days by country or city may need to match UI expectations.
- Activity descriptions and metadata (e.g., times, transport details, booking links) may need to be reformatted.
- Additional fields may be added for UI elements (e.g., image URLs, map coordinates).
- Some data may be hidden or summarized if the UI uses a condensed view.
