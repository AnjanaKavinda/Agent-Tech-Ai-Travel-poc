# Sightseeing Agent API (Powered by Gemini)

This project provides a FastAPI-based backend service for generating detailed sightseeing and travel recommendations, leveraging Google Gemini AI for advanced natural language understanding and attribute extraction.

## Overview

The service is designed to help users plan travel experiences by:
- Interpreting user-provided descriptions of locations and travel preferences.
- Normalizing and mapping user preferences (both positive and negative) into canonical travel attributes using Gemini AI.
- Extracting standardized location strings from free-form user input.
- Mapping user goals and preferences to relevant Google Maps place types, using a custom travel taxonomy.
- Generating search queries for Google Maps (integration point for future development).

## Key Components

- **FastAPI Endpoint**: Exposes `/plan/detailed_experiences` for POST requests, accepting user location descriptions, preferences, and exclusions. Returns a structured response with detailed and summarized local experiences (currently a stub; Google Maps integration is not yet implemented).
- **Gemini AI Integration**: Utilizes Google Gemini for:
  - Normalizing user travel preferences and exclusions.
  - Extracting standardized location formats from user input.
  - Mapping preferences to Google Maps-compatible place types.
- **Utility Functions** (`_mock_utility.py`):
  - `normalize_travel_preferences`: Converts user preference strings into canonical attributes.
  - `extract_standardized_locations`: Standardizes location descriptions for search.
  - `get_place_types_from_preferences`: Maps goals and attributes to Google Maps place types.
  - `fill_placeholders`: Generates search query templates for Google Maps.
- **Pydantic Models**: Define the structure of requests and responses, including detailed and summarized local experiences.


## Why a Custom Travel Taxonomy?
While Google Maps provides a fixed list of place types, they are often too broad or limited to fully capture the diversity of real-world traveler goals and preferences. For example, preferences like  "art streets” “auth or “riverside cafes” cannot be precisely mapped using Google’s standard place types alone.

In practice, Google Maps' text search API allows rich, descriptive search queries that include adjectives, categories, and compound phrases. To take advantage of this and enhance semantic accuracy, we use a custom, travel-oriented taxonomy that:

- **Encodes finer-grained travel concepts not covered by standard place types.**
- **Guides the language model in mapping user intent to descriptive and actionable queries.**
- **Supports more flexible and human-like search phrase generation for Google Maps.**

This taxonomy acts as a semantic bridge between user input and the structured API calls we aim to generate.
Note: The custom travel taxonomy is still under active development. As it evolves, it will support broader and more nuanced mappings to improve recommendation quality and search accuracy.

## How It Works

1. **User Request**: The user sends a POST request with location descriptions, preferences, and exclusions.
2. **Preference Normalization**: Preferences and exclusions are normalized into canonical attributes using Gemini.
3. **Place Type Mapping**: The system determines relevant Google Maps place types based on goals and attributes.
4. **Location Extraction**: User location descriptions are standardized for search.
5. **Query Generation**: Search queries are generated for future Google Maps API integration.
6. **Response**: The endpoint currently raises a `NotImplementedError` for the Google Maps integration step, but prints all intermediate results for development and debugging.

## Development Notes

- **Google Gemini API**: Requires a valid API key for Gemini AI. Ensure the key is set in `_moc_main.py`.
- **Google Maps Integration**: Not yet implemented. The endpoint currently raises a `NotImplementedError` at the search step.
- **Extensible Taxonomy**: The system uses a rich, travel-oriented taxonomy for mapping user preferences to place types, supporting a wide range of travel scenarios.

## Running the Service

1. Install dependencies from `requirements.txt` (preferably in a virtual environment).
2. Run the FastAPI server:
   ```bash
   python _moc_main.py
   ```
3. The API will be available at `http://0.0.0.0:8006`.

## Intended Audience

This project is intended for developers building travel planning, sightseeing, or recommendation systems that require:
- Advanced natural language understanding of user travel goals and preferences.
- Structured mapping from free-form input to actionable search queries.
- Extensible integration with Google Maps and other travel data sources.

---

**Note:** This is under active development. Google Maps API integration and production-grade error handling are planned for future releases.
