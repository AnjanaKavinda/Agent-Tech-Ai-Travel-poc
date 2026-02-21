# Chat Service Context Awareness Analysis & Recommendations

**Date**: February 8, 2026  
**Issue**: Chat lacks intelligent awareness of user interests (nature, culture, festivals, etc.) and conversation history  
**Impact**: System doesn't provide contextual recommendations based on accumulated knowledge

---

## Current State Analysis

### ✅ What's Working

1. **PostgreSQL Checkpointer (LangGraph)**
   - Location: `multi_agents.py` line 54-73
   - Stores conversation state persistently
   - Survives service restarts
   - Thread-based conversation isolation

2. **Trip Context Model (`ComprehensiveTripContext`)**
   - Location: `trip_context.py`
   - Comprehensive data structure with:
     - `interests: List[str]` - User interests (nature, culture, adventure, food, beaches)
     - `priority_interests: List[str]` - Top 3 interests
     - Progressive disclosure (Phase 1-3)
     - Budget, dates, travelers, preferences

3. **Entity Extraction**
   - Location: `main.py` line 388-650 (`_extract_trip_entities`)
   - Extracts destination, dates, budget, interests from user messages
   - Uses conversation history for context

4. **Festival Calendar Integration**
   - Location: `multi_agents.py` line 370-420
   - Fetches festival data when month is mentioned
   - **BUG FIXED**: Now detects festival names (e.g., "Esala Perahera") in addition to months

### ❌ What's Missing

1. **Context Injection to AI Prompt** ⚠️ CRITICAL
   - Festival data is enriched ✅
   - **But interests, past conversation themes are NOT injected into AI context**
   - AI doesn't "remember" that user said "I love nature" in message #1

2. **Interest-Based Context Enhancement**
   - When user mentions "nature" → System should inject:
     - National parks in destination
     - Wildlife experiences
     - Scenic hiking trails
     - Nature-focused accommodations
   - **Currently**: Only stored in `trip_context.interests`, not actively used

3. **Conversation Memory Retrieval**
   - System has memory service (`memory-service`) but not fully leveraged
   - Previous mentions of preferences should enhance current responses

4. **Semantic Search for Context**
   - User says "I want something relaxing" → Should recall they mentioned "beaches" earlier
   - Need cross-message context linking

---

## Problem Example (Your Scenario)

### Message Flow:
```
Message #1: "Plan 3-day trip to Sri Lanka"
→ AI asks about dates, budget, interests

Message #2: "I'm thinking July. Is that good?"
→ ✅ System fetches July festivals (Esala Perahera July 29)
→ ✅ AI mentions Esala Perahera with correct date

Message #3: "I would love to attend Esala Perahera. Create plan based on festival dates"
→ ❌ System says "I cannot provide exact date" 
→ ❌ Doesn't detect "Esala Perahera" → No July festival data injected
```

### Root Causes:
1. **Festival detection only triggers on month names** (fixed now ✅)
2. **Previous festival data from Message #2 not stored in trip context**
3. **AI doesn't have access to earlier conversation where July 29 was mentioned**

---

## Recommended Solutions

### 🎯 **Solution 1: Enhanced Context Injection** (IMMEDIATE - 2 hours)

**What**: Inject ALL trip context into every AI prompt, not just trip summary

**Implementation**:
```python
# Location: multi_agents.py line 395

# CURRENT (Minimal context):
enhanced_message = f"{message}\n\n{festival_context}"

# PROPOSED (Rich context):
context_blocks = []

# 1. Trip basics
if trip_context_summary:
    context_blocks.append(f"📋 **Current Trip Context**:\n{trip_context_summary}")

# 2. Interests (NEW)
if trip_context and trip_context.interests:
    interests_text = ", ".join(trip_context.interests)
    context_blocks.append(f"✨ **User Interests**: {interests_text}")
    
    # Add interest-specific guidance
    interest_guidance = []
    if "nature" in [i.lower() for i in trip_context.interests]:
        interest_guidance.append("- Prioritize national parks, scenic viewpoints, wildlife experiences")
    if "culture" in [i.lower() for i in trip_context.interests]:
        interest_guidance.append("- Emphasize temples, heritage sites, local traditions")
    if "adventure" in [i.lower() for i in trip_context.interests]:
        interest_guidance.append("- Suggest hiking, trekking, water sports")
    if "food" in [i.lower() for i in trip_context.interests]:
        interest_guidance.append("- Highlight local cuisine, street food, cooking classes")
    if "beaches" in [i.lower() for i in trip_context.interests]:
        interest_guidance.append("- Focus on coastal areas, beach resorts, water activities")
    
    if interest_guidance:
        context_blocks.append("**Recommendation Priorities**:\n" + "\n".join(interest_guidance))

# 3. Festivals (existing)
if festivals:
    context_blocks.append(festival_context)

# 4. Past context summary (NEW)
if len(conversation_history) > 3:
    past_highlights = extract_conversation_highlights(conversation_history)
    if past_highlights:
        context_blocks.append(f"📝 **Previous Discussion**: {past_highlights}")

enhanced_message = f"{message}\n\n" + "\n\n".join(context_blocks)
```

**Benefits**:
- ✅ AI knows user's interests on every message
- ✅ Recommendations automatically aligned with preferences
- ✅ Context persists across conversation

**Files to Modify**:
- `multi_agents.py` (line 370-420)
- `agent_prompts_schemas.py` (update prompts to use context)

---

### 🎯 **Solution 2: Interest-Aware Festival Detection** (IMMEDIATE - 30 minutes)

**What**: When user mentions festival → Auto-detect their interest in "culture" or "festivals"

**Implementation**:
```python
# Location: multi_agents.py line 390

festival_month_mapping = {
    'esala perahera': 7,
    'esala poya': 7,
    'vesak': 5,
    'poson': 6,
    # ... existing mappings
}

# NEW: When festival detected, auto-add cultural interest
if not detected_month:
    for festival_keyword, month_num in festival_month_mapping.items():
        if festival_keyword in message_lower:
            detected_month = month_num
            
            # ✨ NEW: Auto-add cultural interest
            if trip_context and "culture" not in trip_context.interests:
                trip_context.interests.append("culture")
                trip_context.interests.append("festivals")
                logger.info(f"✨ Auto-added interests: culture, festivals (user mentioned {festival_keyword})")
            
            break
```

**Benefits**:
- ✅ System learns user interests automatically
- ✅ Future recommendations include cultural elements
- ✅ No need for explicit "I'm interested in culture"

**Files to Modify**:
- `multi_agents.py` (line 390-420)

---

### 🎯 **Solution 3: Conversation Highlights Extraction** (SHORT TERM - 4 hours)

**What**: Extract key facts from conversation history and inject into context

**Implementation**:
```python
# Location: NEW file utility_funcs.py or multi_agents.py

def extract_conversation_highlights(conversation_history: List[Dict]) -> str:
    """
    Extract key facts from conversation history for context injection
    
    Returns concise summary like:
    "User mentioned: interest in nature (msg#1), prefers July travel (msg#2), wants beach time (msg#3)"
    """
    highlights = []
    
    for i, msg in enumerate(conversation_history[-10:], 1):  # Last 10 messages
        if msg.get("role") == "user":
            text = msg.get("message", "").lower()
            
            # Interest detection patterns
            if any(word in text for word in ["nature", "wildlife", "parks", "safari"]):
                highlights.append(f"nature interest (msg#{i})")
            if any(word in text for word in ["culture", "temple", "heritage", "history"]):
                highlights.append(f"cultural interest (msg#{i})")
            if any(word in text for word in ["beach", "coast", "ocean", "swimming"]):
                highlights.append(f"beach preference (msg#{i})")
            if any(word in text for word in ["adventure", "hiking", "trekking", "climbing"]):
                highlights.append(f"adventure interest (msg#{i})")
            if any(word in text for word in ["food", "cuisine", "restaurant", "dining"]):
                highlights.append(f"food interest (msg#{i})")
            if any(word in text for word in ["relax", "peaceful", "calm", "quiet"]):
                highlights.append(f"relaxation preference (msg#{i})")
            
            # Date/timing mentions
            month_pattern = r'\b(january|february|march|april|may|june|july|august|september|october|november|december)\b'
            if re.search(month_pattern, text, re.IGNORECASE):
                month = re.search(month_pattern, text, re.IGNORECASE).group(1)
                highlights.append(f"prefers {month} travel (msg#{i})")
    
    # Remove duplicates, keep most recent
    unique_highlights = []
    seen = set()
    for h in reversed(highlights):
        key = h.split("(msg#")[0].strip()
        if key not in seen:
            unique_highlights.append(h)
            seen.add(key)
    
    if unique_highlights:
        return "User mentioned: " + ", ".join(reversed(unique_highlights[:5]))  # Top 5
    return ""
```

**Usage**:
```python
# In multi_agents.py before invoking AI
conversation_highlights = extract_conversation_highlights(conversation_history)
if conversation_highlights:
    enhanced_message += f"\n\n📝 {conversation_highlights}"
```

**Benefits**:
- ✅ AI aware of conversation history without full context
- ✅ Reduces token usage vs sending full history
- ✅ Highlights most relevant facts

**Files to Create/Modify**:
- `utility_funcs.py` (add function)
- `multi_agents.py` (use function)

---

### 🎯 **Solution 4: Memory Service Integration** (MEDIUM TERM - 1 day)

**What**: Leverage existing `memory-service` for semantic search of past conversations

**Current Status**:
- Memory service exists (`memory-service/`)
- Has embeddings-based search
- **Not fully integrated with chat flow**

**Implementation**:
```python
# Location: multi_agents.py line 350

async def enrich_message_with_memory(message, user_id, thread_id, trip_context):
    """
    Query memory service for relevant past conversations
    """
    try:
        # Search for relevant memories
        memory_results = await search_memory_fun(
            queries=[message],
            user_id=user_id,
            thread_id=thread_id,
            top_k=3
        )
        
        if memory_results.get("results"):
            relevant_context = []
            for mem in memory_results["results"]:
                # Extract key points
                if mem.get("content"):
                    relevant_context.append(mem["content"])
            
            if relevant_context:
                memory_summary = "Previous relevant discussions:\n" + "\n".join([f"- {c}" for c in relevant_context[:3]])
                return memory_summary
    except Exception as e:
        logger.warning(f"Memory search failed: {e}")
    
    return ""

# Use before AI invocation:
memory_context = await enrich_message_with_memory(message, user_id, thread_id, trip_context)
if memory_context:
    enhanced_message += f"\n\n{memory_context}"
```

**Benefits**:
- ✅ Semantic search finds related past discussions
- ✅ Works across multiple conversations
- ✅ User says "like last time" → System knows what that means

**Files to Modify**:
- `multi_agents.py` (add memory enrichment)
- `main.py` (ensure memory service calls work)

---

### 🎯 **Solution 5: Interest-Based Service Data Injection** (LONG TERM - 2 days)

**What**: When interests detected, pre-fetch relevant data from services

**Implementation**:
```python
# Location: NEW file context_enrichment.py

async def enrich_context_with_service_data(trip_context, destination):
    """
    Based on user interests, pre-fetch relevant data from services
    """
    enrichments = {}
    
    if not trip_context or not trip_context.interests:
        return enrichments
    
    interests_lower = [i.lower() for i in trip_context.interests]
    
    # Nature interests → Fetch sightseeing (nature category)
    if any(i in interests_lower for i in ["nature", "wildlife", "parks"]):
        try:
            # Call sightseeing-service with nature filter
            nature_spots = await call_sightseeing_service(
                city=destination,
                category="nature",
                limit=5
            )
            if nature_spots:
                enrichments["nature_recommendations"] = [
                    f"{s['name']} (rating: {s.get('rating', 'N/A')})"
                    for s in nature_spots[:3]
                ]
        except Exception as e:
            logger.warning(f"Failed to fetch nature spots: {e}")
    
    # Cultural interests → Fetch temples, heritage sites
    if any(i in interests_lower for i in ["culture", "history", "heritage"]):
        try:
            cultural_spots = await call_sightseeing_service(
                city=destination,
                category="cultural",
                limit=5
            )
            if cultural_spots:
                enrichments["cultural_recommendations"] = [
                    f"{s['name']}"
                    for s in cultural_spots[:3]
                ]
        except Exception as e:
            logger.warning(f"Failed to fetch cultural spots: {e}")
    
    # Food interests → Fetch top restaurants
    if "food" in interests_lower or "dining" in interests_lower:
        try:
            restaurants = await call_dining_service(
                city=destination,
                meal_type="lunch",
                limit=3
            )
            if restaurants:
                enrichments["food_recommendations"] = [
                    f"{r['name']} ({r.get('cuisine', 'Local')})"
                    for r in restaurants[:3]
                ]
        except Exception as e:
            logger.warning(f"Failed to fetch restaurants: {e}")
    
    return enrichments

# Format enrichments for AI prompt:
def format_enrichments_for_prompt(enrichments):
    if not enrichments:
        return ""
    
    lines = ["**Destination Highlights (based on your interests)**:"]
    
    if "nature_recommendations" in enrichments:
        lines.append(f"🌿 Nature: {', '.join(enrichments['nature_recommendations'])}")
    if "cultural_recommendations" in enrichments:
        lines.append(f"🏛️ Culture: {', '.join(enrichments['cultural_recommendations'])}")
    if "food_recommendations" in enrichments:
        lines.append(f"🍽️ Dining: {', '.join(enrichments['food_recommendations'])}")
    
    return "\n".join(lines)
```

**Benefits**:
- ✅ Proactive data fetching based on interests
- ✅ AI has concrete recommendations to offer
- ✅ Reduces hallucination (real data, not made up)
- ✅ Better user experience (faster recommendations)

**Files to Create**:
- `context_enrichment.py` (new file)
- `multi_agents.py` (call enrichment before AI)

---

## Implementation Priority

### 🚀 Phase 1: Immediate Fixes (Today - 3 hours)

1. **Festival Detection Fix** ✅ DONE
   - Added festival keyword detection
   - Maps festival names to months

2. **Enhanced Context Injection** (2 hours)
   - Inject interests into AI prompt
   - Add interest-specific guidance
   - **Files**: `multi_agents.py`, `agent_prompts_schemas.py`

3. **Auto-Interest Detection** (30 minutes)
   - When festival mentioned → add "culture" interest
   - **Files**: `multi_agents.py`

### 📅 Phase 2: Short Term (This Week - 1 day)

4. **Conversation Highlights Extraction** (4 hours)
   - Extract key facts from history
   - Inject into context
   - **Files**: `utility_funcs.py`, `multi_agents.py`

5. **Testing & Validation** (2 hours)
   - Test with your 3-message scenario
   - Verify interests persist
   - Check festival awareness

### 📅 Phase 3: Medium Term (Next Sprint - 2 days)

6. **Memory Service Integration** (1 day)
   - Semantic search for past conversations
   - Cross-thread context awareness

7. **Interest-Based Data Enrichment** (1 day)
   - Pre-fetch service data based on interests
   - Proactive recommendations

---

## Expected Improvements

### Before (Current):
```
User: "I love nature" (Message #1)
AI: "Great! What dates?"

User: "July is good?" (Message #2)
AI: "July has Esala Perahera festival on July 29"

User: "Create plan for Esala Perahera" (Message #3)
AI: "I cannot provide exact date..." ❌
```

### After (With Fixes):
```
User: "I love nature" (Message #1)
→ System stores: interests = ["nature"]
AI: "Great! What dates? (BTW, here are top nature spots in Sri Lanka)"

User: "July is good?" (Message #2)
→ System fetches: July festivals (Esala Perahera July 29)
→ Detects: Cultural interest (festival mention)
→ Stores: interests = ["nature", "culture", "festivals"]
AI: "July is excellent! Esala Perahera on July 29. Plus great for nature (dry season on east coast)"

User: "Create plan for Esala Perahera" (Message #3)
→ System detects: "Esala Perahera" → fetch July festivals
→ Context includes: interests = ["nature", "culture", "festivals"]
→ Previous mention: "July 29" from Message #2
AI: "Perfect! Planning 3-day trip centered on Esala Perahera (July 29). 
     Including: Nature experiences (your interest) + Cultural sites + Festival day" ✅
```

---

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER MESSAGE                             │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CONTEXT ENRICHMENT LAYER                      │
├─────────────────────────────────────────────────────────────────┤
│  1. Extract trip_context (destination, dates, interests)        │
│  2. Detect festivals/events in message                          │
│  3. Fetch festival data (if month/festival detected)            │
│  4. Extract conversation highlights (last 10 messages)          │
│  5. Query memory service (semantic search)                      │
│  6. Fetch service data based on interests                       │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    ENHANCED MESSAGE ASSEMBLY                     │
├─────────────────────────────────────────────────────────────────┤
│  {original_message}                                             │
│                                                                 │
│  📋 Trip Context: Sri Lanka, 3 days, July                       │
│  ✨ Interests: nature, culture, festivals                       │
│  🎉 Festivals: Esala Perahera (July 29, 2026)                   │
│  📝 Previous: User prefers relaxing pace (msg#2)                │
│  🌿 Nature Spots: Yala NP, Horton Plains, Sinharaja            │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                         AI AGENT (LangGraph)                     │
│                 with full context awareness                      │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
                     INTELLIGENT RESPONSE
```

---

## Testing Checklist

After implementing Phase 1 fixes:

- [ ] Test festival detection
  - [ ] Message contains "Esala Perahera" → Fetches July festivals
  - [ ] Message contains "July" → Fetches July festivals
  - [ ] Message contains "Vesak" → Fetches May festivals

- [ ] Test interest persistence
  - [ ] Message #1: "I love nature" → interests = ["nature"]
  - [ ] Message #2: Check AI prompt includes "User Interests: nature"
  - [ ] Message #3: Verify interests still present

- [ ] Test auto-interest detection
  - [ ] User mentions festival → "culture" added to interests
  - [ ] User mentions "beach" → "beaches" added to interests

- [ ] Test your exact scenario
  - [ ] Message #3 "I want to attend Esala Perahera" → Should show July 29 date

---

## Next Steps

1. **Review this document** - Agree on priority
2. **Implement Phase 1** - Enhanced context injection (3 hours)
3. **Test with your scenario** - Validate fixes work
4. **Document changes** - Update code comments
5. **Plan Phase 2** - Conversation highlights extraction

**Estimated Total Time**: 
- Phase 1 (Immediate): 3 hours
- Phase 2 (Short term): 1 day
- Phase 3 (Medium term): 2 days

**Total**: ~3 days for complete intelligent context awareness
