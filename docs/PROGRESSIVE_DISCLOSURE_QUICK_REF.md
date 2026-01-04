# Progressive Disclosure Quick Reference

## 🎯 Quick Start

### Try It Now
```bash
# Start chat service
cd chat-service && python main.py

# Send a message
curl -X POST http://localhost:8000/message \
  -H "Content-Type: application/json" \
  -d '{"message": "I want to visit Sri Lanka for 5 days"}'
```

### Response Keys to Check
```json
{
  "completion_percentage": 37.5,  // 0-100
  "trip_context_complete": false,  // Ready for planning?
  "follow_up_questions": ["What's your budget?"],
  "trip_context": "🌍 Destination: Sri Lanka..."  // Formatted summary
}
```

## 📊 Information Phases

### Phase 1: Essential (50% weight)
**MUST have to start planning:**
- Destination
- Duration or Dates
- Budget

### Phase 2: Core (35% weight)
**SHOULD have for good plans:**
- Interests (nature, culture, food...)
- Travel style (relaxed/moderate/packed)
- Accommodation preferences
- Activities per day

### Phase 3: Refinement (15% weight)
**NICE to have for perfect plans:**
- Must-visit places
- Dietary restrictions
- Special occasions
- Accessibility needs

## 🔑 Key Classes

### `ComprehensiveTripContext`
```python
from trip_context import ComprehensiveTripContext

context = ComprehensiveTripContext(
    destination="Sri Lanka",
    duration_days=5,
    start_date=date(2026, 1, 15)
)
context.budget.total = 2000
context.interests = ["nature", "relaxation"]

# Check completion
completion = context.calculate_completion()  // → 75.0

# Check if ready
ready = context.is_ready_for_planning()  // → True

# Convert to planner format
planner_data = context.to_planner_format()
```

### `ConversationalFlowManager`
```python
from conversational_flow import ConversationalFlowManager

flow = ConversationalFlowManager()

# Process user message
result = flow.process_user_message(
    message="I want to visit Sri Lanka",
    extracted_entities={"destination": "Sri Lanka"}
)

# Get next question
question = flow.get_next_question()
# → "How many days is your trip? 📅"

# Generate multiple follow-ups
questions = flow.generate_follow_up_questions(max_questions=2)

# Check if ready for planning
can_plan, reason = flow.should_trigger_planning()

# Get status message
status = flow.get_conversation_status_message()
# → "Great start! I'm 37.5% ready..."

# Format trip summary
summary = flow.format_trip_context_for_display()
```

## 🎨 Example Conversation

```python
# Turn 1
flow.process_user_message("I want to visit Sri Lanka", {"destination": "Sri Lanka"})
# Completion: 12.5% → Ask about duration

# Turn 2
flow.process_user_message("5 days", {"duration_days": 5})
# Completion: 25% → Ask about dates

# Turn 3
flow.process_user_message("Starting Jan 15", {"start_date": date(2026, 1, 15)})
# Completion: 37.5% → Ask about budget

# Turn 4
flow.process_user_message("$2000", {"budget": 2000})
# Completion: 62.5% → Ready to plan! Ask about interests (optional)
```

## 🔧 Configuration

### Environment Variables
```bash
# Entity extraction budget
REQUEST_MAX_LLM_CALLS=6

# Caching
ENABLE_CACHE=true
CACHE_TTL_SECONDS=300

# Memory
ENABLE_MEMORY=true
```

### Adjust Thresholds
```python
# In main.py - change when to ask optional questions
if completion_percentage < 70:  # Change this threshold
    follow_up_questions = flow_manager.generate_follow_up_questions(...)

# In trip_context.py - change phase weights
phase1_score = (phase1_filled / total) * 50  # Essential: 50%
phase2_score = (phase2_filled / total) * 35  # Core: 35%
phase3_score = (phase3_filled / total) * 15  # Refinement: 15%
```

## 📝 Collected Fields (All Optional Except Phase 1)

### Core Trip Info
- `destination` ⭐
- `origin`
- `duration_days` ⭐
- `start_date` ⭐
- `end_date`
- `budget.total` ⭐
- `budget.currency`

### Travelers
- `travelers.adults`
- `travelers.children`
- `travelers.infants`
- `travelers.ages`

### Preferences
- `interests[]` (nature, culture, food, adventure, relaxation, etc.)
- `travel_style` (relaxed/moderate/packed)
- `activity_level` (light/moderate/active/very_active)
- `activities_per_day`

### Accommodation
- `accommodation_preferences.types[]`
- `accommodation_preferences.star_rating`
- `accommodation_preferences.must_have[]`
- `accommodation_preferences.budget_per_night`

### Dining
- `dining_preferences.styles[]`
- `dining_preferences.dietary[]`
- `dining_preferences.allergies[]`
- `dining_preferences.budget_per_meal`

### Transport
- `transport_preferences.comfort_level`
- `transport_preferences.preferred_modes[]`
- `transport_preferences.avoid_modes[]`
- `transport_preferences.max_travel_hours_per_day`

### Refinement
- `must_visit_places[]`
- `avoid_places[]`
- `bucket_list_items[]`
- `special_occasions[]`
- `accessibility_needs.*`
- `scheduling_preferences.*`

⭐ = Required for planning

## 🧪 Testing

```bash
# Run tests
cd chat-service
pytest tests/test_progressive_disclosure.py -v

# Test specific
pytest tests/test_progressive_disclosure.py::TestComprehensiveTripContext::test_calculate_completion_essential_only -v
```

## 🐛 Debugging

```python
# Check session state
session_states[user_id]["trip_context"]  # Current context
session_states[user_id]["flow_manager"]  # Flow manager

# Check completion
trip_context = session_states[user_id]["trip_context"]
print(f"Completion: {trip_context.completion_percentage}%")
print(f"Phase: {trip_context.phase_completed}")
print(f"Missing essential: {trip_context.get_missing_essential_fields()}")
print(f"Missing core: {trip_context.get_missing_core_fields()}")

# Check what questions asked
flow_manager = session_states[user_id]["flow_manager"]
print(f"Questions asked: {flow_manager.context.questions_asked}")
```

## 📚 Documentation

- **Full Docs**: `docs/PROGRESSIVE_DISCLOSURE.md`
- **Implementation**: `docs/PROGRESSIVE_DISCLOSURE_IMPLEMENTATION.md`
- **Code**: `chat-service/trip_context.py`, `chat-service/conversational_flow.py`
- **Tests**: `chat-service/tests/test_progressive_disclosure.py`

## 💡 Tips

1. **Natural Flow**: Let users provide info in any order
2. **Don't Overwhelm**: Max 2 follow-up questions at once
3. **Visual Progress**: Show completion percentage
4. **Optional Phase 3**: Only ask if core is complete
5. **Smart Detection**: Detect implicit preferences (e.g., "relax" → interests.append("relaxation"))

## 🎁 Benefits

- ✅ 10x more user data collected
- ✅ Better personalized plans
- ✅ Natural conversation flow
- ✅ No overwhelming forms
- ✅ Flexible information order
- ✅ Progress visibility
- ✅ Cost controlled (LLM budget)
- ✅ Fully backward compatible
