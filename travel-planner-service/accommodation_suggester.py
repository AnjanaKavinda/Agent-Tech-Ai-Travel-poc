# travel-planner-service/accommodation_suggester.py
"""
Smart accommodation suggestion module that integrates with accommodation-service.
Provides rating-based filtering, budget-aware recommendations, and intelligent
suggestion limits based on stay duration.
"""
from __future__ import annotations

import os
import logging
import httpx
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta

logger = logging.getLogger("travel-planner.accommodation_suggester")


class AccommodationSuggester:
    """
    Suggests accommodations based on itinerary and user preferences.
    
    Features:
    - Smart limits: 1 suggestion for 1-day stays, 2-3 for longer stays
    - Rating-based filtering: Adjusts minimum rating based on user preference
    - Budget-aware: Filters and ranks by budget per night
    - Location-optimized: Groups consecutive days in same city
    """
    
    def __init__(self):
        """Initialize with configuration from environment variables."""
        self.service_url = os.getenv(
            "ACCOMMODATION_SERVICE_URL", 
            "http://localhost:8003"
        )
        self.timeout = int(os.getenv("ACCOMMODATION_TIMEOUT", "15"))
        
        # Smart limits based on stay duration
        self.max_suggestions_short_stay = int(os.getenv("MAX_SUGGESTIONS_SHORT", "1"))  # 1 day
        self.max_suggestions_medium_stay = int(os.getenv("MAX_SUGGESTIONS_MEDIUM", "2"))  # 2-3 days
        self.max_suggestions_long_stay = int(os.getenv("MAX_SUGGESTIONS_LONG", "3"))  # 4+ days
        
        # Rating thresholds based on accommodation preference
        self.rating_thresholds = {
            "luxury": float(os.getenv("MIN_RATING_LUXURY", "4.5")),
            "comfortable": float(os.getenv("MIN_RATING_COMFORTABLE", "3.5")),
            "mid-range": float(os.getenv("MIN_RATING_MIDRANGE", "3.5")),
            "budget": float(os.getenv("MIN_RATING_BUDGET", "3.0")),
            "hostel": float(os.getenv("MIN_RATING_HOSTEL", "3.0")),
        }
        
        # Budget allocation for accommodation (percentage of total budget)
        self.accommodation_budget_pct = float(os.getenv("ACCOMMODATION_BUDGET_PCT", "40"))
        
        # Budget flexibility (allow up to 20% over budget per night)
        self.budget_flexibility = float(os.getenv("BUDGET_FLEXIBILITY", "1.2"))
        
        logger.info(
            f"AccommodationSuggester initialized: "
            f"service_url={self.service_url}, "
            f"limits=[{self.max_suggestions_short_stay}, {self.max_suggestions_medium_stay}, {self.max_suggestions_long_stay}], "
            f"budget_pct={self.accommodation_budget_pct}%"
        )
    
    def extract_cities_from_itinerary(
        self, 
        itinerary: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Extract cities and consecutive stay periods from day-by-day itinerary.
        
        Groups consecutive days in the same city into single stays to avoid
        unnecessary hotel changes.
        
        Args:
            itinerary: List of day objects with 'city', 'date', etc.
        
        Returns:
            List of city stay objects:
            {
                'city': 'Colombo',
                'start_day': 1,
                'end_day': 2,
                'duration': 2,
                'check_in': '2026-01-15',
                'check_out': '2026-01-17'
            }
        """
        if not itinerary:
            return []
        
        cities = []
        current_city = None
        city_start = None
        city_start_date = None
        
        for idx, day in enumerate(itinerary, start=1):
            # Extract city from various possible field names
            day_city = (
                day.get('city') or 
                day.get('location', '').split(',')[0].strip() or
                day.get('destination', '').split(',')[0].strip()
            )
            
            day_date = day.get('date', '')
            
            if not day_city:
                logger.warning(f"Day {idx} has no city information, skipping")
                continue
            
            # New city detected
            if day_city != current_city:
                # Save previous city if exists
                if current_city and city_start is not None:
                    # Calculate check-out date (day after last day)
                    try:
                        last_date = datetime.strptime(day_date, "%Y-%m-%d")
                        check_out = (last_date).strftime("%Y-%m-%d")
                    except:
                        check_out = day_date
                    
                    cities.append({
                        'city': current_city,
                        'start_day': city_start,
                        'end_day': idx - 1,
                        'duration': idx - city_start,
                        'check_in': city_start_date,
                        'check_out': check_out
                    })
                
                # Start new city
                current_city = day_city
                city_start = idx
                city_start_date = day_date
        
        # Add last city
        if current_city and city_start is not None:
            # For last city, check-out is day after last itinerary day
            try:
                last_day = itinerary[-1]
                last_date = datetime.strptime(last_day.get('date', ''), "%Y-%m-%d")
                check_out = (last_date + timedelta(days=1)).strftime("%Y-%m-%d")
            except:
                check_out = last_day.get('date', '')
            
            cities.append({
                'city': current_city,
                'start_day': city_start,
                'end_day': len(itinerary),
                'duration': len(itinerary) - city_start + 1,
                'check_in': city_start_date,
                'check_out': check_out
            })
        
        logger.info(f"Extracted {len(cities)} city stays from {len(itinerary)}-day itinerary")
        for city in cities:
            logger.debug(
                f"  {city['city']}: Days {city['start_day']}-{city['end_day']} "
                f"({city['duration']} nights, {city['check_in']} → {city['check_out']})"
            )
        
        return cities
    
    def get_max_suggestions_for_duration(self, duration: int) -> int:
        """
        Determine how many accommodation suggestions to show based on stay duration.
        
        Strategy:
        - 1-day stays: Show only 1 option (best match)
        - 2-3 day stays: Show 2 options (best + alternative)
        - 4+ day stays: Show 3 options (budget, mid-range, luxury)
        
        Args:
            duration: Number of nights staying in the city
        
        Returns:
            Maximum number of suggestions to show
        """
        if duration == 1:
            return self.max_suggestions_short_stay
        elif duration <= 3:
            return self.max_suggestions_medium_stay
        else:
            return self.max_suggestions_long_stay
    
    def get_min_rating(self, accommodation_preference: Optional[Dict[str, Any]]) -> float:
        """
        Get minimum rating threshold based on user's accommodation preference.
        
        Maps user preferences like "luxury", "comfortable", "budget" to
        appropriate minimum rating thresholds.
        
        Args:
            accommodation_preference: Dict with 'type' list or similar
        
        Returns:
            Minimum rating (e.g., 4.5 for luxury, 3.0 for budget)
        """
        if not accommodation_preference:
            return self.rating_thresholds['comfortable']  # default
        
        # Extract preference type (can be list or string)
        pref_type = accommodation_preference.get('type', [])
        if isinstance(pref_type, list):
            pref_type = pref_type[0] if pref_type else 'comfortable'
        pref_type = str(pref_type).lower()
        
        # Map preferences to rating thresholds
        if any(word in pref_type for word in ['luxury', 'resort', 'boutique', '5-star', '5star']):
            return self.rating_thresholds['luxury']
        elif any(word in pref_type for word in ['hostel', 'dorm', 'backpacker']):
            return self.rating_thresholds['hostel']
        elif any(word in pref_type for word in ['budget', 'economy', 'cheap', 'guesthouse']):
            return self.rating_thresholds['budget']
        elif any(word in pref_type for word in ['mid', 'moderate']):
            return self.rating_thresholds['mid-range']
        else:
            # Default to comfortable
            return self.rating_thresholds['comfortable']
    
    async def search_accommodations(
        self,
        city: str,
        check_in: str,
        check_out: str,
        guests: int = 2,
        stars_min: Optional[int] = None,
        max_price: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Call accommodation-service to search for hotels in a city.
        
        Args:
            city: City name
            check_in: Check-in date (YYYY-MM-DD)
            check_out: Check-out date (YYYY-MM-DD)
            guests: Number of guests
            stars_min: Minimum star rating (optional)
            max_price: Maximum price per night (optional)
        
        Returns:
            List of accommodation objects from service
        """
        try:
            payload = {
                "city": city,
                "checkin": check_in,
                "checkout": check_out,
                "guests": guests
            }
            
            if stars_min is not None:
                payload["stars_min"] = stars_min
            
            if max_price is not None:
                payload["max_price"] = max_price
            
            logger.info(
                f"Searching accommodations: {city} "
                f"({check_in} → {check_out}, {guests} guests)"
            )
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.service_url}/search",
                    json=payload,
                    headers={"Content-Type": "application/json"}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    logger.info(f"  Found {len(data)} accommodations for {city}")
                    return data
                else:
                    logger.error(
                        f"Accommodation service error: {response.status_code} - {response.text}"
                    )
                    return []
                    
        except Exception as e:
            logger.error(f"Failed to fetch accommodations for {city}: {e}", exc_info=True)
            return []
    
    def filter_and_rank_accommodations(
        self,
        accommodations: List[Dict[str, Any]],
        min_rating: float,
        max_results: int,
        budget_per_night: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Filter accommodations by rating and budget, then rank them.
        
        Ranking criteria (in order of priority):
        1. Rating (higher is better)
        2. Price relative to budget (prefer mid-range, not too cheap or expensive)
        3. Number of amenities (more is better)
        
        Args:
            accommodations: List of accommodation objects
            min_rating: Minimum rating to include
            max_results: Maximum number of results to return
            budget_per_night: Budget per night (optional, for filtering and ranking)
        
        Returns:
            Filtered and sorted list of accommodations
        """
        if not accommodations:
            return []
        
        # Filter by rating
        filtered = [
            acc for acc in accommodations 
            if acc.get('rating', 0) >= min_rating
        ]
        
        logger.debug(f"After rating filter (>= {min_rating}): {len(filtered)} accommodations")
        
        # Filter by budget if specified
        if budget_per_night and budget_per_night > 0:
            max_budget = budget_per_night * self.budget_flexibility
            filtered = [
                acc for acc in filtered 
                if acc.get('price', float('inf')) <= max_budget
            ]
            logger.debug(f"After budget filter (<= ${max_budget:.2f}): {len(filtered)} accommodations")
        
        if not filtered:
            logger.warning("No accommodations match filters, returning empty list")
            return []
        
        # Rank by rating (desc), then price preference, then amenities
        def rank_key(acc: Dict[str, Any]) -> tuple:
            rating = acc.get('rating', 0)
            price = acc.get('price', 0)
            amenities_count = len(acc.get('amenities', []))
            
            # Prefer prices close to budget (not too cheap, not too expensive)
            if budget_per_night and budget_per_night > 0:
                # Calculate price score (0 = perfect match, higher = worse)
                price_diff = abs(price - budget_per_night)
                price_score = price_diff / budget_per_night
            else:
                # No budget: prefer cheaper options
                price_score = price / 1000  # normalize
            
            # Return tuple for sorting (negative for descending)
            return (-rating, price_score, -amenities_count)
        
        filtered.sort(key=rank_key)
        result = filtered[:max_results]
        
        ratings_str = ', '.join([f"{a.get('rating', 0):.1f}" for a in result])
        logger.info(
            f"Ranked accommodations: returning top {len(result)} "
            f"(ratings: [{ratings_str}])"
        )
        
        return result
    
    def calculate_budget_per_night(
        self,
        total_budget: float,
        duration_days: int,
        budget_breakdown: Optional[Dict[str, float]] = None
    ) -> Optional[float]:
        """
        Calculate budget per night for accommodations.
        
        Args:
            total_budget: Total trip budget
            duration_days: Total trip duration in days
            budget_breakdown: Optional breakdown with 'accommodation' percentage
        
        Returns:
            Budget per night, or None if budget not specified
        """
        if not total_budget or total_budget <= 0:
            return None
        
        # Get accommodation percentage from breakdown or use default
        if budget_breakdown and 'accommodation' in budget_breakdown:
            accommodation_pct = budget_breakdown['accommodation']
        else:
            accommodation_pct = self.accommodation_budget_pct
        
        # Calculate budget per night
        accommodation_budget = total_budget * (accommodation_pct / 100)
        budget_per_night = accommodation_budget / duration_days if duration_days > 0 else None
        
        logger.info(
            f"Budget calculation: ${total_budget:.2f} total → "
            f"{accommodation_pct:.1f}% for accommodation → "
            f"${budget_per_night:.2f}/night ({duration_days} nights)"
        )
        
        return budget_per_night
    
    async def suggest_accommodations_for_itinerary(
        self,
        itinerary: List[Dict[str, Any]],
        trip_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Main method: Suggest accommodations for each city stay in the itinerary.
        
        This is the primary entry point for the accommodation suggestion feature.
        
        Args:
            itinerary: List of day objects from planner
            trip_context: Optional trip context with preferences, budget, etc.
        
        Returns:
            Dictionary with:
            {
                'suggestions': {
                    'Colombo_Day1-2': [...],
                    'Kandy_Day3-5': [...]
                },
                'summary': {
                    'total_cities': 2,
                    'total_nights': 5,
                    'estimated_cost': 500.0,
                    'within_budget': True
                }
            }
        """
        if not itinerary:
            logger.warning("Empty itinerary provided, returning empty suggestions")
            return {'suggestions': {}, 'summary': {}}
        
        # Extract city stays from itinerary
        cities = self.extract_cities_from_itinerary(itinerary)
        
        if not cities:
            logger.warning("No cities extracted from itinerary")
            return {'suggestions': {}, 'summary': {}}
        
        # Extract preferences from trip context
        trip_context = trip_context or {}
        accommodation_pref = trip_context.get('accommodation_preference', {})
        budget = trip_context.get('budget', {})
        total_budget = budget.get('total', 0)
        duration = trip_context.get('duration_days') or len(itinerary)
        travelers = trip_context.get('travelers', {})
        guests = travelers.get('adults', 2) + travelers.get('children', 0)
        
        # Calculate budget per night
        budget_breakdown = budget.get('breakdown', {})
        budget_per_night = self.calculate_budget_per_night(
            total_budget, duration, budget_breakdown
        )
        
        # Get minimum rating based on preference
        min_rating = self.get_min_rating(accommodation_pref)
        
        logger.info(
            f"Starting accommodation search: "
            f"{len(cities)} cities, {duration} days, "
            f"min_rating={min_rating:.1f}, "
            f"budget_per_night=${budget_per_night:.2f if budget_per_night else 0:.2f}"
        )
        
        # Fetch suggestions for each city
        suggestions = {}
        total_cost = 0.0
        
        for city_stay in cities:
            city = city_stay['city']
            duration_days = city_stay['duration']
            check_in = city_stay['check_in']
            check_out = city_stay['check_out']
            
            # Determine max suggestions for this stay
            max_suggestions = self.get_max_suggestions_for_duration(duration_days)
            
            logger.info(
                f"Processing {city}: Days {city_stay['start_day']}-{city_stay['end_day']} "
                f"({duration_days} nights, max {max_suggestions} suggestions)"
            )
            
            # Search accommodations
            accommodations = await self.search_accommodations(
                city=city,
                check_in=check_in,
                check_out=check_out,
                guests=guests
            )
            
            # Filter and rank
            best_accommodations = self.filter_and_rank_accommodations(
                accommodations=accommodations,
                min_rating=min_rating,
                max_results=max_suggestions,
                budget_per_night=budget_per_night
            )
            
            # Add total price and reason for each suggestion
            for acc in best_accommodations:
                price_per_night = acc.get('price', 0)
                acc['total_price'] = price_per_night * duration_days
                acc['nights'] = duration_days
                acc['check_in'] = check_in
                acc['check_out'] = check_out
                
                # Add reason for selection
                if min_rating >= 4.5:
                    acc['reason'] = f"Top-rated luxury option (★{acc.get('rating', 0):.1f})"
                elif budget_per_night and price_per_night <= budget_per_night:
                    acc['reason'] = f"Great value within budget (★{acc.get('rating', 0):.1f})"
                else:
                    acc['reason'] = f"Highly rated option (★{acc.get('rating', 0):.1f})"
                
                total_cost += acc['total_price']
            
            # Store with descriptive key
            key = f"{city}_Day{city_stay['start_day']}-{city_stay['end_day']}"
            suggestions[key] = best_accommodations
            
            prices_str = ', '.join([f"${a.get('total_price', 0):.0f}" for a in best_accommodations])
            logger.info(
                f"  ✓ {city}: Found {len(best_accommodations)} options "
                f"({prices_str})"
            )
        
        # Calculate budget allocation
        accommodation_budget = None
        within_budget = None
        if total_budget > 0:
            accommodation_budget = total_budget * (self.accommodation_budget_pct / 100)
            within_budget = total_cost <= accommodation_budget
        
        # Build summary
        summary = {
            'total_cities': len(cities),
            'total_nights': sum(c['duration'] for c in cities),
            'estimated_accommodation_cost': round(total_cost, 2),
            'accommodation_budget': round(accommodation_budget, 2) if accommodation_budget else None,
            'within_budget': within_budget,
            'min_rating_filter': min_rating,
            'budget_per_night': round(budget_per_night, 2) if budget_per_night else None
        }
        
        logger.info(
            f"Accommodation suggestions complete: "
            f"{sum(len(v) for v in suggestions.values())} total suggestions, "
            f"${total_cost:.2f} estimated cost"
        )
        
        return {
            'suggestions': suggestions,
            'summary': summary
        }
