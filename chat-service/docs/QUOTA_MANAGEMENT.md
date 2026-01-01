# API Quota Management Guide

**Date**: December 29, 2024  
**Issue**: Gemini 2.5 Flash Daily Quota Exceeded

## Problem

You've hit the **free tier daily quota** for gemini-2.5-flash:

```
Quota exceeded: generativelanguage.googleapis.com/generate_content_free_tier_requests
Limit: 20 requests per day per model
Model: gemini-2.5-flash
```

This is a **daily limit**, not per-minute. The free tier allows only **20 requests per day** for gemini-2.5-flash.

## Solutions Applied

### ✅ Temporary Fix: Switched to Gemini 1.5 Flash

I've updated all models to use `gemini-1.5-flash` which has higher quotas:

**Files Modified:**
1. `multi_agents.py` - All 4 models (chat, exp, itin, sum)
2. `utility_funcs.py` - Follow-up query generation

**Gemini 1.5 Flash Free Tier Limits:**
- 15 RPM (requests per minute)
- 1 million TPM (tokens per minute)  
- 1,500 RPD (requests per day) ✅ Much higher!

## Long-Term Solutions

### Option 1: Upgrade to Paid Plan (Recommended for Production)

**Pay-as-you-go pricing:**
- Input: $0.075 per 1M tokens
- Output: $0.30 per 1M tokens
- **No daily request limits**
- Higher RPM limits

**How to upgrade:**
1. Go to: https://ai.google.dev/pricing
2. Enable billing on your Google Cloud project
3. Update API keys in `.env` with paid project keys

### Option 2: Use Multiple API Keys (Current Setup)

Your `model_factory.py` already supports multiple keys:

**Add more keys to `.env`:**
```env
# Chat model keys
chat=YOUR_KEY_1
chat_2=YOUR_KEY_2
chat_3=YOUR_KEY_3

# Experience model keys
exp=YOUR_KEY_4
exp_2=YOUR_KEY_5

# Itinerary model keys  
itin=YOUR_KEY_6
itin_2=YOUR_KEY_7

# Summarization model keys
sum=YOUR_KEY_8
sum_2=YOUR_KEY_9
```

Each key gets its own 20/day quota, effectively multiplying your daily limit.

### Option 3: Implement Request Caching

**Benefits:**
- Reduce redundant API calls
- Save quota for unique requests
- Faster response times

**Implementation:**
```python
# Add to main.py
from functools import lru_cache
import hashlib

def get_cache_key(message: str, user_id: str) -> str:
    return hashlib.md5(f"{message}:{user_id}".encode()).hexdigest()

# Cache responses for 1 hour
response_cache = {}

# Before agent call:
cache_key = get_cache_key(payload.message, user_id)
if cache_key in response_cache:
    return response_cache[cache_key]

# After agent call:
response_cache[cache_key] = result
```

### Option 4: Reduce API Calls

**Current API usage per request:**
1. Agent orchestration (3-5 calls depending on routing)
2. Follow-up query generation (1 call)
3. Memory operations (if enabled)

**Optimizations:**
- Disable follow-up generation for simple queries
- Batch multiple user messages before calling agent
- Use local NLP for entity extraction instead of LLM

## Current Configuration

**Models in use:**
```python
# multi_agents.py
model_chat = "gemini-1.5-flash"      # Changed from 2.5
model_exp = "gemini-1.5-flash"       # Changed from 2.5
model_itin = "gemini-1.5-flash"      # Changed from 2.5
summarization_model = "gemini-1.5-flash"  # Changed from 2.5

# utility_funcs.py
follow_up_model = "gemini-1.5-flash"  # Changed from 2.5
```

## Monitoring Quota Usage

**Check your usage:**
1. Go to: https://ai.dev/usage?tab=rate-limit
2. Monitor daily request counts
3. Set up alerts before hitting limits

**In logs:**
```bash
# Watch for quota warnings
python main.py 2>&1 | grep -i "quota\|429\|ResourceExhausted"
```

## Emergency Actions When Quota Exceeded

### 1. Switch Models Immediately
```python
# In multi_agents.py, change all models to:
model_name="models/gemini-1.5-flash"
# Or even to gemini-1.5-pro (higher quality, lower quota)
```

### 2. Disable Optional Features
```python
# In main.py, temporarily disable:
ENABLE_MEMORY = False  # Skip memory operations
generator = None       # Skip follow-up generation
```

### 3. Use Fallback Responses
```python
# Add to main.py message endpoint:
try:
    agent_result = await _invoke_agent(...)
except ResourceExhausted:
    return {
        "response": "I'm experiencing high demand. Please try again in a few minutes.",
        "follow_up_questions": [],
        "suggestions": ["Try again later", "Contact support"]
    }
```

## Testing After Changes

**Restart the service:**
```bash
cd chat-service
# Stop any running instances
python main.py
```

**Test request:**
```bash
curl -X POST http://localhost:8006/message \
  -H "Content-Type: application/json" \
  -d '{"message": "Test message", "thread_id": "test123"}'
```

**Expected logs:**
```
⚠️  Using gemini-1.5-flash due to gemini-2.5-flash quota limits
🔧 Initializing rate-limited models...
✅ Chat Service Ready
```

## Cost Comparison

### Free Tier (Current)
- Gemini 1.5 Flash: 1,500 requests/day
- Gemini 2.5 Flash: 20 requests/day ❌
- Cost: $0/month

### Paid Tier
- No daily limits
- 15 RPM (can request increase)
- Cost: ~$0.10 per 1,000 requests
- **Estimated monthly cost for 10,000 requests: $1-2**

## Recommendations

### Immediate (Today)
✅ **DONE**: Switched to gemini-1.5-flash
- Continue testing with 1.5-flash
- Monitor daily usage

### Short-term (This Week)
1. Add 2-3 more API keys to `.env` for rotation
2. Implement response caching for common queries
3. Test quota with realistic load

### Long-term (Production)
1. **Upgrade to paid plan** ($1-2/month is negligible)
2. Implement comprehensive caching strategy
3. Monitor usage with alerts
4. Consider using gemini-1.5-pro for better quality

## Support Resources

- **Quota Documentation**: https://ai.google.dev/gemini-api/docs/rate-limits
- **Usage Dashboard**: https://ai.dev/usage?tab=rate-limit
- **Pricing**: https://ai.google.dev/pricing
- **Billing Setup**: https://console.cloud.google.com/billing

---

**Current Status**: ✅ Using gemini-1.5-flash (1,500 req/day)  
**Next Action**: Test service with new configuration  
**Upgrade Recommended**: Yes, for production deployment
