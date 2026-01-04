# 🏨 Accommodation Integration Feature

**Smart Accommodation Suggestions for Travel Itineraries**

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Features](#features)
3. [Architecture](#architecture)
4. [Usage Guide](#usage-guide)
5. [Configuration](#configuration)
6. [API Reference](#api-reference)
7. [Examples](#examples)
8. [Testing](#testing)
9. [Troubleshooting](#troubleshooting)

---

## Overview

The Accommodation Integration feature automatically suggests accommodations for each city stay in a travel itinerary. It intelligently filters and ranks hotels based on:

- **User preferences** (luxury, comfortable, budget, etc.)
- **Trip budget** (allocates appropriate percentage for accommodation)
- **Stay duration** (smart limits: 1 suggestion for 1-day stays, 2-3 for longer stays)
- **Ratings** (minimum rating thresholds based on preference type)
- **Location optimization** (groups consecutive days in same city)

### Key Benefits

✅ **Smart Limits**: No information overload - shows 1-3 options based on stay duration  
✅ **Budget-Aware**: Automatically calculates budget per night and filters accordingly  
✅ **Rating-Based**: Filters by minimum rating matching user's accommodation preference  
✅ **Location-Optimized**: Groups consecutive days to avoid unnecessary hotel changes  
✅ **Non-Intrusive**: Optional feature - enable with `include_accommodations=true`  

---

## Features

### 1. Smart Suggestion Limits

**Strategy**: Show fewer options for short stays, more for longer stays

| Stay Duration | Max Suggestions | Rationale |
|--------------|----------------|-----------|
| 1 day | 1 option | Show only best match, no overwhelm |
| 2-3 days | 2 options | Show best + alternative |
| 4+ days | 3 options | Show budget, mid-range, luxury options |

**Configuration**:
```env
MAX_SUGGESTIONS_SHORT=1     # 1 day stays
MAX_SUGGESTIONS_MEDIUM=2    # 2-3 day stays
MAX_SUGGESTIONS_LONG=3      # 4+ day stays
```

### 2. Rating-Based Filtering

**Strategy**: Filter accommodations by minimum rating based on user preference

| Preference Type | Min Rating | Example Keywords |
|----------------|-----------|------------------|
| Luxury | 4.5 | luxury, resort, boutique, 5-star |
| Comfortable | 3.5 | hotel, comfortable, mid-range |
| Budget | 3.0 | budget, economy, guesthouse |
| Hostel | 3.0 | hostel, dorm, backpacker |

**Configuration**:
```env
MIN_RATING_LUXURY=4.5
MIN_RATING_COMFORTABLE=3.5
MIN_RATING_BUDGET=3.0
MIN_RATING_HOSTEL=3.0
```

### 3. Budget Allocation

**Strategy**: Automatically calculate budget per night from total trip budget

**Formula**:
```
accommodation_budget = total_budget × (accommodation_pct / 100)
budget_per_night = accommodation_budget / duration_days
max_price_per_night = budget_per_night × budget_flexibility
```

**Defaults**:
- Accommodation gets 40% of total budget
- Budget flexibility allows up to 20% over budget

**Configuration**:
```env
ACCOMMODATION_BUDGET_PCT=40    # 40% of total budget
BUDGET_FLEXIBILITY=1.2         # Allow 20% over budget
```

### 4. Location Optimization

**Strategy**: Group consecutive days in same city to avoid hotel changes

**Example**:
```
Day 1: Colombo
Day 2: Colombo  } Group into 1 hotel (2 nights)
Day 3: Kandy
Day 4: Kandy    } Group into 1 hotel (2 nights)
Day 5: Kandy
```

Result: 2 accommodation suggestions instead of 5

### 5. Ranking Algorithm

Accommodations are ranked by:
1. **Rating** (higher is better) - Primary factor
2. **Price relative to budget** (prefer mid-range, not too cheap or expensive) - Secondary
3. **Amenities count** (more is better) - Tertiary

---

## Architecture

```
┌─────────────────────┐
│   Chat Service      │
│  (User request)     │
└──────────┬──────────┘
           │ include_accommodations=true
           ↓
┌─────────────────────────────────────────────────────────────┐
│           Travel Planner Service                             │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐ │
│  │  /plan_experience endpoint                            │ │
│  │                                                        │ │
│  │  1. Generate day-by-day itinerary                    │ │
│  │  2. Extract cities and stay periods  ─────┐          │ │
│  │  3. Call accommodation suggester          │          │ │
│  └───────────────────────────────────────────┼──────────┘ │
│                                               │            │
│  ┌────────────────────────────────────────────┴─────────┐ │
│  │      Accommodation Suggester Module                  │ │
│  │                                                       │ │
│  │  • extract_cities_from_itinerary()                  │ │
│  │    └─> Groups consecutive days in same city         │ │
│  │                                                       │ │
│  │  • search_accommodations()  ──────────────┐         │ │
│  │    └─> Calls accommodation-service         │         │ │
│  │                                             ↓         │ │
│  │  • filter_and_rank_accommodations()   ┌────────┐    │ │
│  │    ├─> Filter by min rating           │  Rank  │    │ │
│  │    ├─> Filter by budget               │  By:   │    │ │
│  │    └─> Rank by rating/price/amenities │  1.Rating   │ │
│  │                                        │  2.Price    │ │
│  │  • suggest_accommodations_for_itinerary() 3.Amenities │ │
│  │    └─> Main orchestrator              └────────┘    │ │
│  └───────────────────────────────────────────┬──────────┘ │
│                                               │            │
└───────────────────────────────────────────────┼────────────┘
                                                │
                                                ↓
                        ┌───────────────────────────────┐
                        │  Accommodation Service        │
                        │  POST /search                 │
                        │  • city, check_in, check_out  │
                        │  • Returns hotels with ratings│
                        └───────────────────────────────┘
```

---

## Usage Guide

### Basic Usage

#### 1. Enable Accommodation Suggestions

Add `include_accommodations: true` to your `/plan_experience` request:

```python
import httpx

response = httpx.post("http://localhost:8000/plan_experience", json={
    "user_id": "user123",
    "destination": "Sri Lanka",
    "depart_date": "2026-02-01",
    "return_date": "2026-02-05",
    "pax": 2,
    "budget": 2000.0,
    "prefs": {
        "accommodation": {
            "type": ["comfortable", "hotel"]
        }
    },
    "include_accommodations": True,  # ← Enable feature
    "trip_context": {
        "budget": {
            "total": 2000,
            "currency": "USD",
            "breakdown": {"accommodation": 40}
        },
        "accommodation_preference": {
            "type": ["comfortable", "hotel"],
            "star_rating": "3-4",
            "must_have": ["wifi", "pool"]
        },
        "travelers": {
            "adults": 2,
            "children": 0
        },
        "duration_days": 5
    }
})

result = response.json()
print(result["accommodations"])
print(result["accommodation_summary"])
```

#### 2. Response Structure

```json
{
  "itinerary": [
    {"day": 1, "title": "...", "location": "Colombo", ...},
    {"day": 2, "title": "...", "location": "Kandy", ...}
  ],
  "accommodations": {
    "Colombo_Day1-1": [
      {
        "id": "H001",
        "name": "Cinnamon Grand Colombo",
        "rating": 4.5,
        "price": 120.0,
        "total_price": 120.0,
        "nights": 1,
        "address": "77 Galle Road, Colombo",
        "amenities": ["WiFi", "Pool", "Gym", "Restaurant"],
        "check_in": "2026-02-01",
        "check_out": "2026-02-02",
        "reason": "Top-rated luxury option (★4.5)",
        "meta": {"provider": "tripadvisor-mock"}
      }
    ],
    "Kandy_Day2-4": [
      {
        "id": "H002",
        "name": "Earl's Regency Hotel",
        "rating": 4.3,
        "price": 95.0,
        "total_price": 285.0,
        "nights": 3,
        "address": "Kandy Center",
        "amenities": ["WiFi", "Pool", "Spa"],
        "check_in": "2026-02-02",
        "check_out": "2026-02-05",
        "reason": "Excellent value for 3-night stay (★4.3)",
        "meta": {"provider": "tripadvisor-mock"}
      },
      {
        "id": "H003",
        "name": "Hotel Hilltop",
        "rating": 4.0,
        "price": 75.0,
        "total_price": 225.0,
        "nights": 3,
        "check_in": "2026-02-02",
        "check_out": "2026-02-05",
        "reason": "Highly rated option (★4.0)"
      }
    ]
  },
  "accommodation_summary": {
    "total_cities": 2,
    "total_nights": 4,
    "estimated_accommodation_cost": 405.0,
    "accommodation_budget": 800.0,
    "within_budget": true,
    "min_rating_filter": 3.5,
    "budget_per_night": 200.0
  },
  "errors": {}
}
```

---

## Configuration

### Environment Variables

Add these to `travel-planner-service/.env`:

```env
# ============================================================
# ACCOMMODATION INTEGRATION
# ============================================================

# Accommodation Service URL
ACCOMMODATION_SERVICE_URL=http://localhost:8003

# Request timeout (seconds)
ACCOMMODATION_TIMEOUT=15

# Smart Suggestion Limits
MAX_SUGGESTIONS_SHORT=1     # 1 day stays - show only best option
MAX_SUGGESTIONS_MEDIUM=2    # 2-3 day stays - show 2 options
MAX_SUGGESTIONS_LONG=3      # 4+ day stays - show 3 options

# Rating Thresholds
MIN_RATING_LUXURY=4.5       # For luxury preferences
MIN_RATING_COMFORTABLE=3.5  # For comfortable/mid-range preferences
MIN_RATING_MIDRANGE=3.5     # For mid-range preferences
MIN_RATING_BUDGET=3.0       # For budget preferences
MIN_RATING_HOSTEL=3.0       # For hostel preferences

# Budget Allocation
ACCOMMODATION_BUDGET_PCT=40 # % of total budget for accommodation
BUDGET_FLEXIBILITY=1.2      # Allow up to 20% over budget per night
```

### Tuning Guide

#### Increase Suggestions for All Stays
```env
MAX_SUGGESTIONS_SHORT=2     # Show 2 options even for 1-day stays
MAX_SUGGESTIONS_MEDIUM=3    # Show 3 options for 2-3 days
MAX_SUGGESTIONS_LONG=5      # Show 5 options for long stays
```

#### Stricter Quality Filter
```env
MIN_RATING_LUXURY=4.7       # Only show excellent luxury options
MIN_RATING_COMFORTABLE=4.0  # Raise bar for comfortable
MIN_RATING_BUDGET=3.5       # Even budget should be decent
```

#### Adjust Budget Allocation
```env
ACCOMMODATION_BUDGET_PCT=50 # Allocate 50% of budget (luxury trips)
ACCOMMODATION_BUDGET_PCT=30 # Allocate 30% of budget (budget trips)
BUDGET_FLEXIBILITY=1.5      # Allow 50% over budget (more flexibility)
```

---

## API Reference

### Request Model

```python
class PlannerRequest(BaseModel):
    user_id: str
    destination: Union[str, List[str]]
    depart_date: date
    return_date: date
    pax: int = 1
    budget: Optional[float] = None
    prefs: Dict[str, Any] = {}
    
    # NEW: Accommodation feature flags
    include_accommodations: bool = False  # Enable accommodation suggestions
    trip_context: Optional[Dict[str, Any]] = None  # Full trip context
```

### Response Model

```python
class AccommodationSummary(BaseModel):
    total_cities: int = 0
    total_nights: int = 0
    estimated_accommodation_cost: float = 0.0
    accommodation_budget: Optional[float] = None
    within_budget: Optional[bool] = None
    min_rating_filter: float = 3.5
    budget_per_night: Optional[float] = None

class PlannerResponse(BaseModel):
    itinerary: List[ItineraryItem] = []
    errors: Dict[str, str] = {}
    
    # NEW: Accommodation data
    accommodations: Optional[Dict[str, List[Dict[str, Any]]]] = None
    accommodation_summary: Optional[AccommodationSummary] = None
```

### Accommodation Suggester API

```python
class AccommodationSuggester:
    """Main accommodation suggestion class"""
    
    async def suggest_accommodations_for_itinerary(
        self,
        itinerary: List[Dict[str, Any]],
        trip_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Main entry point for accommodation suggestions.
        
        Args:
            itinerary: List of day objects with city, date, etc.
            trip_context: Optional trip context with preferences, budget
        
        Returns:
            {
                'suggestions': {...},  # Accommodations by city
                'summary': {...}       # Cost summary
            }
        """
```

---

## Examples

### Example 1: Single-City Trip with Budget

```python
request = {
    "user_id": "user123",
    "destination": "Colombo",
    "depart_date": "2026-03-01",
    "return_date": "2026-03-03",  # 3 days
    "pax": 2,
    "budget": 1500.0,
    "include_accommodations": True,
    "trip_context": {
        "budget": {"total": 1500, "breakdown": {"accommodation": 40}},
        "accommodation_preference": {"type": ["comfortable"]},
        "duration_days": 3,
        "travelers": {"adults": 2, "children": 0}
    }
}

# Expected result:
# - Budget per night: $1500 * 40% / 3 = $200/night
# - Min rating: 3.5 (comfortable)
# - Max suggestions: 2 (3-day stay)
# - Total accommodation budget: $600
```

### Example 2: Multi-City Trip

```python
request = {
    "user_id": "user456",
    "destination": ["Colombo", "Kandy", "Galle"],
    "depart_date": "2026-04-01",
    "return_date": "2026-04-07",  # 7 days
    "pax": 4,
    "budget": 3000.0,
    "include_accommodations": True,
    "trip_context": {
        "budget": {"total": 3000},
        "accommodation_preference": {"type": ["luxury", "resort"]},
        "duration_days": 7,
        "travelers": {"adults": 4, "children": 0}
    }
}

# Expected result:
# - Budget per night: $3000 * 40% / 7 = ~$171/night
# - Min rating: 4.5 (luxury)
# - Suggestions per city: 1-3 depending on stay duration
# - Total accommodation budget: $1200
```

### Example 3: Budget Backpacker Trip

```python
request = {
    "user_id": "user789",
    "destination": ["Colombo", "Kandy"],
    "depart_date": "2026-05-01",
    "return_date": "2026-05-05",  # 5 days
    "pax": 1,
    "budget": 500.0,
    "include_accommodations": True,
    "trip_context": {
        "budget": {"total": 500},
        "accommodation_preference": {"type": ["hostel", "budget"]},
        "duration_days": 5,
        "travelers": {"adults": 1, "children": 0}
    }
}

# Expected result:
# - Budget per night: $500 * 40% / 5 = $40/night
# - Min rating: 3.0 (budget/hostel)
# - Filters to budget accommodations only
# - Total accommodation budget: $200
```

---

## Testing

### Manual Testing

1. **Start Services**:
   ```bash
   # Start accommodation service
   cd accommodation-service
   python main.py  # Port 8003

   # Start travel planner service
   cd travel-planner-service
   python main.py  # Port 8000
   ```

2. **Test with curl**:
   ```bash
   curl -X POST http://localhost:8000/plan_experience \
     -H "Content-Type: application/json" \
     -d '{
       "user_id": "test123",
       "destination": "Colombo",
       "depart_date": "2026-06-01",
       "return_date": "2026-06-03",
       "pax": 2,
       "budget": 1000.0,
       "include_accommodations": true,
       "trip_context": {
         "budget": {"total": 1000},
         "accommodation_preference": {"type": ["comfortable"]},
         "duration_days": 3,
         "travelers": {"adults": 2}
       }
     }'
   ```

3. **Verify Response**:
   - ✅ `accommodations` field present
   - ✅ `accommodation_summary` shows costs
   - ✅ Number of suggestions matches limits
   - ✅ All ratings >= min_rating_filter
   - ✅ estimated_accommodation_cost calculated

### Unit Testing

```python
# test_accommodation_suggester.py
import pytest
from accommodation_suggester import AccommodationSuggester

@pytest.fixture
def suggester():
    return AccommodationSuggester()

def test_extract_cities_single_city(suggester):
    """Test city extraction for single-city itinerary"""
    itinerary = [
        {"day": 1, "city": "Colombo", "date": "2026-01-01"},
        {"day": 2, "city": "Colombo", "date": "2026-01-02"}
    ]
    cities = suggester.extract_cities_from_itinerary(itinerary)
    
    assert len(cities) == 1
    assert cities[0]["city"] == "Colombo"
    assert cities[0]["duration"] == 2

def test_extract_cities_multi_city(suggester):
    """Test city extraction for multi-city itinerary"""
    itinerary = [
        {"day": 1, "city": "Colombo", "date": "2026-01-01"},
        {"day": 2, "city": "Kandy", "date": "2026-01-02"},
        {"day": 3, "city": "Kandy", "date": "2026-01-03"}
    ]
    cities = suggester.extract_cities_from_itinerary(itinerary)
    
    assert len(cities) == 2
    assert cities[0]["city"] == "Colombo"
    assert cities[0]["duration"] == 1
    assert cities[1]["city"] == "Kandy"
    assert cities[1]["duration"] == 2

def test_get_max_suggestions_for_duration(suggester):
    """Test suggestion limits based on duration"""
    assert suggester.get_max_suggestions_for_duration(1) == 1
    assert suggester.get_max_suggestions_for_duration(2) == 2
    assert suggester.get_max_suggestions_for_duration(3) == 2
    assert suggester.get_max_suggestions_for_duration(4) == 3
    assert suggester.get_max_suggestions_for_duration(7) == 3

def test_get_min_rating_luxury(suggester):
    """Test rating threshold for luxury preference"""
    pref = {"type": ["luxury", "resort"]}
    assert suggester.get_min_rating(pref) == 4.5

def test_get_min_rating_budget(suggester):
    """Test rating threshold for budget preference"""
    pref = {"type": ["budget", "hostel"]}
    assert suggester.get_min_rating(pref) == 3.0

def test_filter_and_rank_accommodations(suggester):
    """Test filtering and ranking logic"""
    accommodations = [
        {"name": "Hotel A", "rating": 4.5, "price": 100, "amenities": ["wifi", "pool"]},
        {"name": "Hotel B", "rating": 4.8, "price": 150, "amenities": ["wifi"]},
        {"name": "Hotel C", "rating": 3.0, "price": 50, "amenities": []}
    ]
    
    result = suggester.filter_and_rank_accommodations(
        accommodations=accommodations,
        min_rating=4.0,
        max_results=2,
        budget_per_night=120
    )
    
    assert len(result) == 2
    assert result[0]["rating"] >= 4.0
    assert result[0]["rating"] >= result[1]["rating"]  # Sorted by rating

def test_calculate_budget_per_night(suggester):
    """Test budget calculation"""
    budget_per_night = suggester.calculate_budget_per_night(
        total_budget=1000,
        duration_days=5,
        budget_breakdown={"accommodation": 40}
    )
    
    assert budget_per_night == 80.0  # $1000 * 40% / 5 days
```

Run tests:
```bash
cd travel-planner-service
pytest test_accommodation_suggester.py -v
```

---

## Troubleshooting

### Issue: No accommodations returned

**Symptoms**:
```json
{
  "accommodations": {},
  "accommodation_summary": {
    "total_cities": 0,
    "estimated_accommodation_cost": 0.0
  }
}
```

**Solutions**:
1. **Check accommodation service is running**:
   ```bash
   curl http://localhost:8003/health
   # Should return: {"status": "ok"}
   ```

2. **Verify ACCOMMODATION_SERVICE_URL**:
   ```bash
   # In travel-planner-service/.env
   ACCOMMODATION_SERVICE_URL=http://localhost:8003  # Correct
   ```

3. **Check logs**:
   ```bash
   # Look for accommodation suggester logs
   grep "accommodation" logs/planner.log
   ```

### Issue: All accommodations filtered out

**Symptoms**:
```json
{
  "accommodations": {"Colombo_Day1-2": []},
  "accommodation_summary": {...}
}
```

**Possible Causes**:
1. **Min rating too high**: Lower `MIN_RATING_*` thresholds
2. **Budget too low**: Accommodations exceed budget
3. **No matching preferences**: Relax filters

**Solutions**:
```env
# Relax rating filters
MIN_RATING_COMFORTABLE=3.0  # Was 3.5
MIN_RATING_BUDGET=2.5       # Was 3.0

# Increase budget flexibility
BUDGET_FLEXIBILITY=1.5      # Allow 50% over budget
```

### Issue: Too many suggestions

**Symptoms**: Getting 5+ suggestions per city

**Solution**: Adjust limits
```env
MAX_SUGGESTIONS_SHORT=1
MAX_SUGGESTIONS_MEDIUM=2
MAX_SUGGESTIONS_LONG=2  # Reduce from 3
```

### Issue: Accommodation service timeout

**Symptoms**:
```
Failed to fetch accommodations for Colombo: timeout
```

**Solutions**:
1. **Increase timeout**:
   ```env
   ACCOMMODATION_TIMEOUT=30  # Increase from 15
   ```

2. **Check accommodation service performance**:
   ```bash
   curl -X POST http://localhost:8003/search \
     -H "Content-Type: application/json" \
     -d '{"city": "Colombo", ...}'
   # Measure response time
   ```

### Issue: Wrong budget allocation

**Symptoms**: Budget per night seems incorrect

**Debug**:
```python
# Check calculation:
# budget_per_night = (total_budget * accommodation_pct / 100) / duration_days

# Example:
# total_budget = $2000
# accommodation_pct = 40%
# duration_days = 5
# Expected: ($2000 * 0.40) / 5 = $160/night
```

**Solution**: Verify `ACCOMMODATION_BUDGET_PCT` setting
```env
ACCOMMODATION_BUDGET_PCT=40  # Should be percentage (not decimal)
```

---

## Performance Considerations

### Caching

The accommodation suggester benefits from caching at multiple levels:

1. **Accommodation service cache**: Caches search results per city/date
2. **Planner service cache**: Can cache itinerary + accommodations together

**Recommendation**: Enable Redis for better performance
```env
REDIS_URL=redis://localhost:6379/0
```

### Parallel Requests

For multi-city itineraries, accommodation requests are made sequentially per city. For better performance, consider:

```python
# Future enhancement: Parallel accommodation fetching
import asyncio

async def fetch_all_accommodations(cities):
    tasks = [
        search_accommodations(city, check_in, check_out)
        for city, check_in, check_out in cities
    ]
    return await asyncio.gather(*tasks)
```

### Rate Limiting

If accommodation service has rate limits:

```env
# Add delay between requests (not yet implemented)
ACCOMMODATION_REQUEST_DELAY=0.5  # 0.5 seconds between requests
```

---

## Future Enhancements

### Planned Features

1. **User Reviews Integration**: Show top user reviews for each accommodation
2. **Photo Gallery**: Include accommodation photos
3. **Availability Checking**: Real-time availability from booking APIs
4. **Price Comparison**: Compare prices across multiple providers
5. **Booking Integration**: Direct booking links
6. **Amenity Filtering**: Filter by must-have amenities (pool, wifi, etc.)
7. **Location Scoring**: Score accommodations by proximity to itinerary activities
8. **ML-Based Ranking**: Learn from user selections to improve recommendations

### Potential Integrations

- **Booking.com API**: Real accommodations with real-time pricing
- **Airbnb API**: Alternative accommodation types
- **TripAdvisor API**: Reviews and ratings
- **Google Hotels**: Hotel search and comparison

---

## Support

For questions or issues:
1. Check logs: `logs/travel-planner.log`
2. Review configuration: `travel-planner-service/.env`
3. Test accommodation service independently: `curl http://localhost:8003/search`
4. Check this documentation's troubleshooting section

---

**Feature Status**: ✅ Production Ready  
**Version**: 1.0.0  
**Last Updated**: January 2026  
**Maintainer**: Travel Planner Team
