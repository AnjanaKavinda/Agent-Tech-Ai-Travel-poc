# API Quota Management Guide - URGENT

## Issue: 429 RESOURCE_EXHAUSTED

Your chat service is hitting the Gemini API free tier limit:
- **Limit**: 5 requests per minute (RPM) per API key
- **Your usage**: 3-4 requests per chat message (agent routing, follow-ups, etc.)
- **Result**: Quota exhausted after 1-2 messages

---

## Solutions (Choose One)

### **Option 1: Add Multiple API Keys (BEST SOLUTION)** ⭐

The `model_factory.py` supports up to 6 keys per model with automatic rotation.

**Steps:**

1. **Get More Gemini API Keys** (free - 5 RPM each):
   - Go to: https://aistudio.google.com/app/apikey
   - Create 3-5 additional API keys
   - Each key gives you 5 RPM (total: 25 RPM with 5 keys)

2. **Add Keys to `.env`**:
   ```bash
   # Primary key (already have)
   GOOGLE_GEMINI_API_KEY=AIzaSyBAjkIalXoDEP__QDUvN_O9gcGoSEPXs7U
   
   # Add alternate keys (NEW)
   GOOGLE_GEMINI_API_KEY_2=AIzaSy... (your 2nd key)
   GOOGLE_GEMINI_API_KEY_3=AIzaSy... (your 3rd key)
   GOOGLE_GEMINI_API_KEY_4=AIzaSy... (your 4th key)
   GOOGLE_GEMINI_API_KEY_5=AIzaSy... (your 5th key)
   GOOGLE_GEMINI_API_KEY_6=AIzaSy... (your 6th key)
   ```

3. **Restart Service**:
   - The factory will automatically detect all keys
   - Round-robin rotation distributes load
   - 5 keys = 25 RPM total capacity

**Expected Debug Output:**
```
🔍 Debug: Loaded 5 key(s) for chat: ['AIzaSyBAjk...', 'AIzaSy...', ...]
🔑 Loaded 5 API key(s) for chat model
```

---

### **Option 2: Wait Between Requests** ⏱️

**For Testing Only:**
- Wait 60 seconds between requests
- Allows quota to reset
- Not practical for production

---

### **Option 3: Reduce API Calls** 🔧

**Temporary Fix - Disable Follow-Up Generator:**

This will reduce API calls per request from 4-5 to 2-3.

Edit `utility_funcs.py` line ~130:

```python
async def generate_follow_up_queries(user_messge, last_reply, user_profile):
    """Generate follow-up queries - DISABLED to save quota"""
    # Temporarily return empty list to save API calls
    return []
    
    # Original code commented out...
```

**Trade-off**: Lose intelligent follow-up questions, but stay under quota.

---

### **Option 4: Upgrade to Paid Tier** 💳

**Best for Production:**
- Go to: https://ai.google.dev/pricing
- Upgrade to pay-as-you-go
- Get 1,000 RPM per model
- Pay $0.075 per 1M tokens (gemini-2.5-flash)

---

## Current System Behavior

### API Calls Per Chat Message:
1. **Chat Supervisor Agent** - 1 call
2. **Tool Calls (optional)** - 0-2 calls
   - `get_user_plan_itinerary_status()` - May trigger agent calls
   - Experience/Itinerary agent delegation - 1-2 calls each
3. **Follow-Up Query Generation** - 1 call (in `utility_funcs.py`)
4. **Summarization (if needed)** - 1 call

**Total**: 3-5 calls per message with free tier limit of 5 RPM = **Quota exhausted immediately**

---

## Recommended Action Plan

### **Short Term (Today):**
1. ✅ Add 2-3 more API keys to `.env`
2. ✅ Restart service
3. ✅ Verify multiple keys loaded in logs
4. ✅ Test conversation flow

### **Medium Term (This Week):**
1. Monitor quota usage with `model_factory.get_quota_status()`
2. Consider caching responses for repeated queries
3. Optimize agent routing to reduce unnecessary calls

### **Long Term (Production):**
1. Upgrade to paid tier (1,000 RPM)
2. Implement request queuing for rate limit management
3. Add Redis caching for common queries
4. Monitor costs and usage patterns

---

## Quick Fix Script

Run this to check your current quota status:

```python
# check_quota.py
from model_factory import get_quota_status

status = get_quota_status()
print("Current Quota Status:")
print(status)
```

---

## Testing After Adding Keys

**Test Request:**
```json
{
  "message": "I would like to travel to Sri Lanka for 5 days",
  "thread_id": "0003"
}
```

**Expected Logs (with 5 keys):**
```
🔍 Debug: Loaded 5 key(s) for chat: ['AIzaSyBAjk...', 'AIzaSy...', ...]
🔑 Loaded 5 API key(s) for chat model
🔍 Debug: Loaded 5 key(s) for exp: ['AIzaSyBAjk...', 'AIzaSy...', ...]
🔑 Loaded 5 API key(s) for exp model
...
✅ No 429 errors
✅ Follow-up questions generated successfully
```

---

## Why Model Factory Helps

Your `model_factory.py` already supports multi-key rotation:

```python
# Automatically detects and uses multiple keys
keys = []
keys.append(os.getenv('GOOGLE_GEMINI_API_KEY'))      # Primary
for i in range(2, 7):
    alt_key = os.getenv(f"GOOGLE_GEMINI_API_KEY_{i}")  # Alternates
    if alt_key:
        keys.append(alt_key)
```

**Benefits:**
- ✅ Round-robin rotation
- ✅ Per-key rate tracking
- ✅ Automatic cooldown management
- ✅ 60-second recovery window
- ✅ Supports up to 6 keys per model

**With 5 keys**: 5 keys × 5 RPM = **25 requests/minute** (enough for 5-8 conversations)

---

## Status

**Current State**: ⚠️ Quota exhausted (1 key = 5 RPM)  
**Recommended Fix**: Add 4 more keys (5 total = 25 RPM)  
**Time to Fix**: 5-10 minutes  
**Impact**: Solves immediate quota issues

---

**Date**: December 26, 2025  
**Branch**: bugfix/database-update-lahiru  
**Priority**: 🔴 HIGH - Blocking production use
