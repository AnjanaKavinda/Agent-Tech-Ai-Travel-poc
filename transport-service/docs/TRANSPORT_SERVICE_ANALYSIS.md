# Transport Service - Analysis & Testing Report

## Overview

The **transport-service** is a complex microservice that orchestrates multi-city itinerary generation using:
- LLM (Large Language Model) for intelligent planning
- Google Grounded Search for real-world data
- Route optimization algorithms
- Day-by-day schedule generation

**Port:** 8010  
**Status:** Running (health checks pass ✅)  
**Main Issue:** LLM integration failures (502 Bad Gateway)

---

## Test Results

### ✅ Passing Tests
1. **Health Check** (`/health`) - Service is running
2. **Readiness Check** (`/readyz`) - Service is ready to accept requests

### ❌ Failing Tests
1. **Multi-City Itinerary** (`/plan_from_candidates`) - LLM generation fails
2. **Single-City Itinerary** (`/plan_from_candidates`) - LLM generation fails

**Error:** `502 Bad Gateway - downstream_error: could not generate high-level itinerary`

---

## Service Architecture

### Endpoints

#### 1. `/health` (GET)
- **Purpose:** Basic health check
- **Status:** ✅ Working
- **Response:** `{"status": "ok"}`

#### 2. `/readyz` (GET)
- **Purpose:** Readiness check
- **Status:** ✅ Working
- **Response:** `{"status": "ready"}`

#### 3. `/plan_from_candidates` (POST)
- **Purpose:** Generate comprehensive itinerary from travel-planner candidates
- **Status:** ⚠️ Service running but LLM integration failing
- **Process:**
  1. Accept candidates (sightseeing, dining, transport)
  2. Build experience hierarchy (countries → regions → cities)
  3. Call LLM to generate high-level itinerary
  4. Generate day-by-day schedules for each city
  5. Optimize route using `build_route_optz_data()`
  6. Merge and return comprehensive itinerary

#### 4. `/manage_day_wise_itinerary` (POST)
- **Purpose:** Full itinerary management with updates
- **Status:** ⚠️ Same LLM integration issue
- **Features:**
  - Create new itineraries
  - Update existing itineraries
  - Add/remove countries, regions, cities, experiences
  - Maintain state per user_id

---

## Current Capabilities

### ✅ Implemented Features

1. **State Management**
   - Per-user state storage (`_global_user_states`)
   - Thread-safe with asyncio locks
   - Supports itinerary updates

2. **Route Optimization**
   - `build_route_optz_data()` - Build route optimization data
   - `sanitize_route_data()` - Clean and validate routes
   - Minimize backtracking between cities

3. **Experience Management**
   - Hierarchical structure (countries → regions → cities → experiences)
   - Image normalization
   - Coordinate handling
   - Experience hydration

4. **Date Management**
   - Day-wise itinerary generation
   - Date range calculations
   - Padding to meet requested total days

5. **LLM Integration** (Configured but failing)
   - Gemini AI client
   - Grounded Google Search
   - System instructions for itinerary generation
   - Time allocation algorithms

---

## Issues Identified

### 🔴 Critical: LLM Generation Failures

**Error Message:** `downstream_error: could not generate high-level itinerary`

**Possible Causes:**
1. **API Key Issues:**
   - Missing or invalid `GEMINI_API_KEY` in `.env`
   - API key quota exceeded
   - API key permissions incorrect

2. **Google Search Integration:**
   - Grounded search API not configured
   - Search API key missing
   - Search API rate limits

3. **Prompt/Schema Issues:**
   - LLM prompt too complex
   - Response parsing failures
   - Schema validation errors

4. **Timeout Issues:**
   - LLM taking too long to respond
   - Network timeouts
   - Service timeouts

**Impact:** Service cannot generate itineraries, making it non-functional for primary use case

---

## Optimization Opportunities

### 🎯 High Priority Optimizations

#### 1. **Duration-Based Planning** (Similar to dining/sightseeing)
Currently, the service accepts experiences but doesn't intelligently filter based on trip duration.

**Recommended Implementation:**
```python
def optimize_experiences_by_duration(
    experiences: List[Dict],
    days_in_city: int,
    pace: str = "moderate"
) -> List[Dict]:
    """
    Filter experiences based on available time in each city.
    
    - 1 day: 2-3 must-see experiences
    - 2 days: 4-6 experiences
    - 3+ days: 6-10 experiences
    - Adjust for pace (relaxed vs. packed)
    """
    # Calculate max experiences
    if days_in_city == 1:
        max_exp = 3 if pace == "packed" else 2
    elif days_in_city == 2:
        max_exp = 6 if pace == "packed" else 4
    else:
        max_exp = min(days_in_city * 3, 10)
    
    # Filter by rating and return top N
    sorted_exp = sorted(
        experiences,
        key=lambda x: x.get('rating', 0),
        reverse=True
    )
    return sorted_exp[:max_exp]
```

#### 2. **Parallel City Processing**
Currently processes cities sequentially in `generate_single_city_itinerary_via_llm()`.

**Recommended Implementation:**
```python
async def generate_multi_city_itineraries_parallel(
    cities: List[Dict],
    ...
) -> Dict[str, Any]:
    """
    Generate itineraries for multiple cities in parallel.
    Uses asyncio.gather() like dining/sightseeing services.
    """
    tasks = [
        generate_single_city_itinerary_via_llm(city, ...)
        for city in cities
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Handle results and exceptions
    city_itineraries = {}
    for city, result in zip(cities, results):
        if isinstance(result, Exception):
            logger.error(f"Failed for {city['name']}: {result}")
        else:
            city_itineraries[city['id']] = result
    
    return city_itineraries
```

**Expected Impact:** 2-4x speedup for multi-city itineraries

#### 3. **Caching Strategy**
No caching currently implemented for itinerary generation.

**Recommended Implementation:**
```python
from redis import asyncio as aioredis

async def get_cached_itinerary(
    city_id: str,
    experiences: List[str],
    days: int,
    cache_ttl: int = 3600  # 1 hour
) -> Optional[Dict]:
    """
    Cache generated itineraries by city, experiences, and duration.
    """
    cache_key = f"itinerary:{city_id}:{'-'.join(sorted(experiences))}:{days}"
    cached = await redis_client.get(cache_key)
    
    if cached:
        logger.info(f"Cache hit for {city_id}")
        return json.loads(cached)
    
    return None

async def cache_itinerary(
    city_id: str,
    experiences: List[str],
    days: int,
    itinerary: Dict,
    cache_ttl: int = 3600
):
    """Store generated itinerary in cache."""
    cache_key = f"itinerary:{city_id}:{'-'.join(sorted(experiences))}:{days}"
    await redis_client.setex(
        cache_key,
        cache_ttl,
        json.dumps(itinerary)
    )
```

**Expected Impact:** 90%+ response time reduction for repeated queries

#### 4. **Route Optimization Enhancement**
Current `build_route_optz_data()` exists but could be enhanced.

**Recommended Enhancements:**
- Integrate with travel-planner's `optimize_city_sequence()` function
- Calculate actual distances using haversine formula
- Consider transportation availability (trains, flights, ferries)
- Estimate actual travel times between cities

```python
from travel_planner.utils import optimize_city_sequence, haversine_distance

def enhance_route_optimization(cities: List[Dict]) -> List[Dict]:
    """
    Enhanced route optimization using shared utilities.
    """
    # Add coordinates to cities
    for city in cities:
        city['latitude'] = city.get('coordinates', [0, 0])[0]
        city['longitude'] = city.get('coordinates', [0, 0])[1]
    
    # Optimize sequence
    optimized = optimize_city_sequence(cities)
    
    # Calculate distances
    total_distance = 0
    for i in range(len(optimized) - 1):
        dist = haversine_distance(
            optimized[i]['latitude'], optimized[i]['longitude'],
            optimized[i+1]['latitude'], optimized[i+1]['longitude']
        )
        optimized[i]['distance_to_next'] = dist
        total_distance += dist
    
    return optimized, total_distance
```

---

## Testing Recommendations

### Unit Tests Needed
1. **Experience Hierarchy Building** - Test `_experiences_from_candidates()`
2. **Image Normalization** - Test `_normalize_images()`
3. **Coordinate Parsing** - Test `_norm_coords()`
4. **Date Calculations** - Test `_compute_requested_total_days()`
5. **Route Data Sanitization** - Test `sanitize_route_data()`

### Integration Tests Needed
1. **Mock LLM Responses** - Test without actual API calls
2. **Multi-City Scenarios** - Test with 2, 3, 5, 10 cities
3. **Update Flows** - Test adding/removing cities/experiences
4. **Error Handling** - Test invalid inputs, missing data

### Performance Tests Needed
1. **Load Testing** - Concurrent requests
2. **Large Itineraries** - 10+ cities, 100+ experiences
3. **Response Time** - Measure LLM generation time
4. **Memory Usage** - Monitor state storage

---

## Dependencies & Configuration

### Required Environment Variables
```
# LLM Configuration
GEMINI_API_KEY=your_gemini_api_key_here
GOOGLE_SEARCH_API_KEY=your_search_key_here  # If using grounded search

# Service Configuration
PORT=8010
LOG_LEVEL=INFO

# Database (if using persistence)
DATABASE_URL=postgresql://...
```

### Python Dependencies
```
fastapi
uvicorn
pydantic
python-dotenv
google-generativeai (for Gemini)
asyncio
```

---

## Comparison with Other Services

| Feature | Dining Service | Sightseeing Service | Transport Service |
|---------|----------------|---------------------|-------------------|
| **Duration-based filtering** | ✅ Yes | ✅ Yes | ❌ No |
| **Parallel processing** | ✅ Yes | ✅ Yes | ❌ No |
| **Caching** | ✅ Redis | ✅ Redis | ❌ No |
| **Route optimization** | N/A | N/A | ⚠️ Basic |
| **LLM integration** | ❌ No | ✅ Gemini | ⚠️ Failing |
| **Multi-city support** | ✅ Yes | ✅ Yes | ✅ Yes |
| **Health checks** | ✅ Yes | ✅ Yes | ✅ Yes |

**Gap Analysis:**
- Transport service lacks the optimizations present in dining/sightseeing
- No caching = slower repeated requests
- No parallel processing = slower multi-city generation
- LLM issues make service currently non-functional

---

## Recommended Action Plan

### Phase 1: Fix Critical Issues ⚠️ URGENT
1. **Debug LLM Integration**
   - Check API keys
   - Review error logs in detail
   - Test Gemini API connection separately
   - Verify grounded search configuration

2. **Add Fallback Mechanism**
   - If LLM fails, return basic itinerary
   - Use rule-based generation as fallback
   - Ensure service remains functional

### Phase 2: Add Optimizations 🚀
1. **Duration-Based Filtering**
   - Implement experience filtering by trip duration
   - Add pace consideration (relaxed vs. packed)

2. **Parallel Processing**
   - Implement `asyncio.gather()` for multi-city generation
   - Expected 2-4x speedup

3. **Caching Layer**
   - Add Redis caching for generated itineraries
   - 90%+ response time improvement

### Phase 3: Enhanced Features 💡
1. **Route Optimization**
   - Integrate with travel-planner's optimization functions
   - Add distance calculations
   - Consider transportation modes

2. **Comprehensive Testing**
   - Unit tests for all utility functions
   - Integration tests with mock LLM
   - Performance benchmarks

---

## Conclusion

**Current Status:** ⚠️ Service running but non-functional for main use case

**Strengths:**
- ✅ Well-structured code
- ✅ Comprehensive state management
- ✅ Good error handling
- ✅ Health checks operational

**Weaknesses:**
- ❌ LLM integration failing (critical)
- ❌ No caching (performance issue)
- ❌ No parallel processing (performance issue)
- ❌ Limited optimization compared to other services

**Priority:** **HIGH** - Fix LLM issues first, then add optimizations

**Estimated Effort:**
- LLM debugging: 2-4 hours
- Duration filtering: 2-3 hours
- Parallel processing: 3-4 hours
- Caching: 2-3 hours
- **Total: 9-14 hours**

**Expected Improvements After Optimization:**
- ✅ 90%+ faster response (with caching)
- ✅ 2-4x faster multi-city generation (parallel)
- ✅ Better user experience (duration-aware)
- ✅ Consistent with other services (standard optimizations)
