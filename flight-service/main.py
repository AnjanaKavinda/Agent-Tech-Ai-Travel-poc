from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field, ConfigDict, model_validator
import os
import logging
from typing import List, Optional, Union, Dict, Any
from datetime import date, datetime, timedelta

# Assuming shared utilities are correctly set up
from shared.utils.logging import setup_logging

# Setup logging for the application
setup_logging()
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI()
########################################################
# 🚧 THIS IS A PLACEHOLDER CODE. TO BE IMPLEMENTED 🚧 #
########################################################

# Amadeus API configuration (replace with actual Amadeus client if used)
AMADEUS_API_KEY = os.getenv("AMADEUS_API_KEY")
AMADEUS_API_SECRET = os.getenv("AMADEUS_API_SECRET")

# --- Pydantic Models for Request Body (as per provided specification) ---

class UserPreferencesFlight(BaseModel):
    """
    User-defined preferences for flight search.
    """
    model_config = ConfigDict(extra='allow') # Allows arbitrary additional preference fields

    airlines: Optional[List[str]] = Field(None, description="Preferred airlines (e.g., 'Delta', 'Air France').")
    max_price: Optional[float] = Field(None, description="Maximum acceptable total price for the flight in USD.")
    cabin_class: Optional[str] = Field(None, description="Desired cabin class (e.g., 'economy', 'business', 'first').")
    direct_flights_only: Optional[bool] = Field(None, description="If true, only direct flights will be returned.")
    flexible_dates: Optional[bool] = Field(None, description="If true, the API can suggest flights on slightly different dates for better prices.")
    number_of_passengers: Optional[int] = Field(1, description="Number of passengers (default is 1).")
    trip_type: Optional[str] = Field(None, description="Type of trip: 'one_way', 'round_trip', 'multi_city'.")
    stopover_preferences: Optional[Dict[str, Any]] = Field(None, description="Preferences regarding stopovers (e.g., max duration, preferred airports).")


class DestinationDetails(BaseModel):
    """
    Details for a single destination in a multi-destination flight search.
    """
    city: str = Field(..., description="Name of the arrival city or country (e.g., 'London, UK').")
    departure_date: date = Field(..., description="Departure date from the origin or previous city to this destination in ISO 8601 format (YYYY-MM-DD).")


class FlightSearchRequest(BaseModel):
    """
    The main request body for searching flight options.
    Supports both single destination round-trip and multiple destination searches.
    """
    origin: str = Field(..., description="Name of the departure city or country (e.g., 'New York, USA').")
    destination: Optional[str] = Field(None, description="Name of the arrival city or country (required if 'destinations' is not used).")
    destinations: Optional[List[DestinationDetails]] = Field(None, description="List of multiple arrival destinations with their departure dates (required if 'destination' is not used).")
    departure_date: Optional[date] = Field(None, description="Departure date for single destination search in ISO 8601 format (YYYY-MM-DD). Required if 'destinations' is not used.")
    return_date: Optional[date] = Field(None, description="Return date for round-trip single destination or multi-destination search in ISO 8601 format (YYYY-MM-DD).")
    user_preferences: Optional[UserPreferencesFlight] = Field({}, description="A flexible set of user-defined preferences to guide the flight search.")

    @model_validator(mode='after')
    def check_destination_or_destinations(self) -> 'FlightSearchRequest':
        if self.destination is None and self.destinations is None:
            raise ValueError("Either 'destination' or 'destinations' must be provided.")
        if self.destination is not None and self.destinations is not None:
            raise ValueError("Only one of 'destination' or 'destinations' should be provided.")
        if self.destination is not None and self.departure_date is None:
            raise ValueError("'departure_date' is required when 'destination' is provided.")
        return self


# --- Pydantic Models for Response Body (as per provided specification) ---

class FlightDetails(BaseModel):
    """
    Additional unique flight-related information.
    """
    wi_fi_available: Optional[bool] = Field(None, description="Indicates if Wi-Fi is available on this flight segment.")
    included_bags: Optional[int] = Field(None, description="Number of included checked bags.")
    carry_on_policy: Optional[str] = Field(None, description="Details about carry-on baggage policy.")
    promotions: Optional[List[str]] = Field(None, description="Any active promotions for this specific flight.")
    seat_selection_fee: Optional[float] = Field(None, description="Fee for seat selection, if applicable.")
    lounge_access: Optional[bool] = Field(None, description="Indicates if lounge access is included with this flight.")
    flexible_ticket: Optional[bool] = Field(None, description="Indicates if the ticket is flexible/changeable.")
    pet_allowance_fee: Optional[float] = Field(None, description="Fee for bringing pets, if allowed.")
    # Allow additional unspecified details
    model_config = ConfigDict(extra='allow')


class FlightSegment(BaseModel):
    """
    Represents a single leg (segment) of a flight.
    """
    airline: str = Field(..., description="IATA code of the airline (e.g., 'AA' for American Airlines).")
    flight_number: str = Field(..., description="The flight number (e.g., '123').")
    departure_airport_code: str = Field(..., description="IATA code of the departure airport (e.g., 'JFK').")
    arrival_airport_code: str = Field(..., description="IATA code of the arrival airport (e.g., 'LAX').")
    departure_time: datetime = Field(..., description="Departure time in ISO 8601 datetime format with time zone information.")
    arrival_time: datetime = Field(..., description="Arrival time in ISO 8601 datetime format with time zone information.")
    duration_minutes: Optional[int] = Field(None, description="Duration of this flight segment in minutes.")
    number_of_stops: Optional[int] = Field(None, description="Number of stops for this segment.")
    aircraft_type: Optional[str] = Field(None, description="Type of aircraft for this segment.")
    stopover_airport_codes: Optional[List[str]] = Field(None, description="List of IATA codes for stopover airports.")
    price: Optional[float] = Field(None, description="Price for this segment (if segmented pricing is available).")
    currency: Optional[str] = Field(None, description="Currency of the price (e.g., 'USD').")
    seat_class: Optional[str] = Field(None, description="The class of seat for this segment (e.g., 'economy', 'business').")
    details: Optional[FlightDetails] = Field(None, description="Additional unique flight-related information for this segment.")


class FlightOption(BaseModel):
    """
    Represents a complete flight option (e.g., one-way trip, round-trip, or multi-segment journey).
    """
    segments: List[FlightSegment] = Field(..., description="A list of flight segments that make up this option.")
    total_price: float = Field(..., description="The total price for this flight option.")
    currency: str = Field(..., description="The currency of the total price (e.g., 'USD').")
    booking_url: Optional[str] = Field(None, description="A direct URL to book this specific flight option.")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional flexible details about the entire flight option.")


class FlightOptionsSingleDestination(BaseModel):
    """
    Container for one-way and return flight options for a single destination search.
    """
    one_way: List[FlightOption] = Field([], description="List of one-way flight options.")
    return_flights: List[FlightOption] = Field([], alias="return", description="List of return flight options for round-trip.")


class FlightSearchResponse(BaseModel):
    """
    The main response body for flight search, supporting single and multiple destinations.
    """
    flights: Union[FlightOptionsSingleDestination, Dict[str, List[FlightOption]]] = Field(..., description="Flight options, structured by 'one_way' and 'return' for single destination, or 'multi_segment' for multiple destinations.")

    @model_validator(mode='after')
    def check_flights_structure(self) -> 'FlightSearchResponse':
        # Ensure the 'flights' field conforms to one of the expected structures
        if isinstance(self.flights, dict):
            if not ("multi_segment" in self.flights and isinstance(self.flights["multi_segment"], list)):
                # If it's a dict, it must contain "multi_segment" as a list of FlightOption
                raise ValueError("For multiple destinations, 'flights' must contain 'multi_segment' as a list of FlightOption.")
        elif not isinstance(self.flights, FlightOptionsSingleDestination):
            raise ValueError("'flights' must be either a FlightOptionsSingleDestination object or a dictionary with 'multi_segment' key.")
        return self


# --- FastAPI Endpoint ---

@app.post("/search_flights", response_model=FlightSearchResponse, summary="Search for Flight Options")
async def search_flights(request: FlightSearchRequest):
    """
    Searches for and returns the best-matching flight options (one-way, round-trip, or multi-city)
    based on user preferences using third-party flight data providers.
    """
    logger.info(f"Received flight search request for origin: {request.origin}")
    if request.destination:
        logger.info(f"  Destination: {request.destination}, Dates: {request.departure_date} - {request.return_date}")
    elif request.destinations:
        logger.info(f"  Multi-destinations: {[d.city for d in request.destinations]}, Return Date: {request.return_date}")

    # Check for API keys for mock data fallback
    if not AMADEUS_API_KEY or not AMADEUS_API_SECRET:
        logger.warning("Amadeus API keys not configured. Returning mock data based on PDF structure.")

        mock_segments_option1 = [
            FlightSegment(
                airline="AA", flight_number="123", departure_airport_code="JFK",
                arrival_airport_code="LAX", departure_time=datetime.combine(request.departure_date or date.today(), datetime.min.time()),
                arrival_time=datetime.combine(request.departure_date or date.today(), datetime.min.time() + timedelta(hours=6)),
                duration_minutes=360, number_of_stops=0,
                price=250.0, currency="USD", seat_class="economy"
            )
        ]
        mock_segments_option2 = [
            FlightSegment(
                airline="UA", flight_number="456", departure_airport_code="LAX",
                arrival_airport_code="JFK", departure_time=datetime.combine(request.return_date or date.today(), datetime.min.time() + timedelta(hours=10)),
                arrival_time=datetime.combine(request.return_date or date.today(), datetime.min.time() + timedelta(hours=16)),
                duration_minutes=360, number_of_stops=0,
                price=280.0, currency="USD", seat_class="economy"
            )
        ]

        if request.destination and request.departure_date: # Single destination scenario mock
            mock_flights_response = FlightOptionsSingleDestination(
                one_way=[
                    FlightOption(
                        segments=mock_segments_option1,
                        total_price=250.0, currency="USD", booking_url="http://mock.flight.com/one_way"
                    )
                ],
                return_flights=[
                    FlightOption(
                        segments=mock_segments_option2,
                        total_price=280.0, currency="USD", booking_url="http://mock.flight.com/return"
                    )
                ]
            )
            return FlightSearchResponse(flights=mock_flights_response)
        elif request.destinations: # Multi-destination scenario mock
            # For multi-segment, we'll create a single mock flight option combining parts
            multi_segments_mock = []
            current_departure_time = datetime.now().replace(year=request.destinations[0].departure_date.year, month=request.destinations[0].departure_date.month, day=request.destinations[0].departure_date.day, hour=9, minute=0, second=0)
            
            # Start with origin to first destination
            multi_segments_mock.append(
                FlightSegment(
                    airline="MLT", flight_number="789", departure_airport_code="JFK", # Assuming origin is JFK for mock
                    arrival_airport_code="LHR", # Assuming first destination is London
                    departure_time=current_departure_time,
                    arrival_time=current_departure_time + timedelta(hours=7),
                    duration_minutes=420, number_of_stops=0,
                    price=400.0, currency="USD"
                )
            )
            # Add segments for other destinations
            for i in range(len(request.destinations) - 1):
                from_city_code = "LHR" # Placeholder, would be actual IATA code
                to_city_code = "CDG" # Placeholder, would be actual IATA code
                current_departure_time = datetime.combine(request.destinations[i+1].departure_date, datetime.min.time() + timedelta(hours=9))
                multi_segments_mock.append(
                    FlightSegment(
                        airline="MLT", flight_number=f"10{i}", departure_airport_code=from_city_code,
                        arrival_airport_code=to_city_code,
                        departure_time=current_departure_time,
                        arrival_time=current_departure_time + timedelta(hours=2),
                        duration_minutes=120, number_of_stops=0,
                        price=150.0, currency="USD"
                    )
                )
            
            # Add return segment if return_date is provided
            if request.return_date:
                final_destination_code = "CDG" # Assuming last destination is Paris
                return_departure_time = datetime.combine(request.return_date, datetime.min.time() + timedelta(hours=18))
                multi_segments_mock.append(
                    FlightSegment(
                        airline="MLT", flight_number="999", departure_airport_code=final_destination_code,
                        arrival_airport_code="JFK", # Return to origin
                        departure_time=return_departure_time,
                        arrival_time=return_departure_time + timedelta(hours=8),
                        duration_minutes=480, number_of_stops=0,
                        price=500.0, currency="USD"
                    )
                )

            mock_multi_segment_option = FlightOption(
                segments=multi_segments_mock,
                total_price=sum(s.price for s in multi_segments_mock if s.price is not None),
                currency="USD",
                booking_url="http://mock.flight.com/multi_segment"
            )
            return FlightSearchResponse(flights={"multi_segment": [mock_multi_segment_option]})
        else:
            # Fallback for incomplete mock data scenario
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mock data scenario not fully covered for provided request.")

    try:
        # Simulate call to Amadeus API or other flight data providers
        # This section would contain the actual integration logic with external APIs.
        # Example (conceptual):
        # if request.destination:
        #     # Logic for single destination search
        #     response = amadeus.shopping.flight_offers_search.get(
        #         originLocationCode=request.origin,
        #         destinationLocationCode=request.destination,
        #         departureDate=request.departure_date.isoformat(),
        #         returnDate=request.return_date.isoformat() if request.return_date else None,
        #         adults=request.user_preferences.number_of_passengers
        #         # Add other preferences
        #     )
        #     # Process response into FlightOptionsSingleDestination
        #     flights_found = FlightOptionsSingleDestination(...)
        # elif request.destinations:
        #     # Logic for multi-city search
        #     # This would typically involve a different Amadeus API endpoint or sequence of calls
        #     response = amadeus.shopping.flight_offers_search.post(
        #         body={
        #             "originDestinations": [
        #                 {"id": "1", "originLocationCode": request.origin, "destinationLocationCode": request.destinations[0].city, "departureDateTimeRange": {"date": request.destinations[0].departure_date.isoformat()}},
        #                 # ... other segments
        #             ],
        #             "travelers": [{"id": "1", "travelerType": "ADULT"}],
        #             "searchCriteria": {"flightFilters": {"cabinRestrictions": [{"cabin_class": request.user_preferences.cabin_class}]}}
        #         }
        #     )
        #     # Process response into Dict[str, List[FlightOption]] (for multi_segment)
        #     flights_found = {"multi_segment": [...]}

        # Placeholder for now
        flights_found: Union[FlightOptionsSingleDestination, Dict[str, List[FlightOption]]]
        
        # Decide which type of flight search to simulate for the real API path
        if request.destination:
            # Simulate an empty single destination response
            flights_found = FlightOptionsSingleDestination(one_way=[], return_flights=[])
        elif request.destinations:
            # Simulate an empty multi-segment response
            flights_found = {"multi_segment": []}
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid request: Either 'destination' or 'destinations' must be provided.")


        logger.info("Successfully fetched flight data (real API integration placeholder).")
        return FlightSearchResponse(flights=flights_found)

    except Exception as e:
        logger.error(f"Error searching flights: {e}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Flight search failed: {e}")

# --- Uvicorn Server Runner ---
if __name__ == "__main__":
    import uvicorn
    # To run this file: uvicorn your_module_name:app --reload --port 8005
    # Replace 'your_module_name' with the actual name of this Python file (e.g., main or api)
    uvicorn.run(app, host="0.0.0.0", port=8005)