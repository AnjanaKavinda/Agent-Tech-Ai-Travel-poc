# Comprehensive Planning System Fix

## 🔴 **CRITICAL ISSUES IDENTIFIED**

### 1. **Poor Time-Based Planning**
**Problem**: Itinerary blocks don't properly segment by morning/afternoon/evening/night with appropriate activities
- Morning blocks showing temples/viewpoints ✅ (correct)
- Afternoon blocks mixing multiple unrelated activities  
- Evening blocks with wrong activity types
- Night blocks with generic "Relaxed Evening" instead of specific plans
- Day 4 entirely filled with placeholder "Leisure morning", "Optional sightseeing"

**Impact**: User experience degraded, activities not scheduled at optimal times

### 2. **Missing Multiple Options**
**Problem**: System shows only 1 option per category instead of 3 options with ratings
- Accommodations: NULL (not even 1 option!)
- Dining: 1 restaurant per block (should show 3 options ranked by rating)
- Sightseeing: 1 activity per block (should show 3 alternatives)

**Impact**: Users have no choice, cannot compare options

### 3. **Inaccurate Data & Image Mismatch**
**Problem**: Images and information don't match actual places
- "Kandy Viewpoint" has NO images (images: [])
- Some experiences have wrong/generic information
- Photo URLs work but may not match the actual place

**Root Cause**: 
- Google Places API Text Search may return wrong places for generic queries
- Need to validate place_id matches expected location
- Need better query formulation for accurate results

### 4. **No Accommodation Integration**
**Problem**: "accommodations": null in response, but accommodation_suggester.py exists
- Accommodation service exists but not being called
- No hotel integration in itinerary blocks
- Users don't know where to stay

**Impact**: Incomplete travel planning

### 5. **Generic Padding for Day 4**
**Problem**: Instead of real activities, Day 4 shows:
- "Leisure morning" - Free time; explore at your own pace
- "Optional sightseeing" - Choose any site of interest or relax
- "Dinner & wind down" - Enjoy dinner and plan the next day

**Root Cause**: `_pad_to_total_days()` function creates generic blocks instead of:
- Suggesting more real experiences from sightseeing/dining services
- OR properly marking as "Buffer Day" with specific local recommendations

---

## 🛠️ **COMPREHENSIVE FIX STRATEGY**

### **Phase 1: Fix Time-Based Activity Allocation** ⏰

#### **1.1 Enhance LLM System Instructions**

**File**: `transport-service/utilit_system_instructions_schemas.py`

**Changes Needed**:

```python
SINGLE_CITY_ITINERARY_SYSTEM_INSTRUCTIONS = """
...existing instructions...

## ⏰ TIME-BASED ACTIVITY RULES

### Morning Block (6:00 AM - 12:00 PM)
**Energy Level**: HIGH
**Best For**:
- Sunrise viewpoints & photography spots
- Temples & religious sites (often open early, less crowded)
- Markets & local life experiences
- Nature activities (hiking, wildlife, gardens)
- Physical activities requiring energy

**Avoid**: Heavy meals, indoor museums (save for afternoon), nightlife venues

### Afternoon Block (12:00 PM - 5:00 PM)
**Energy Level**: MODERATE (post-lunch dip consideration)
**Best For**:
- Museums & cultural sites (air-conditioned comfort)
- Shopping & craft centers
- Tea/coffee plantations
- Leisurely boat rides
- Cooking classes or workshops

**Include**: Lunch dining experience (12:30 PM - 2:00 PM window)

**Avoid**: Strenuous hiking, sunrise/sunset spots

### Evening Block (5:00 PM - 9:00 PM)
**Energy Level**: MODERATE-HIGH (refreshed after rest)
**Best For**:
- Sunset viewpoints & photography
- Evening markets & street food
- Cultural performances (dance, music shows)
- Riverside/lakeside walks
- Relaxed sightseeing with cooler weather

**Include**: Dinner dining experience (7:00 PM - 9:00 PM window)

**Avoid**: Early morning activities, sites that close before sunset

### Night Block (9:00 PM - 12:00 AM)
**Energy Level**: LOW (winding down)
**Best For**:
- Hotel/accommodation return & rest
- Light evening strolls near accommodation
- Hotel spa/wellness activities
- Evening drinks at hotel bar or nearby
- Planning next day's activities

**Avoid**: Active sightseeing, long-distance travel, new explorations

## 🍽️ DINING INTEGRATION RULES

1. **Lunch**: MUST be scheduled in afternoon block (12:30-14:00)
   - If `dining_context` provided: Select from lunch-appropriate options
   - If not provided: Add generic "Lunch at local restaurant" placeholder
   
2. **Dinner**: MUST be scheduled in evening block (19:00-21:00)
   - If `dining_context` provided: Select from dinner-appropriate options
   - If not provided: Add generic "Dinner at local restaurant" placeholder

3. **Breakfast**: Usually at accommodation, mention in morning block description
   - "Start your day with breakfast at your hotel, then..."

## 🏨 ACCOMMODATION INTEGRATION RULES

1. **Every Night Block**: MUST mention accommodation
   - "Return to [Accommodation Name] for rest"
   - "Evening at hotel with spa facilities available"
   - Never generic "Relaxed Evening" without accommodation context

2. **Morning Block**: Can reference accommodation  
   - "After breakfast at [Accommodation Name]..."
   
3. **If accommodation_context empty**: Use generic
   - "Return to your hotel/accommodation for rest"

"""
```

#### **1.2 Enhance Dining Service Integration**

**File**: `transport-service/main.py`

**Current Code** (line ~799):
```python
dining_service_base_url = os.getenv("DINING_SERVICE_URL")
if dining_service_base_url:
    try:
        final_itinerary = await enrich_itinerary_with_closest_restaurants(
            final_itinerary,
            dining_service_base_url,
        )
    except Exception as e:
        logger.exception("failed to enrich itinerary with closest_restaurants: %s", e)
```

**Problem**: This only enriches with "closest" restaurants, doesn't provide multiple options

**New Approach**: Modify to fetch TOP 3 restaurants per meal time per day

### **Phase 2: Implement Multiple Options System** 🎯

#### **2.1 Create Multi-Option Response Schema**

**File**: `shared/schemas/itinerary.py` (create if doesn't exist)

```python
from pydantic import BaseModel, Field
from typing import List, Optional

class ExperienceOption(BaseModel):
    """Single experience option with all metadata"""
    experience_id: str
    name: str
    images: List[str] = Field(default_factory=list)
    coordinates: List[float]
    rating: Optional[float] = None
    place_id: Optional[str] = None
    map_url: Optional[str] = None
    directions_url: Optional[str] = None
    operation_hours: str = "N/A"
    price: Optional[str] = None
    description: Optional[str] = None
    
class MultiOptionExperience(BaseModel):
    """Multiple options for a single experience slot"""
    primary_option: ExperienceOption  # Recommended/selected
    alternatives: List[ExperienceOption] = Field(default_factory=list, max_length=2)  # 2 alternatives
    category: str  # "sightseeing", "dining", "accommodation"
    
class AccommodationOption(BaseModel):
    """Accommodation with complete details"""
    accommodation_id: str
    name: str
    images: List[str] = Field(default_factory=list)
    coordinates: List[float]
    rating: Optional[float] = None
    place_id: Optional[str] = None
    map_url: Optional[str] = None
    price_range: Optional[str] = None  # "$", "$$", "$$$", "$$$$"
    amenities: List[str] = Field(default_factory=list)
    address: Optional[str] = None
    phone: Optional[str] = None
    
class MultiOptionAccommodation(BaseModel):
    """Multiple accommodation options per day"""
    primary_option: AccommodationOption
    alternatives: List[AccommodationOption] = Field(default_factory=list, max_length=2)
```

#### **2.2 Enhance Travel-Planner to Fetch Multiple Options**

**File**: `travel-planner-service/main.py`

**New Function**:
```python
async def _fetch_multiple_sightseeing_options(
    city: str, 
    interests: List[str], 
    limit_per_query: int = 5
) -> List[Dict[str, Any]]:
    """
    Fetch multiple sightseeing options (aim for 3x needed for alternatives)
    """
    # Implementation: Call sightseeing service with higher limit
    # Return top options by rating
    pass

async def _fetch_multiple_dining_options(
    coordinates: List[float],
    meal_type: str,  # "lunch", "dinner"
    limit: int = 9  # 3 per meal * 3 options
) -> List[Dict[str, Any]]:
    """
    Fetch multiple dining options near given coordinates
    """
    # Implementation: Call dining service with meal_type filter
    pass

async def _fetch_accommodation_options(
    city: str,
    checkin_date: str,
    checkout_date: str,
    budget_range: str,
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Fetch accommodation options for the city/dates
    """
    # Implementation: Call accommodation service
    pass
```

### **Phase 3: Fix Data Accuracy & Image Validation** 🔍

#### **3.1 Implement Place Validation in Sightseeing Service**

**File**: `sightseeing-service/utils.py`

**Add Validation Function**:
```python
def validate_place_accuracy(
    query: str,
    place_result: Dict[str, Any],
    expected_location: Optional[Dict[str, float]] = None  # {"lat": X, "lng": Y}
) -> float:
    """
    Validate if returned place matches the query intent
    Returns confidence score 0-1
    """
    confidence = 0.0
    
    # Check 1: Name similarity
    place_name = place_result.get("displayName", {}).get("text", "")
    name_similarity = calculate_string_similarity(query, place_name)
    confidence += name_similarity * 0.4
    
    # Check 2: Location proximity (if expected location provided)
    if expected_location:
        place_coords = place_result.get("location", {})
        distance_km = calculate_distance(
            expected_location["lat"], expected_location["lng"],
            place_coords.get("latitude"), place_coords.get("longitude")
        )
        # Within 5km = high confidence
        proximity_score = max(0, 1 - (distance_km / 5.0))
        confidence += proximity_score * 0.4
    
    # Check 3: Has photos (indicator of real place)
    has_photos = len(place_result.get("photos", [])) > 0
    if has_photos:
        confidence += 0.2
        
    return confidence

async def search_and_validate(query: str, city_coords: Dict[str, float]) -> List[Dict]:
    """
    Search with validation, filter out low-confidence results
    """
    raw_results = await text_search(query)
    
    validated = []
    for place in raw_results:
        confidence = validate_place_accuracy(query, place, city_coords)
        if confidence >= 0.6:  # 60% confidence threshold
            place["_confidence"] = confidence
            validated.append(place)
    
    # Sort by confidence * rating
    validated.sort(
        key=lambda p: p.get("_confidence", 0) * p.get("rating", 0),
        reverse=True
    )
    
    return validated
```

#### **3.2 Enhance Query Formulation**

**File**: `sightseeing-service/main.py`

**Improve Query Construction**:
```python
def build_specific_query(item_name: str, city: str, category: Optional[str] = None) -> str:
    """
    Build more specific queries to get accurate results
    """
    # For generic names like "Kandy Viewpoint", add specificity
    if "viewpoint" in item_name.lower() and not any(x in item_name.lower() for x in ["summit", "peak", "hill"]):
        # Add famous viewpoint qualifier
        return f"{item_name} scenic viewpoint landmark in {city}"
    
    if category:
        return f"{item_name} {category} in {city}"
    
    return f"{item_name} in {city}"
```

### **Phase 4: Integrate Accommodation Service** 🏨

#### **4.1 Enable Accommodation Fetching in Travel-Planner**

**File**: `travel-planner-service/main.py`

**Find** (around line 20-30):
```python
from accommodation_suggester import AccommodationSuggester
```

**Add After Sightseeing/Dining Calls**:
```python
async def _build_accommodation_candidates(
    city: str,
    date_range: Dict[str, str],  # {"start_date": "2026-04-15", "end_date": "2026-04-18"}
    budget: Optional[float] = None,
    pax: int = 2
) -> List[Dict[str, Any]]:
    """
    Fetch accommodation options for the city
    """
    try:
        accommod_url = os.getenv("ACCOMMODATION_URL", "http://localhost:8006/accommodation")
        
        # Determine budget range
        budget_per_night = (budget / get_num_nights(date_range)) if budget else None
        price_range = determine_price_range(budget_per_night)  # "$", "$$", "$$$", "$$$$"
        
        payload = {
            "city": city,
            "checkin_date": date_range["start_date"],
            "checkout_date": date_range["end_date"],
            "guests": pax,
            "price_range": price_range,
            "limit": 5  # Top 5 options
        }
        
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(accommod_url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            
        accommodations = data.get("results", [])
        
        # Normalize to standard format
        normalized = []
        for acc in accommodations:
            normalized.append({
                "id": acc.get("place_id") or acc.get("id"),
                "name": acc.get("name") or acc.get("displayName", {}).get("text"),
                "images": acc.get("images", []),
                "rating": acc.get("rating"),
                "place_id": acc.get("place_id"),
                "coordinates": [acc.get("lat"), acc.get("lng")],
                "map_url": acc.get("map_url"),
                "price_range": acc.get("price_range") or acc.get("priceLevel"),
                "amenities": acc.get("amenities", []),
                "address": acc.get("address") or acc.get("formattedAddress"),
                "phone": acc.get("phone") or acc.get("nationalPhoneNumber"),
            })
        
        logger.info(f"✅ Found {len(normalized)} accommodation options for {city}")
        return normalized
        
    except Exception as e:
        logger.exception(f"Failed to fetch accommodations for {city}: {e}")
        return []
```

#### **4.2 Include Accommodations in Planner Response**

**File**: `travel-planner-service/main.py`

**Modify** `/plan` endpoint to include accommodations:
```python
@app.post("/plan")
async def plan_itinerary(req: PlanRequest) -> PlanResponse:
    # ... existing code ...
    
    # Fetch accommodations
    accommodation_candidates = []
    if req.date_range:
        accommodation_candidates = await _build_accommodation_candidates(
            city=req.city,
            date_range=req.date_range,
            budget=req.budget,
            pax=req.pax
        )
    
    # Build final payload
    payload = {
        "user_id": req.user_id,
        "thread_id": req.thread_id,
        "city": req.city,
        "candidates": sight_candidates + dining_candidates,
        "accommodations": accommodation_candidates,  # ✅ ADD THIS
        "date_range": req.date_range,
        "prefs": prefs,
        "budget": req.budget,
        "pax": req.pax,
        "origin": req.origin
    }
    
    # ... rest of code ...
```

### **Phase 5: Fix Day Padding Logic** 📅

#### **5.1 Replace Generic Padding with Real Suggestions**

**File**: `transport-service/main.py`

**Current Code** (around line 460-530):
```python
def _pad_to_total_days(itinerary: Dict, requested_total_days: int, city: str) -> Dict:
    """Pad itinerary with generic blocks to reach requested total days"""
    # Current implementation creates generic placeholder blocks
```

**Enhanced Implementation**:
```python
def _pad_to_total_days_smart(
    itinerary: Dict, 
    requested_total_days: int, 
    city: str,
    remaining_experiences: List[Dict[str, Any]],  # ✅ NEW: unused experiences
    remaining_dining: List[Dict[str, Any]]  # ✅ NEW: unused dining options
) -> Dict:
    """
    Smart padding with real suggestions or proper buffer day marking
    """
    current_days = len(itinerary)
    days_to_add = requested_total_days - current_days
    
    if days_to_add <= 0:
        return itinerary
    
    for day_num in range(current_days + 1, requested_total_days + 1):
        day_key = f"Day {day_num}"
        
        # Check if we have remaining experiences
        if remaining_experiences or remaining_dining:
            # Create real day with remaining activities
            itinerary[day_key] = _build_buffer_day_with_activities(
                day_num=day_num,
                city=city,
                experiences=remaining_experiences[:3],  # Use up to 3
                dining=remaining_dining[:2]  # Use up to 2
            )
            # Remove used items
            remaining_experiences = remaining_experiences[3:]
            remaining_dining = remaining_dining[2:]
        else:
            # No more activities, create proper buffer day
            itinerary[day_key] = _build_proper_buffer_day(
                day_num=day_num,
                city=city
            )
    
    return itinerary

def _build_buffer_day_with_activities(
    day_num: int,
    city: str,
    experiences: List[Dict],
    dining: List[Dict]
) -> Dict:
    """Build a day using remaining/alternative experiences"""
    return {
        "day_id": f"day_{day_num}",
        "title": f"Additional {city} Exploration",
        "description": f"Discover more of {city} with these alternative experiences",
        "blocks": [
            {
                "block_name": "morning",
                "block_id": f"day_{day_num}_block_1",
                "title": experiences[0]["name"] if experiences else "Morning Exploration",
                "description": f"Visit {experiences[0]['name']}" if experiences else "Explore the city at your own pace",
                "reason": "Additional sightseeing opportunity",
                "experiences_time_allocation": {
                    experiences[0]["id"]: "2-3 hours exploring"
                } if experiences else {}
            },
            # ... add afternoon with lunch & activity, evening with dinner ...
        ]
    }

def _build_proper_buffer_day(day_num: int, city: str) -> Dict:
    """Build a proper buffer/rest day with context"""
    return {
        "day_id": f"day_{day_num}",
        "title": f"Flexible Day in {city}",
        "description": f"A buffer day to relax, catch up on rest, or revisit your favorite spots in {city}",
        "blocks": [
            {
                "block_name": "morning",
                "block_id": f"day_{day_num}_block_1",
                "title": "Leisurely Morning",
                "description": "Sleep in, enjoy a long breakfast at your accommodation, and start the day at your own pace. Consider revisiting a favorite cafe or taking a walk in a nearby park.",
                "reason": "Rest and flexibility after busy days",
                "experiences_time_allocation": {}
            },
            {
                "block_name": "afternoon",
                "block_id": f"day_{day_num}_block_2",
                "title": "Personal Time & Shopping",
                "description": "Use this time for shopping for souvenirs, getting a massage/spa treatment, or revisiting any attraction you particularly enjoyed. Lunch at a restaurant you've been wanting to try.",
                "reason": "Personal preferences and catching up",
                "experiences_time_allocation": {}
            },
            {
                "block_name": "evening",
                "block_id": f"day_{day_num}_block_3",
                "title": "Final Evening in {city}",
                "description": "Enjoy a special farewell dinner at one of the top-rated restaurants. Take an evening stroll to soak in the atmosphere one last time.",
                "reason": "Memorable conclusion to stay",
                "experiences_time_allocation": {}
            },
            {
                "block_name": "night",
                "block_id": f"day_{day_num}_block_4",
                "title": "Rest & Pack",
                "description": "Return to accommodation, organize belongings, and prepare for upcoming travel. Ensure adequate rest before next day's activities or departure.",
                "reason": "Practical preparation",
                "experiences_time_allocation": {}
            }
        ]
    }
```

---

## 📋 **IMPLEMENTATION CHECKLIST**

### High Priority (Must Fix)
- [ ] Phase 1.1: Enhance LLM time-based activity rules
- [ ] Phase 1.2: Fix dining integration in blocks
- [ ] Phase 3.1: Implement place validation
- [ ] Phase 4.1: Enable accommodation fetching
- [ ] Phase 5.1: Replace generic padding with smart padding

### Medium Priority (Important)
- [ ] Phase 2.1: Create multi-option response schema
- [ ] Phase 2.2: Fetch multiple options per category
- [ ] Phase 3.2: Enhance query formulation

### Testing Required After Each Phase
- [ ] Test single-day itinerary generation
- [ ] Test multi-day with proper time blocks
- [ ] Test accommodation integration
- [ ] Test image accuracy for common landmarks
- [ ] End-to-end test with 3-4 day trip

---

## 🎯 **EXPECTED OUTCOMES**

### After Complete Fix:

1. **Time-Based Planning** ✅
   - Morning: Temples (Getambe Temple 9-11 AM)
   - Afternoon: Museum + Lunch (Royal Botanic Gardens 13-15, Lunch 12-13)
   - Evening: Sunset viewpoint + Dinner (Ambuluwawa 17-19, Dinner 19-21)
   - Night: Hotel return with specific accommodation mentioned

2. **Multiple Options** ✅
   - Each experience slot shows: 1 primary + 2 alternatives (all with ratings)
   - Dining shows 3 restaurants per meal
   - Accommodations show 3 hotels per night

3. **Accurate Data** ✅
   - Images match the actual place
   - Validation score ensures accuracy
   - Better queries reduce mismatches

4. **Accommodation Integration** ✅
   ```json
   {
     "accommodations": {
       "day_1": {
         "primary": {"name": "Cinnamon Citadel Kandy", "rating": 4.5, "images": [...]},
         "alternatives": [
           {"name": "Earl's Regency Hotel", "rating": 4.3, ...},
           {"name": "Thilanka Hotel", "rating": 4.2, ...}
         ]
       }
     }
   }
   ```

5. **No Generic Padding** ✅
   - Real activities from remaining experiences
   - OR properly marked buffer days with context

---

## ⚠️ **BACKWARD COMPATIBILITY**

All changes must maintain existing functionality:
- Existing `/plan` endpoint works as before
- `/plan_from_candidates` receives enhanced data but handles old format
- Response structure extended (adds fields, doesn't remove)
- Database schema compatible (new fields nullable)

---

## 🚀 **DEPLOYMENT STRATEGY**

1. **Phase 1**: Deploy time-based fixes (1-2 hours)
2. **Phase 3**: Deploy accuracy fixes (1 hour)
3. **Phase 4**: Deploy accommodation (30 mins)
4. **Test Checkpoint**: Run comprehensive test suite
5. **Phase 2**: Deploy multi-options (2 hours)
6. **Phase 5**: Deploy smart padding (1 hour)
7. **Final Test**: End-to-end validation

**Total Estimated Time**: 6-8 hours of focused implementation

---

## 📞 **SUPPORT & MONITORING**

After deployment, monitor:
- Image match rate (target: >85%)
- Accommodation inclusion rate (target: 100%)
- Generic padding usage (target: <10% of trips)
- User ratings of itinerary quality

Log files to watch:
- `travel-planner-service`: Query formulation & candidate building
- `transport-service`: Itinerary block generation
- `sightseeing-service`: Place validation scores
