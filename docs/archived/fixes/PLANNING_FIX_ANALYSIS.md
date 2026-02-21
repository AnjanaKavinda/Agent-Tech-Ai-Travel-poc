# Planning System - Comprehensive Fix Analysis

## Problem Statement
The current planning system creates basic itineraries but is missing critical features that were previously available:
- ✅ Creates activities (15 items)
- ❌ **Missing images** for experiences
- ❌ **Missing ratings** display
- ❌ **Missing map URLs** for navigation
- ❌ **Missing optimized routes** with directions
- ❌ **Poor dining integration** (not aligned with meal times)
- ❌ **Missing enriched metadata** (operation hours, prices, descriptions)

## Current Data Flow

```
chat-service 
  └─> travel-planner-service/plan_experience
        ├─> sightseeing-service/search (gets raw POIs)
        ├─> dining-service/suggest (gets restaurant recommendations)
        ├─> Builds candidates with minimal data
        └─> transport-service/plan_from_candidates
              ├─> Converts candidates to experiences hierarchy
              ├─> Calls LLM for high-level itinerary
              ├─> Calls LLM for time allocation
              ├─> Calls LLM for each city's detailed itinerary
              ├─> (Optional) Enriches with closest restaurants
              └─> Returns raw_day_wise structure
```

## Root Causes

### 1. **Images Not Populated**
**Location**: `transport-service/main.py` lines 240-260
**Issue**: `_build_experience_images_index()` looks for images in experiences data, but:
- Sightseeing service returns images in different fields
- Images not being passed through candidates structure
- Index building happens AFTER plan creation

**Fix Needed**: 
- Enrich candidates with images from sightseeing/dining services
- Pass image URLs through the candidates structure
- Ensure LLM preserves image data in responses

### 2. **Ratings Not Displayed**
**Location**: `travel-planner-service/main.py` lines 540-560
**Issue**: Ratings are in candidates but not making it to final itinerary
- Candidates have rating field
- But transport service doesn't preserve it in experience objects
- `_hydrate_itinerary_experience_objects()` doesn't add ratings to experiences

**Fix Needed**:
- Include rating in experience objects
- Add rating to meta for display

### 3. **Map URLs Missing**
**Location**: Multiple places
**Issue**: 
- `map_url` is in candidates meta
- But transport service doesn't generate proper Google Maps links
- No route optimization URLs

**Fix Needed**:
- Generate proper Google Maps URLs with place_id
- Generate route optimization URLs with waypoints
- Include directions_url for each experience

### 4. **Route Optimization Not Working**
**Location**: `transport-service/utilities.py`
**Issue**: 
- `build_route_optz_data()` function exists but may not be called properly
- Route optimization results not being used for sorting activities
- No map links with optimized routes

**Fix Needed**:
- Ensure route optimization is called
- Use optimized order for experiences
- Generate Maps URL with optimized waypoints

### 5. **Dining Not Well Integrated**
**Location**: `transport-service/restaurant_enrichment.py`
**Issue**:
- `enrich_itinerary_with_closest_restaurants()` exists but may not work correctly
- Dining places not aligned with meal times (breakfast 9am, lunch 1pm, dinner 7pm)
- Restaurants not intelligently placed near sightseeing activities

**Fix Needed**:
- Improve time-based dining placement
- Use geolocation to find restaurants near current activity
- Better integration in LLM prompts

### 6. **Missing Enriched Metadata**
**Location**: Multiple
**Issue**:
- Operation hours not displayed
- Price information missing
- Descriptions truncated or missing
- Contact information not included

**Fix Needed**:
- Preserve all metadata through the pipeline
- Include in experience objects
- Format for display

## Detailed Fix Plan

### Phase 1: Data Preservation (travel-planner-service)

**File**: `travel-planner-service/main.py`

1. **Enhance `_build_transport_candidates()`** (lines 529-567)
```python
def _build_transport_candidates(...):
    def _one(r: Dict[str, Any]) -> Dict[str, Any]:
        meta = r.get("meta") or {}
        ll = coords_of(r)
        
        # Get images
        images = []
        if meta.get("images"):
            images = meta["images"]
        elif r.get("images"):
            images = r["images"]
        elif meta.get("photos"):
            images = [p.get("url") for p in meta.get("photos", [])[:3]]
        
        return {
            "id": r.get("id") or meta.get("place_id") or r.get("title"),
            "title": r.get("title"),
            "rating": float(r.get("rating") or r.get("score") or 0.0),
            "lat": ll[0] if ll else None,
            "lng": ll[1] if ll else None,
            "tags": tags_lower,
            "images": images,  # ✅ ADD THIS
            "place_id": meta.get("place_id"),  # ✅ ADD THIS
            "description": meta.get("description") or meta.get("details"),  # ✅ ADD THIS
            "operation_hours": meta.get("operation_hours") or meta.get("open_hours"),  # ✅ ADD THIS
            "price": r.get("price"),  # ✅ ADD THIS (for dining)
            "phone": meta.get("phone"),  # ✅ ADD THIS
            "address": meta.get("address"),  # ✅ ADD THIS
            "map_url": meta.get("map_url") or meta.get("maps") or r.get("map_url"),
            "directions_url": meta.get("directions_url") or r.get("directions_url"),
            "dwell_min": int(r.get("dwell_min") or meta.get("dwell_min") or (60 if "dining" in tags_lower else 90)),
            "meta": meta,
        }
```

2. **Improve `_normalize_sight_items()`** (lines 351-425)
   - Extract images from sightseeing service response
   - Get photos array and convert to URLs
   - Add to meta

3. **Improve `_normalize_dining_items_from_suggest()`** (lines 427-490)
   - Already has most fields
   - Ensure images are extracted if available

### Phase 2: Transport Service Enhancements

**File**: `transport-service/main.py`

1. **Update `_experiences_from_candidates()`** (lines 250-370)
```python
def _experiences_from_candidates(...):
    # ... existing code ...
    for it in items:
        if isinstance(it, dict):
            # Preserve all fields from candidates
            exp_id = it.get("experience_id") or it.get("id") or...
            exp_name = it.get("name") or it.get("title") or "Experience"
            
            # ✅ PRESERVE ALL ENRICHED DATA
            images = it.get("images") or []
            if not images and it.get("image_urls"):
                images = it.get("image_urls")
            
            operation_hours = it.get("operation_hours") or it.get("opening_hours")
            
            # Build proper Maps URL
            place_id = it.get("place_id")
            map_url = it.get("map_url")
            if place_id and not map_url:
                map_url = f"https://www.google.com/maps/place/?q=place_id:{place_id}"
            
            city_entry["experiences"].append({
                "id": exp_id,
                "name": exp_name,
                "description": it.get("description") or "",
                "operation_hours": operation_hours,
                "rating": it.get("rating"),  # ✅ ADD THIS
                "price": it.get("price"),  # ✅ ADD THIS
                "address": it.get("address"),  # ✅ ADD THIS
                "phone": it.get("phone"),  # ✅ ADD THIS
                "place_id": place_id,  # ✅ ADD THIS
                "map_url": map_url,  # ✅ ADD THIS
                "directions_url": it.get("directions_url"),  # ✅ ADD THIS
                "time_bound": bool(it.get("time_bound", False)),
                "fixed_location": bool(it.get("fixed_location", True)),
                "coordinates": coords,
                "images": images,  # ✅ THIS SHOULD HAVE DATA NOW
            })
```

2. **Improve `_hydrate_itinerary_experience_objects()`** (lines 160-200)
   - Currently only hydrates name, images, coordinates
   - Should also add: rating, place_id, map_url, operation_hours, etc.

3. **Fix `enrich_itinerary_with_closest_restaurants()`** 
   **File**: `transport-service/restaurant_enrichment.py`
   - Ensure it's called for every block
   - Better geolocation matching
   - Time-appropriate restaurant selection (breakfast/lunch/dinner)

### Phase 3: LLM Prompt Improvements

**File**: `transport-service/utilit_system_instructions_schemas.py`

1. **Update system prompts** to instruct LLM to:
   - Preserve all experience metadata
   - Include ratings in experience selection
   - Consider operation hours
   - Place dining experiences at appropriate meal times
   - Optimize route based on locations

### Phase 4: Route Optimization

**File**: `transport-service/utilities.py`

1. **Ensure `build_route_optz_data()` is called**
2. **Generate optimized Maps URL**:
```python
def generate_route_map_url(experiences: List[Dict], origin: str) -> str:
    """Generate Google Maps URL with optimized waypoints"""
    waypoints = []
    for exp in experiences:
        coords = exp.get("coordinates")
        if coords:
            waypoints.append(f"{coords[0]},{coords[1]}")
    
    if not waypoints:
        return ""
    
    # Build URL with origin, waypoints, and destination
    base = "https://www.google.com/maps/dir/"
    url = f"{base}{origin}/" + "/".join(waypoints)
    return url
```

### Phase 5: Final Integration

**File**: `travel-planner-service/main.py`

1. **Update `_map_transport_to_itinerary()`** (lines 567-660)
   - Extract and preserve all metadata from transport response
   - Add route URLs to itinerary items
   - Include enriched experience data

## Testing Strategy

1. **Unit Tests**:
   - Test `_build_transport_candidates()` with sample data
   - Verify images, ratings, URLs are preserved
   - Test `_experiences_from_candidates()` output

2. **Integration Tests**:
   - Full flow from plan_experience to final itinerary
   - Verify all fields present in response
   - Check sample activities have:
     - ✅ Images (3 per experience)
     - ✅ Ratings
     - ✅ Map URLs with place_id
     - ✅ Operation hours
     - ✅ Optimized route URL
     - ✅ Dining at appropriate times

3. **Visual Validation**:
   - Check plan_data.json has complete structure
   - Verify Maps URLs open correctly
   - Confirm images load

## Implementation Priority

1. **HIGH PRIORITY** (Immediate Impact):
   - Images in candidates
   - Ratings in experience objects
   - Map URLs with place_id
   - Fix `_hydrate_itinerary_experience_objects()`

2. **MEDIUM PRIORITY** (Quality Improvement):
   - Route optimization URLs
   - Better dining integration
   - Operation hours display

3. **LOW PRIORITY** (Nice-to-have):
   - Phone numbers
   - Detailed descriptions
   - Price ranges

## Expected Outcome

After fixes, a sample activity should look like:

```json
{
  "day": 1,
  "start_time": "09:00",
  "end_time": "12:00",
  "title": "Sigiriya Rock Fortress",
  "location": "Sigiriya, Sri Lanka",
  "tags": ["morning", "sightseeing", "unesco"],
  "meta": {
    "block_id": "day_1_block_1",
    "description": "Ancient rock fortress with stunning frescoes and panoramic views",
    "reason": "Must-see UNESCO World Heritage site",
    "rating": 4.7,
    "place_id": "ChIJ...",
    "map_url": "https://www.google.com/maps/place/?q=place_id:ChIJ...",
    "directions_url": "https://www.google.com/maps/dir/?api=1&destination=...",
    "operation_hours": "07:00 - 17:30",
    "price": "LKR 5400 (~USD 30)",
    "experiences_time_allocation": {
      "ChIJ...": "3 hours"
    },
    "experiences": [
      {
        "experience_id": "ChIJ...",
        "name": "Sigiriya Rock Fortress",
        "rating": 4.7,
        "images": [
          "https://lh3.googleusercontent.com/...",
          "https://lh3.googleusercontent.com/...",
          "https://lh3.googleusercontent.com/..."
        ],
        "coordinates": [7.9570, 80.7603],
        "operation_hours": "07:00 - 17:30",
        "address": "Sigiriya, Sri Lanka",
        "map_url": "https://www.google.com/maps/place/?q=place_id:ChIJ..."
      }
    ],
    "route_map_url": "https://www.google.com/maps/dir/Kandy/7.9570,80.7603/..."
  }
}
```

## Timeline Estimate

- **Phase 1**: 2-3 hours
- **Phase 2**: 3-4 hours  
- **Phase 3**: 1 hour
- **Phase 4**: 2 hours
- **Phase 5**: 1 hour
- **Testing**: 2 hours

**Total**: ~12 hours of focused development

## Next Steps

1. Start with Phase 1 (data preservation in travel-planner-service)
2. Test that enriched data reaches transport service
3. Implement Phase 2 (transport service enhancements)
4. Verify images and ratings appear in final output
5. Continue with remaining phases

