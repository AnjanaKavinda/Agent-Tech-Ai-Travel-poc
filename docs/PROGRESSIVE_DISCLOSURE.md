# Progressive Disclosure Travel Planning

## Overview
The chat service now implements **progressive disclosure** to collect comprehensive trip information without overwhelming users. Information is collected in three phases with smart follow-up questions.

## Architecture

### Core Components

1. **ComprehensiveTripContext** (`chat-service/trip_context.py`)
   - Complete trip information model
   - Phase-based field organization
   - Validation and defaults
   - Completion calculation

2. **ConversationalFlowManager** (`chat-service/conversational_flow.py`)
   - Manages question flow
   - Tracks what's been asked
   - Generates contextual follow-ups
   - Determines planning readiness

3. **Enhanced Entity Extraction** (`chat-service/main.py`)
   - LLM-based extraction of 20+ fields
   - Handles dates, lists, nested objects
   - Graceful fallbacks

## Information Collection Phases

### Phase 1: Essential (Required - ~30 seconds)
**Minimum info needed to start planning:**
- Destination
- Duration/Dates  
- Budget

**Weight:** 50% of completion score

### Phase 2: Core Preferences (Recommended - ~2 minutes)
**Significantly improves plan quality:**
- Interests (nature, culture, food, adventure, etc.)
- Travel style (relaxed/moderate/packed)
- Accommodation preferences
- Activities per day
- Dietary restrictions

**Weight:** 35% of completion score

### Phase 3: Refinement (Optional - ~2 minutes)
**Fine-tunes the experience:**
- Must-visit places
- Special occasions
- Accessibility needs
- Scheduling preferences
- Transport preferences

**Weight:** 15% of completion score

## API Enhancements

### Request
```json
POST /message
{
  "message": "I want to visit Sri Lanka for 5 days starting Jan 15 with $2000 budget",
  "thread_id": "optional-thread-id"
}
```

### Response
```json
{
  "user_id": "demo_user",
  "thread_id": "abc-123",
  "response_text": "Great choice! Sri Lanka is beautiful...",
  
  // NEW: Progressive disclosure fields
  "follow_up_questions": [
    "What interests you most? (Pick 2-3: 🌿 nature, 🏛️ culture, 🏖️ relaxation...)",
    "How do you like to travel? a) Relaxed b) Moderate c) Packed"
  ],
  "trip_context": "🌍 Destination: Sri Lanka (5 days)\n📅 Dates: Jan 15 to Jan 20\n💰 Budget: USD 2,000",
  "trip_context_complete": false,
  "completion_percentage": 62.5,
  
  // Existing fields (unchanged)
  "plan": null,
  "suggestions": ["Explore Ella", "Visit Sigiriya"],
  "travel_data_objects": [],
  "meta": { ... }
}
```

## Collected Information Schema

```typescript
interface ComprehensiveTripContext {
  // Phase 1: Essential
  destination: string
  origin?: string
  duration_days: number
  start_date: Date
  end_date: Date
  budget: {
    total: number
    currency: string  // "USD", "EUR", "GBP"
    flexibility: "strict" | "moderate" | "flexible"
    accommodation_percent: number  // 40
    food_percent: number  // 25
    activities_percent: number  // 20
    transport_percent: number  // 15
  }
  
  // Phase 2: Core Preferences
  travelers: {
    adults: number
    children: number
    infants: number
    ages: number[]
  }
  
  interests: string[]
  // Examples: "culture", "nature", "adventure", "food", "relaxation",
  //           "photography", "history", "wildlife", "nightlife"
  
  priority_interests: string[]  // Top 3
  
  travel_style: "relaxed" | "moderate" | "packed"
  activity_level: "light" | "moderate" | "active" | "very_active"
  activities_per_day: number  // 1-6
  
  accommodation_preferences: {
    types: ("hotel" | "boutique" | "hostel" | "airbnb" | "resort")[]
    star_rating?: string  // "3-4", "4-5"
    must_have: string[]  // ["wifi", "pool", "breakfast"]
    budget_per_night?: number
  }
  
  dining_preferences: {
    styles: string[]  // ["local", "fine_dining", "street_food"]
    dietary: string[]  // ["vegetarian", "vegan", "halal", "kosher", "gluten-free"]
    allergies: string[]
    budget_per_meal?: number
  }
  
  transport_preferences: {
    comfort_level: "budget" | "comfortable" | "luxury"
    preferred_modes: string[]  // ["train", "private_car", "bus"]
    avoid_modes: string[]  // ["overnight_bus", "budget_airline"]
    max_travel_hours_per_day: number
  }
  
  // Phase 3: Refinement
  must_visit_places: string[]
  avoid_places: string[]
  already_visited: string[]
  bucket_list_items: string[]
  
  special_occasions: Array<{
    type: string  // "birthday", "anniversary", "honeymoon"
    date?: Date
    special_requests?: string
  }>
  
  accessibility_needs: {
    wheelchair_access: boolean
    elevator_required: boolean
    mobility_level: "full" | "limited" | "wheelchair"
    special_assistance: string[]
  }
  
  scheduling_preferences: {
    wake_up_time: string  // "07:00"
    free_time_percentage: number  // 0-100
    flexible_timing: boolean
    preferred_meal_times: {
      breakfast: string
      lunch: string
      dinner: string
    }
  }
  
  // Metadata
  phase_completed: number  // 0-3
  completion_percentage: number  // 0-100
  fields_collected: string[]
  questions_asked: string[]
}
```

## Example Conversation Flow

### Turn 1
```
User: "I want to travel to Sri Lanka"

System extracts: { destination: "Sri Lanka" }
Completion: 12.5%

Bot: "Great choice! Sri Lanka is beautiful! 🌴
     
     I'm 12.5% ready to create your plan.
     
     How many days is your trip? 📅"
```

### Turn 2
```
User: "5 days starting January 15"

System extracts: { duration_days: 5, start_date: "2026-01-15" }
Completion: 37.5%

Bot: "Perfect! 5 days starting Jan 15, 2026.
     
     I'm 37.5% ready.
     
     What's your approximate budget? 💰"
```

### Turn 3
```
User: "$2000 total"

System extracts: { budget: 2000, budget_currency: "USD" }
Completion: 62.5%

Bot: "Excellent! I'm 62.5% ready.
     
     What interests you most? (Pick 2-3)
     🌿 Nature & Wildlife
     🏛️ Culture & History
     🏖️ Beach & Relaxation
     🥾 Adventure & Hiking
     🍜 Food & Culinary"
```

### Turn 4
```
User: "Nature and relaxation, I like to take it slow"

System extracts: { 
  interests: ["nature", "relaxation"],
  activity_pace: "relaxed"
}
Completion: 82.5%

Bot: "Amazing! I'm 82.5% ready.
     
     📍 Destination: Sri Lanka (5 days)
     📅 Dates: Jan 15 to Jan 20, 2026
     💰 Budget: USD 2,000
     ✨ Interests: nature, relaxation
     ✈️ Travel Style: Relaxed
     
     One more question: What type of accommodation?
     a) Budget hostels
     b) Comfortable 3-4 star hotels
     c) Luxury resorts"
```

### Turn 5
```
User: "Comfortable hotels with good amenities"

System extracts: { 
  accommodation_type: ["hotel"],
  accommodation_preferences.must_have: ["wifi", "pool"]
}
Completion: 95%

Bot: "Perfect! I have everything I need! ✅
     
     Creating your personalized 5-day Sri Lanka itinerary...
     [Triggers travel planner with comprehensive context]"
```

## Benefits

### For Users
- ✅ **Natural conversation** - No overwhelming forms
- ✅ **Flexible order** - Provide info in any sequence
- ✅ **Smart follow-ups** - Only relevant questions
- ✅ **Visual progress** - See completion percentage
- ✅ **Optional details** - Basic plan without all fields

### For System
- ✅ **Comprehensive data** - Up to 50+ preference fields
- ✅ **Better plans** - More personalized recommendations
- ✅ **Backward compatible** - All existing features work
- ✅ **Cost controlled** - LLM budgeting still applies
- ✅ **Cached** - Entity extraction results cached

## Implementation Details

### Session State
```python
session_states[user_id] = {
    "current_thread_id": str,
    "conversation_thread_history": List[Dict],
    "user_config": Dict,
    "parsed": Dict,
    "trip_context": ComprehensiveTripContext,  # NEW
    "flow_manager": ConversationalFlowManager,  # NEW
}
```

### Entity Extraction
```python
async def _extract_trip_entities(message: str) -> Dict[str, Any]:
    """
    Extract comprehensive trip entities using LLM.
    
    Extracts:
    - destination, origin, dates, duration
    - budget (amount + currency)
    - travelers (adults, children, infants)
    - interests, dietary restrictions
    - accommodation type
    - activity pace
    - must-visit places
    - special occasions
    """
    # Uses model_chat to extract structured JSON
    # Validates and cleans extracted data
    # Returns Dict[str, Any] compatible with ComprehensiveTripContext
```

### Flow Management
```python
flow_manager.process_user_message(message, extracted_entities)
# → Updates trip_context
# → Returns { updated_fields, context, completion, phase }

flow_manager.generate_follow_up_questions(max_questions=2)
# → Returns prioritized list of questions

flow_manager.should_trigger_planning()
# → Returns (bool, reason)

flow_manager.format_trip_context_for_display()
# → Returns formatted markdown summary
```

## Testing

### Unit Tests
```bash
cd chat-service
pytest tests/test_trip_context.py -v
pytest tests/test_conversational_flow.py -v
```

### Integration Test
```bash
# Start chat service
cd chat-service && python main.py

# Test progressive disclosure
curl -X POST http://localhost:8000/message \
  -H "Content-Type: application/json" \
  -d '{"message": "I want to visit Sri Lanka for 5 days"}'

# Should return follow_up_questions and completion_percentage
```

### Manual Test Script
```python
import requests

messages = [
    "I want to visit Sri Lanka",
    "5 days starting January 15",
    "$2000 budget",
    "I like nature and relaxation",
    "Comfortable hotels please"
]

thread_id = None
for msg in messages:
    resp = requests.post(
        "http://localhost:8000/message",
        json={"message": msg, "thread_id": thread_id}
    ).json()
    
    thread_id = resp['thread_id']
    print(f"\n=== Completion: {resp['completion_percentage']}% ===")
    print(f"Bot: {resp['response_text']}")
    print(f"Follow-ups: {resp['follow_up_questions']}")
```

## Configuration

### Environment Variables
```bash
# LLM Budget (controls entity extraction cost)
REQUEST_MAX_LLM_CALLS=6  # Increased for entity extraction + planning

# Cache (entity extraction results are cached)
ENABLE_CACHE=true
CACHE_TTL_SECONDS=300

# Memory service (stores full trip context)
ENABLE_MEMORY=true
MEMORY_TOP_K=8
```

### Adjusting Behavior
```python
# Change phase weights in trip_context.py
def calculate_completion(self) -> float:
    phase1_score = (phase1_filled / total) * 50  # Essential: 50%
    phase2_score = (phase2_filled / total) * 35  # Core: 35%
    phase3_score = (phase3_filled / total) * 15  # Refinement: 15%

# Change question limits in main.py
follow_up_questions = flow_manager.generate_follow_up_questions(
    max_questions=2,  # Adjust here
    include_optional=True
)

# Change planning trigger threshold
if completion_percentage < 70:  # Adjust this threshold
    follow_up_questions = flow_manager.generate_follow_up_questions(...)
```

## Migration from Old System

### Breaking Changes
✅ **NONE** - Fully backward compatible!

### Deprecated (Still Works)
- `follow_up_generator.py` - Replaced by `conversational_flow.py`
- Old response fields still populated for compatibility

### New Features
- `ComprehensiveTripContext` - Rich trip preferences
- `ConversationalFlowManager` - Smart question generation
- Enhanced entity extraction (20+ fields)
- Progress tracking (completion_percentage)
- Phase-based collection (1, 2, 3)

## Future Enhancements

### Planned
- [ ] Persist trip_context to database
- [ ] Resume incomplete trips across sessions
- [ ] A/B test question phrasing
- [ ] Multi-language support
- [ ] Voice input entity extraction
- [ ] Export trip preferences to PDF

### Under Consideration
- [ ] ML model for entity extraction (replace LLM)
- [ ] Predictive defaults based on user history
- [ ] Collaborative trip planning (multiple users)
- [ ] Integration with booking systems

## Support

For questions or issues:
1. Check `/tests` for examples
2. Review conversation logs
3. Inspect `trip_context` in session state
4. Monitor completion_percentage trends

## References

- Main implementation: `chat-service/main.py`
- Trip context model: `chat-service/trip_context.py`
- Flow manager: `chat-service/conversational_flow.py`
- Tests: `chat-service/tests/`
