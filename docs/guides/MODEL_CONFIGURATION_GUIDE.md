# 🔧 Gemini Model Configuration - Quick Reference

## ✅ Problem Fixed

**Issue**: Quota exhausted for `gemini-2.0-flash-exp` model  
**Solution**: Switched to `gemini-1.5-flash` (stable, better quota)

---

## 📝 Configuration Updated

**File**: `chat-service/.env`

### Models Configured:
```env
CHAT_MODEL_NAME=models/gemini-1.5-flash    # Chat agent
EXP_MODEL_NAME=models/gemini-1.5-flash     # Experience agent
ITIN_MODEL_NAME=models/gemini-1.5-flash    # Itinerary agent
SUM_MODEL_NAME=models/gemini-1.5-flash     # Summarization
```

### Temperature Settings:
```env
CHAT_TEMPERATURE=0.7   # Balance creativity/consistency
EXP_TEMPERATURE=0.7    # Same for experience planning
ITIN_TEMPERATURE=0.7   # Same for itinerary
SUM_TEMPERATURE=0.8    # Slightly more creative for summaries
```

### Retry Settings:
```env
MODEL_MAX_RETRIES=3    # Retry failed requests 3 times
MODEL_TIMEOUT=60       # 60 second timeout per request
```

---

## 🚀 Next Steps

### 1. Restart Chat Service

**If running directly with Python:**
```bash
cd chat-service
# Stop current process (Ctrl+C)
python main.py
```

**If running with Docker:**
```bash
docker-compose restart chat-service
```

### 2. Verify Model is Loaded

Check the logs for:
```
✅ Chat Model: models/gemini-1.5-flash
✅ Experience Model: models/gemini-1.5-flash
✅ Itinerary Model: models/gemini-1.5-flash
✅ Summarization Model: models/gemini-1.5-flash
```

### 3. Test the Service

```bash
curl -X POST http://localhost:8080/message \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "demo_user",
    "thread_id": "001",
    "message": "I would like to plan a trip to Sri Lanka"
  }'
```

---

## 🎯 Available Gemini Models

### Recommended (Stable, Good Quota):

| Model | Use Case | Speed | Cost |
|-------|----------|-------|------|
| **gemini-1.5-flash** | General use, fast responses | ⚡⚡⚡ | $ |
| **gemini-1.5-pro** | Complex reasoning, high quality | ⚡⚡ | $$ |

### Experimental (May Have Quota Issues):

| Model | Use Case | Speed | Cost |
|-------|----------|-------|------|
| gemini-2.0-flash-exp | Latest features (experimental) | ⚡⚡⚡ | $ |
| gemini-2.5-flash | Newest, beta testing | ⚡⚡⚡ | $ |

---

## 🔄 How to Change Models

### Option 1: Same Model for All Agents (Recommended)
```env
# Use flash for all agents (fast, cost-effective)
CHAT_MODEL_NAME=models/gemini-1.5-flash
EXP_MODEL_NAME=models/gemini-1.5-flash
ITIN_MODEL_NAME=models/gemini-1.5-flash
SUM_MODEL_NAME=models/gemini-1.5-flash
```

### Option 2: Mixed Models (Advanced)
```env
# Use flash for most, pro for complex planning
CHAT_MODEL_NAME=models/gemini-1.5-flash
EXP_MODEL_NAME=models/gemini-1.5-pro      # More capable
ITIN_MODEL_NAME=models/gemini-1.5-pro     # More capable
SUM_MODEL_NAME=models/gemini-1.5-flash    # Simple task
```

### Option 3: Try Newer Models (If Quota Available)
```env
# Try 2.0 or 2.5 if your API key has quota
CHAT_MODEL_NAME=models/gemini-2.0-flash-exp
EXP_MODEL_NAME=models/gemini-2.0-flash-exp
ITIN_MODEL_NAME=models/gemini-2.0-flash-exp
SUM_MODEL_NAME=models/gemini-2.0-flash-exp
```

---

## 📊 Model Format Options

**Both formats work:**
```env
# With "models/" prefix
CHAT_MODEL_NAME=models/gemini-1.5-flash

# Without prefix (will be added automatically)
CHAT_MODEL_NAME=gemini-1.5-flash
```

---

## ⚠️ Troubleshooting

### Issue: Still Getting Quota Errors

**Solution 1: Wait for Quota Reset**
- Free tier quotas reset daily/hourly
- Check: https://ai.dev/usage?tab=rate-limit

**Solution 2: Use Different API Key**
```env
GOOGLE_GEMINI_API_KEY=your-other-api-key
```

**Solution 3: Upgrade to Paid Plan**
- Visit: https://ai.google.dev/pricing
- Paid plans have much higher quotas

---

### Issue: Model Not Found Error

**Error**: `Model 'gemini-x.x-xxx' not found`

**Solution**: Use full model name with prefix
```env
# ✅ Correct
CHAT_MODEL_NAME=models/gemini-1.5-flash

# ❌ Wrong
CHAT_MODEL_NAME=gemini-1.5-flash-latest
```

---

### Issue: Slow Responses

**Solution**: Adjust temperature or switch models
```env
# Lower temperature = faster, more consistent
CHAT_TEMPERATURE=0.5

# Or use flash instead of pro
CHAT_MODEL_NAME=models/gemini-1.5-flash
```

---

## 🎛️ Temperature Guide

| Temperature | Behavior | Use Case |
|------------|----------|----------|
| **0.0-0.3** | Very deterministic | Factual Q&A, data extraction |
| **0.4-0.6** | Balanced | General chat, planning |
| **0.7-0.9** | Creative | Content generation, summaries |
| **1.0+** | Very creative | Creative writing, brainstorming |

**Current Settings:**
```env
CHAT_TEMPERATURE=0.7   # Good balance
EXP_TEMPERATURE=0.7    # Same
ITIN_TEMPERATURE=0.7   # Same
SUM_TEMPERATURE=0.8    # Slightly more creative
```

---

## 📈 Monitoring Usage

### Check Your Quota:
1. Visit: https://ai.dev/usage?tab=rate-limit
2. Check "Requests per day" and "Tokens per minute"
3. See which models are at quota

### View Usage in Logs:
```bash
# Check chat service logs for quota warnings
docker-compose logs chat-service | grep -i quota

# Or in PowerShell
docker-compose logs chat-service | Select-String -Pattern "quota"
```

---

## 🔐 Multiple API Keys (Advanced)

If you have multiple API keys, you can rotate them:

**Option 1: Single Key (Current)**
```env
GOOGLE_GEMINI_API_KEY=AIzaSyDSMrXESutKVqYJQjCynbCpuIeuvS9_DyQ
```

**Option 2: Multiple Keys (Future Enhancement)**
```python
# In model_factory.py or multi_agents.py
api_keys = [
    os.getenv("GOOGLE_GEMINI_API_KEY_1"),
    os.getenv("GOOGLE_GEMINI_API_KEY_2"),
    os.getenv("GOOGLE_GEMINI_API_KEY_3"),
]
# Rotate on quota exhausted
```

---

## ✅ Summary

**What Changed:**
- ❌ Old: `gemini-2.0-flash-exp` (quota exhausted)
- ✅ New: `gemini-1.5-flash` (stable, available quota)

**What to Do:**
1. ✅ Configuration updated in `.env`
2. ⏳ Restart chat-service
3. ⏳ Test with a message
4. ⏳ Monitor logs for successful responses

**Expected Result:**
- No more quota errors
- Chat service works normally
- Responses may be slightly different (1.5 vs 2.0) but quality is good

---

**Status**: ✅ Configuration Fixed  
**Date**: January 4, 2026  
**Next**: Restart service and test
