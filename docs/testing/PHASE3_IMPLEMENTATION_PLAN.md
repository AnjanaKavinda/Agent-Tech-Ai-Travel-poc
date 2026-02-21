# Phase 3: Memory Service Integration Implementation Plan

**Date:** February 9, 2026  
**Goal:** Integrate semantic memory search into the multi-agent context for cross-thread awareness

---

## Current Status Analysis

### ✅ What's Already Working
1. **Memory Service Exists** (`memory-service/`)
   - Embeddings-based semantic search
   - Storage and retrieval working
   
2. **Memory Search in main.py** (lines 1105-1124)
   - `search_memory_fun()` queries memory service
   - Results formatted by `_format_memory_context()`
   - Caching implemented (180 seconds TTL)
   - Returns relevant past conversations

3. **Memory Storage** (lines 1425-1427)
   - Conversations stored to memory service
   - Enabled by `ENABLE_MEMORY=true` (from .env)

### ❌ What's Missing
1. **Memory context NOT passed to agents**
   - `memory_context_text` retrieved but not used
   - Multi-agent system has no access to semantic memories
   - Phase 2 conversation highlights work within thread only
   
2. **No cross-thread awareness**
   - User starts new trip → Forgets preferences from previous trips
   - "Like my last trip" → AI doesn't know what that means
   
3. **Semantic search not enriching context**
   - Rich memory data available but isolated
   - No integration with Phase 1 (interests) or Phase 2 (highlights)

---

## Phase 3 Implementation Strategy

### Goal 1: Pass Memory Context to Multi-Agent System

**Location:** `chat-service/main.py` line ~1195-1200

**Current Code:**
```python
agent_result = await _invoke_agent(
    user_id=user_id,
    message=payload.message,
    state={
        "trip_context": trip_context,
        "current_thread_id": thread_id,
        # memory_context_text NOT passed here
    },
    planner_call=call_plan_fn_if_needed
)
```

**Change To:**
```python
agent_result = await _invoke_agent(
    user_id=user_id,
    message=payload.message,
    state={
        "trip_context": trip_context,
        "current_thread_id": thread_id,
        "memory_context": memory_context_text,  # ← ADD THIS
        "memory_results": memory_results,  # ← ADD RAW RESULTS
    },
    planner_call=call_plan_fn_if_needed
)
```

### Goal 2: Integrate Memory into multi_agents.py

**Location:** `chat-service/multi_agents.py` in `invoke_agent()` function

**New Function:**
```python
def format_memory_for_prompt(memory_context: str, memory_results: List[Dict]) -> str:
    """
    Format semantic memory search results for AI prompt injection.
    Combines with Phase 1 (interests) and Phase 2 (highlights).
    """
    if not memory_context or not memory_results:
        return ""
    
    # Extract key insights from memories
    past_preferences = []
    past_destinations = []
    past_activities = []
    
    for mem in memory_results[:5]:  # Top 5 most relevant
        text = mem.get("text", "").lower()
        
        # Extract destinations
        if "sri lanka" in text or "japan" in text or "bali" in text:
            # Extract destination mentions
            pass
        
        # Extract preferences
        if "prefer" in text or "love" in text or "enjoy" in text:
            # Extract preference mentions
            pass
    
    formatted = f"\n\n📚 **Relevant Past Conversations:**\n{memory_context}"
    
    # Add insights if found
    if past_destinations:
        formatted += f"\n\n💡 **Past Trips:** {', '.join(past_destinations[:3])}"
    if past_preferences:
        formatted += f"\n💡 **Known Preferences:** {', '.join(past_preferences[:3])}"
    
    return formatted
```

**Integration Point:**
```python
async def invoke_agent(message, config_for_this_user, trip_context_summary=None):
    # ... existing code ...
    
    # Phase 1: Interest detection
    enhanced_message, num_blocks = enrich_message_with_context(...)
    
    # Phase 2: Conversation highlights
    if conversation_highlights_text:
        enhanced_message += f"\n\n{conversation_highlights_text}"
    
    # Phase 3: Semantic memory (NEW)
    memory_context = config_for_this_user.get("memory_context", "")
    memory_results = config_for_this_user.get("memory_results", [])
    if memory_context:
        memory_formatted = format_memory_for_prompt(memory_context, memory_results)
        enhanced_message += memory_formatted
        logger.info(f"🧠 Added semantic memory context ({len(memory_results)} results)")
    
    # ... continue with agent invocation ...
```

### Goal 3: Cross-Thread Context Extraction

**New Module:** `chat-service/memory_enrichment.py`

```python
"""
Memory Enrichment Module - Phase 3
Extracts actionable insights from semantic memory search results
"""

def extract_user_preferences(memory_results: List[Dict]) -> Dict[str, List[str]]:
    """
    Extract user preferences from past conversations.
    
    Returns:
        {
            "destinations": ["Sri Lanka", "Japan"],
            "interests": ["hiking", "culture", "beaches"],
            "pace": ["relaxed", "moderate"],
            "dietary": ["vegetarian", "no spicy food"],
            "accommodation": ["boutique hotels", "eco-friendly"],
            "budget_range": ["mid-range", "$1500-2000"],
        }
    """
    preferences = {
        "destinations": set(),
        "interests": set(),
        "pace": set(),
        "dietary": set(),
        "accommodation": set(),
        "budget_range": set(),
    }
    
    for mem in memory_results:
        text = mem.get("text", "").lower()
        
        # Extract destinations
        destination_patterns = ["sri lanka", "japan", "bali", "thailand", "maldives"]
        for dest in destination_patterns:
            if dest in text:
                preferences["destinations"].add(dest.title())
        
        # Extract interests
        interest_patterns = ["hiking", "culture", "beach", "adventure", "nature", 
                            "wildlife", "food", "shopping", "photography"]
        for interest in interest_patterns:
            if interest in text:
                preferences["interests"].add(interest)
        
        # Extract pace preferences
        if any(word in text for word in ["relaxed", "slow pace", "no rush"]):
            preferences["pace"].add("relaxed")
        if any(word in text for word in ["adventurous", "fast pace", "active"]):
            preferences["pace"].add("active")
        
        # Extract dietary
        if "vegetarian" in text:
            preferences["dietary"].add("vegetarian")
        if "no spicy" in text or "mild food" in text:
            preferences["dietary"].add("no spicy food")
        
        # Extract accommodation preferences
        if "boutique" in text or "unique" in text:
            preferences["accommodation"].add("boutique hotels")
        if "eco" in text or "sustainable" in text:
            preferences["accommodation"].add("eco-friendly")
    
    # Convert sets to lists
    return {k: list(v) for k, v in preferences.items()}


def generate_memory_summary(preferences: Dict[str, List[str]]) -> str:
    """
    Generate human-readable summary of user's past preferences.
    """
    if not any(preferences.values()):
        return ""
    
    summary_parts = []
    
    if preferences["destinations"]:
        summary_parts.append(f"**Past Trips:** {', '.join(preferences['destinations'][:3])}")
    
    if preferences["interests"]:
        summary_parts.append(f"**Known Interests:** {', '.join(preferences['interests'][:5])}")
    
    if preferences["pace"]:
        summary_parts.append(f"**Preferred Pace:** {', '.join(preferences['pace'])}")
    
    if preferences["dietary"]:
        summary_parts.append(f"**Dietary:** {', '.join(preferences['dietary'])}")
    
    if preferences["accommodation"]:
        summary_parts.append(f"**Accommodation Style:** {', '.join(preferences['accommodation'])}")
    
    if summary_parts:
        return "\n\n🧠 **Based on Your Previous Trips:**\n" + "\n".join([f"   • {part}" for part in summary_parts])
    
    return ""
```

---

## Implementation Steps

### Step 1: Pass Memory to Multi-Agent System (30 minutes)
- [x] Modify `main.py` to pass `memory_context` and `memory_results` to agent
- [ ] Test: Verify memory data reaches `_invoke_agent()`
- [ ] Log memory passage for debugging

### Step 2: Create Memory Enrichment Module (1 hour)
- [ ] Create `chat-service/memory_enrichment.py`
- [ ] Implement `extract_user_preferences()`
- [ ] Implement `generate_memory_summary()`
- [ ] Add unit tests for extraction logic

### Step 3: Integrate into multi_agents.py (1 hour)
- [ ] Import memory enrichment functions
- [ ] Add memory formatting in `invoke_agent()`
- [ ] Inject memory context after Phase 2 highlights
- [ ] Add logging for memory integration

### Step 4: Testing (2 hours)
- [ ] Test cross-thread memory retrieval
- [ ] Test "like my last trip" scenarios
- [ ] Test preference extraction accuracy
- [ ] Measure memory search performance

### Step 5: Documentation (30 minutes)
- [ ] Document Phase 3 implementation
- [ ] Update architecture diagrams
- [ ] Create test cases for memory features

---

## Expected Benefits

### 1. Cross-Thread Awareness
**Before Phase 3:**
```
Thread 1: "I love hiking and nature in Sri Lanka"
Thread 2: "Plan me a trip" → AI: "What are your interests?"
```

**After Phase 3:**
```
Thread 1: "I love hiking and nature in Sri Lanka"
Thread 2: "Plan me a trip" → AI: "Based on your love for hiking and nature 
from your previous Sri Lanka trip, I recommend..."
```

### 2. "Like Last Time" Understanding
**Before Phase 3:**
```
User: "Plan a trip like my last one"
AI: "I don't have information about your previous trips. Could you describe what you enjoyed?"
```

**After Phase 3:**
```
User: "Plan a trip like my last one"
AI: "Great! Your last trip to Sri Lanka focused on hiking, wildlife, and cultural 
experiences with a relaxed pace. Would you like a similar itinerary for [destination]?"
```

### 3. Implicit Preference Detection
**Before Phase 3:**
```
User: "Recommend hotels"
AI: "What type of hotels do you prefer? Budget, luxury, boutique?"
```

**After Phase 3:**
```
User: "Recommend hotels"
AI: "Based on your previous preference for boutique and eco-friendly hotels, 
here are my recommendations..."
```

---

## Integration with Phases 1 & 2

**Phase 1 (Context Enrichment):**
- Detects current message interests
- Phase 3 adds: Historical interests from past trips

**Phase 2 (Conversation Highlights):**
- Extracts facts from current conversation (within thread)
- Phase 3 adds: Facts from past conversations (across threads)

**Combined Power:**
```
Current Message: "Plan a 5-day trip"
Phase 1: Detects no specific interests → No guidance
Phase 2: Checks current thread → Finds "July", "$1500" from message 1
Phase 3: Checks past threads → Finds "loves hiking, nature, Sri Lanka"

AI Receives:
- Dates: July (Phase 2)
- Budget: $1500 (Phase 2)
- Interests: hiking, nature (Phase 3)
- Past destinations: Sri Lanka (Phase 3)

AI Response: "Great! For your 5-day trip in July with $1500, based on your 
love for hiking and nature from your Sri Lanka trip, I recommend..."
```

---

## Success Metrics

- **Memory Retrieval Rate:** % of requests that find relevant memories
- **Context Injection Rate:** % of times memory context added to prompts
- **User Satisfaction:** Fewer "Could you remind me..." questions
- **Response Quality:** More personalized recommendations
- **Conversation Length:** Shorter conversations (less info gathering)

---

## Timeline

- **Step 1-3:** 2.5 hours (Implementation)
- **Step 4:** 2 hours (Testing)
- **Step 5:** 0.5 hours (Documentation)
- **Total:** ~5 hours

---

## Next Steps

1. ✅ Review this implementation plan
2. → Implement Step 1: Pass memory to multi-agent
3. → Implement Step 2: Create memory enrichment module
4. → Implement Step 3: Integrate into multi_agents.py
5. → Test cross-thread scenarios
6. → Document results

Ready to proceed? 🚀
