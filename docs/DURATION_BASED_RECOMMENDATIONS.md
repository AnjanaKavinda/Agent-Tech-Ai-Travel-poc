# Duration-Based Restaurant Recommendations

## Overview
The dining service now intelligently adjusts the number of restaurant recommendations based on the duration of stay at each location, avoiding unnecessary API calls and providing more relevant results.

## Implementation

### Key Changes

1. **Duration Calculation Function** (`_calculate_meal_recommendations`)
   - Analyzes the time between `in_date` and `out_date` for each location
   - Returns optimized restaurant counts for breakfast, lunch, and dinner

2. **Smart Scaling Logic**
   - **1 day (day trip)**: 3 restaurants per meal type (9 total)
   - **2-3 days (short break)**: 5 restaurants per meal type (15 total)
   - **4-7 days (vacation)**: 6-8 restaurants per meal type (18-24 total)
   - **8+ days (extended trip)**: 8-10 restaurants per meal type (24-30 total)

3. **Efficiency Benefits**
   - Reduces Google Places API calls
   - Provides appropriate variety without overwhelming users
   - Accounts for repeat visits to favorite restaurants
   - Considers that not all meals will be eaten out

## Example Results

```
Duration        Breakfast    Lunch    Dinner    Total    Coverage
----------------------------------------------------------------
1 day           3            3        3         9        300%
2 days          5            5        5         15       250%
3 days          5            5        5         15       167%
5 days          8            8        8         24       160%
7 days          8            8        8         24       114%
10 days         9            9        9         27       90%
```

*Coverage = (Total Recommendations / Theoretical Meals) × 100%*

## Rationale

The coverage percentages show the intelligent scaling:
- **Short trips**: More options than meals (300%) gives flexibility
- **Medium trips**: Balanced variety (150-160%) with room for repeats
- **Long trips**: Realistic coverage (90-114%) as people develop favorites

## API Efficiency

Before this change:
- Always fetched 45 restaurants (15 per meal × 3 meals)
- Same number regardless of 1-day or 14-day stay

After this change:
- 1-day trip: 9 restaurants (80% reduction)
- 2-day trip: 15 restaurants (67% reduction)
- 7-day trip: 24 restaurants (47% reduction)
- 14-day trip: 30 restaurants (33% reduction)

## Testing

Run the test suite to verify:
```bash
# Quick test with single duration
py test_dining_service.py

# Comprehensive comparison across durations
py test_quick_comparison.py

# Full duration test suite
py test_duration_restaurants.py

# Multi-city test (3 cities with different durations)
py test_multi_city.py

# Comprehensive multi-city scenarios (4 test scenarios)
py test_comprehensive_multi_city.py
```

### Multi-City Test Results

All multi-city tests passed ✅:

**Test 1: Realistic European Tour**
- Barcelona (2 days): 15 restaurants
- Madrid (4 days): 24 restaurants
- Lisbon (3 days): 15 restaurants

**Test 2: Equal Duration Multi-City**
- Venice, Florence, Milan (3 days each): 15 restaurants each

**Test 3: Extreme Duration Differences**
- Dubai (1 day): 9 restaurants
- Tokyo (12 days): 27 restaurants

**Test 4: Multi-Stop Asian Tour (5 cities)**
- Bangkok, Singapore (2 days each): 15 restaurants each
- Kuala Lumpur (3 days): 15 restaurants
- Hong Kong (4 days): 24 restaurants
- Seoul (5 days): 24 restaurants

### Multi-City Features Verified

✅ **Independent Duration Calculation**: Each city's duration is calculated separately
✅ **Correct Scaling**: Each city gets appropriate recommendations based on its stay duration
✅ **Multiple Cities Support**: Handles 2-5+ cities in a single request
✅ **Extreme Differences**: Works correctly with 1-day and 12-day stays in same request
✅ **Cache Optimization**: Separate caching per city with date-specific keys

## Cache Key Update

The cache key now includes the date range to ensure duration-specific results are cached correctly:
```python
cache_key = f"dining:{city}:{preferences}:{in_date}:{out_date}"
```

## Future Enhancements

Potential improvements:
1. Consider proximity to attractions for location-based filtering
2. Factor in meal preferences (e.g., fewer breakfast spots if hotel includes breakfast)
3. Weight recommendations based on opening hours relative to stay dates
4. Add ML-based prediction of how many unique restaurants users typically try

## Notes

- Minimum of 3 restaurants per meal type to ensure adequate choice
- Fallback logic ensures robustness even with insufficient data
- Logging tracks duration and resulting recommendation counts
