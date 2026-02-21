# Critical Fix: Missing Headcount Validation

**Date**: February 8, 2026  
**Issue**: AI offering to create itinerary without collecting number of travelers (headcount)  
**Severity**: HIGH - Breaks conversation flow requirements

---

## Problem Analysis

### Issue Discovered in User Testing

User provided the following conversation flow:
1. ✅ Destination: "Sri Lanka"
2. ✅ Duration: "3 days"  
3. ✅ Dates: "June 27-30, 2026" (from Festival-aligned option)
4. ✅ Budget: "$3000"
5. ✅ Interests: "culture and nature"
6. **❌ AI Response**: "I now have everything needed. Shall I create your itinerary?"

**Missing**: Number of travelers (headcount)

### Root Cause

In `chat-service/trip_context.py`, the `get_missing_essential_fields()` method was only checking **4 fields**:
- destination
- duration/dates  
- start_date
- budget

It was **NOT checking `num_travelers`**, allowing the system to mark the trip as "ready for planning" at 76.2% completion without headcount.

---

## Fix Applied

### File: `chat-service/trip_context.py`

**Change 1: Added `num_travelers` to essential fields check**

```python
def get_missing_essential_fields(self) -> List[Dict[str, str]]:
    """Return list of missing Phase 1 (essential) fields"""
    missing = []
    
    # ... existing checks for destination, duration, dates, budget ...
    
    # ✅ CRITICAL: Add num_travelers check - essential for accurate planning
    if not self.num_travelers or self.num_travelers == 0:
        missing.append({
            "field": "num_travelers",
            "question": "How many people are traveling? 👥"
        })
    
    return missing
```

**Change 2: Updated completion calculation to include headcount**

```python
def calculate_completion(self) -> float:
    """Calculate trip context completion (0-100)"""
    
    # Phase 1: Essential fields (50% weight)
    # ✅ UPDATED: Added num_travelers to essential fields (5 total now, was 4)
    phase1_fields = [
        'destination', 
        'duration_days', 
        'start_date', 
        'budget.total', 
        'num_travelers'  # ← ADDED
    ]
    phase1_filled = 0
    
    if self.destination:
        phase1_filled += 1
    if self.duration_days or (self.start_date and self.end_date):
        phase1_filled += 1
    if self.start_date:
        phase1_filled += 1
    if self.budget.total:
        phase1_filled += 1
    if self.num_travelers and self.num_travelers > 0:  # ← ADDED
        phase1_filled += 1
    
    phase1_score = (phase1_filled / len(phase1_fields)) * 50
    # ... rest of calculation ...
```

---

## Expected Behavior After Fix

### Before Fix (WRONG)
```
Step 1: Destination + Duration → 42.5%
Step 2: Dates extracted → 42.5% (still missing budget, interests)
Step 3: Budget provided → 60%
Step 4: Interests provided → 76.2%
Step 5: AI says "I have everything needed. Shall I create your plan?" ❌
```

### After Fix (CORRECT)
```
Step 1: Destination + Duration → 40% (5 essential fields now)
Step 2: Dates extracted → 40%
Step 3: Budget provided → 50%
Step 4: Interests provided → 60%
Step 5: AI asks "How many people are traveling? 👥" ✅
Step 6: Headcount provided → 80%
Step 7: AI says "Perfect! I now have everything. Shall I create your plan?" ✅
```

---

## Testing Required

### Test Scenario
1. User: "Plan a 3-day trip to Sri Lanka"
2. AI asks for dates, budget, interests
3. User provides: dates (Jun 27-30), budget ($3000), interests (culture, nature)
4. **Expected**: AI should ask "How many people are traveling?" 
5. **Should NOT say**: "I have everything needed"

### Validation Checklist

- [ ] AI asks for headcount before offering to create plan
- [ ] `trip_context_complete` remains `false` until headcount provided
- [ ] Completion percentage stays below 100% without headcount
- [ ] `get_missing_essential_fields()` returns headcount in missing list
- [ ] After providing headcount, AI correctly offers to create plan

---

## Impact Assessment

### What Changed
- **Essential Fields**: Increased from 4 to 5 (added `num_travelers`)
- **Completion %**: Will be lower without headcount (correct behavior)
- **Planning Trigger**: Now requires all 5 essentials instead of 4

### What's Preserved
- ✅ All existing entity extraction logic
- ✅ Conversation history integration
- ✅ Code-level enforcement (safety net)
- ✅ Festival API integration
- ✅ Date extraction from recommendations
- ✅ Prompt strengthening (3 layers)

### Breaking Changes
**NONE** - This is a fix for broken behavior, not a breaking change. The system should have always required headcount.

---

## Additional Issue Discovered

### Planner Error on "Create Plan" Request

**Error**:
```
AttributeError: 'NoneType' object has no attribute 'items'
for day_key, day_info in itinerary_dict.items():
```

**Location**: `chat-service/multi_agents.py` (tool execution)

**Cause**: Planner returning `None` but code expects a dictionary

**Status**: **Separate Issue** - Not addressed in this fix. Needs investigation in travel-planner-service.

**Workaround**: This error only occurs when user explicitly requests plan creation. The headcount fix prevents the AI from offering planning prematurely, so users are less likely to hit this error.

---

## Deployment Status

- ✅ **Code Fixed**: `trip_context.py` updated
- ✅ **Rebuilt**: chat-service rebuilt without cache
- ✅ **Deployed**: Service healthy and running
- ⏳ **Testing**: Awaiting validation with user conversation flow

---

## Related Fixes in This Session

1. **Conversation History in Entity Extraction** (Lines 384-449, main.py)
   - AI can now resolve "Festival-aligned option" → dates
   
2. **Code-Level Enforcement** (Lines 1066-1111, main.py)
   - Safety net blocks premature planning offers
   
3. **Dictionary Key Bug Fix** (Line 943, main.py)
   - Fixed 'message' vs 'content' key mismatch
   
4. **Prompt Strengthening** (agent_prompts_schemas.py)
   - 3-layer enforcement (checkpoint + rules + examples)

5. **Headcount in Essential Fields** (THIS FIX)
   - Added num_travelers to required fields before planning

---

## Next Steps

1. **Test the flow** with the exact user scenario
2. **Validate** AI asks for headcount before offering planning
3. **Investigate** planner `NoneType` error (separate issue)
4. **Document** final test results

---

## Files Modified

- `chat-service/trip_context.py`
  - Line 322: Added num_travelers check in `get_missing_essential_fields()`
  - Line 480: Added num_travelers to Phase 1 fields in `calculate_completion()`
