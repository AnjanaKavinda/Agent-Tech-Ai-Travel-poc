# Chat API Response Fields Reference

## Response Fields

### `response_text` ✅
**Type**: `string`  
**Description**: The AI assistant's response to the user  
**Example**: `"Great! Let's plan your trip to Sri Lanka..."`

### `user_id`
**Type**: `string`  
**Description**: The user's unique identifier

### `thread_id`
**Type**: `string`  
**Description**: The conversation thread identifier

### `error`
**Type**: `object | null`  
**Description**: Error information if request failed  
**Example**:
```json
{
  "type": "agent_error",
  "message": "Service temporarily unavailable",
  "code": "AGENT_INVOCATION_FAILED",
  "timestamp": "2026-01-18T12:34:56"
}
```

### `travel_data_objects`
**Type**: `array`  
**Description**: Structured travel data (destinations, experiences, etc.)

### `follow_up_questions`
**Type**: `array<string>`  
**Description**: Contextual questions to help guide the conversation  
**Example**: `["When does your trip start? 🗓️", "What's your budget? 💰"]`

### `trip_context`
**Type**: `string | null`  
**Description**: Human-readable summary of trip details  
**Example**: `"🌍 Destination: Sri Lanka (3 days)\n✨ Interests: nature, scenic"`

### `trip_context_complete`
**Type**: `boolean`  
**Description**: Whether enough information has been gathered to create itinerary

### `completion_percentage`
**Type**: `number`  
**Description**: Progress towards having complete trip information (0-100)  
**Example**: `51.2`

### `suggestions` ✅
**Type**: `array<string>`  
**Description**: Array of conversation starters / suggested user responses  
**Example**:
```json
[
  "That sounds great! Can you include less crowded spots?",
  "Are there wellness retreats you'd recommend?",
  "What's the best way to get around?"
]
```

### `plan`
**Type**: `object | null`  
**Description**: The complete travel plan (when ready)

### `meta`
**Type**: `object`  
**Description**: Metadata about the request (memory used, LLM calls, flags)  
**Example**:
```json
{
  "memory_used": false,
  "memory_hits": 0,
  "budget": {
    "max_llm_calls": 4,
    "llm_calls_used": 2
  }
}
```

---

## Complete Response Example

```json
{
  "user_id": "demo_user",
  "thread_id": "test_002",
  "response_text": "Great! Let's plan your trip to Sri Lanka...",
  "error": null,
  "travel_data_objects": [],
  "follow_up_questions": [
    "When does your trip start? 🗓️",
    "What's your approximate budget? 💰"
  ],
  "trip_context": "🌍 **Destination:** Sri Lanka (3 days)\n✨ **Interests:** nature, scenic",
  "trip_context_complete": false,
  "completion_percentage": 51.2,
  "suggestions": [
    "That sounds great!",
    "Are there wellness retreats?",
    "What's the best way to get around?"
  ],
  "plan": null,
  "meta": {
    "memory_used": false,
    "memory_hits": 0,
    "budget": {
      "max_llm_calls": 4,
      "llm_calls_used": 2
    },
    "flags": {
      "ENABLE_ASYNC_PLANNER": false,
      "ENABLE_CACHE": true
    }
  }
}
```

---

## Best Practices

### ✅ DO
- Use `response_text` for the AI response
- Use `suggestions` array for follow-up options
- Check `error` field for error handling
- Monitor `completion_percentage` for progress tracking

### ❌ DON'T
- Don't assume `plan` is always present (check for null)
- Don't assume `suggestions` array has items (check length)

---

## Changes from Previous Version

**Removed duplicate fields** to save bandwidth (~200-500 bytes per response):
- ❌ `response` (use `response_text` instead)
- ❌ `text` (use `response_text` instead)  
- ❌ `prompt_suggestion` (use `suggestions[0]` instead)

All functionality is preserved - only redundant duplication removed.
