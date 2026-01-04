# 🚀 Quick Setup Guide - Environment Variables

**⚡ Fast track to get your services running with environment variables**

---

## 📦 What You Need

1. **Google Gemini API Key** (required)
   - Get it: https://ai.google.dev/
   - Free tier: 15 requests/minute

2. **Google Maps API Key** (for sightseeing service)
   - Get it: https://console.cloud.google.com/apis/credentials
   - Free tier: Limited searches/day

---

## ⚙️ 5-Minute Setup

### Step 1: Copy Environment Templates

```powershell
# Run from project root
cd chat-service
Copy-Item .env.example .env

cd ..\travel-planner-service
Copy-Item .env.example .env

cd ..\transport-service
Copy-Item .env.example .env

cd ..\sightseeing-service
Copy-Item .env.example .env

cd ..
```

### Step 2: Add Your API Keys

Edit each `.env` file and replace placeholder values:

**Minimum Required**:
```bash
# In ALL service .env files:
GOOGLE_GEMINI_API_KEY=your-actual-gemini-key-here

# In sightseeing-service/.env only:
GOOGLE_MAPS_API_KEY=your-actual-maps-key-here
```

### Step 3: Start Services

```powershell
docker-compose up -d
```

### Step 4: Verify

```powershell
# Check health endpoints
curl http://localhost:8000/health
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health

# Check logs for successful startup
docker-compose logs chat-service | Select-String "Model"
docker-compose logs transport-service | Select-String "fallback"
```

---

## 🎯 What Changed?

### Before (❌ INSECURE & INFLEXIBLE)
```python
# API keys hardcoded in source code
api_key = "AIzaSyBIqEc4V5-o4GxsrKo3djWYgao6hZZR4oM"  # SECURITY RISK!

# Models hardcoded in source code
model = "gemini-2.5-flash"  # Can't change without editing code
```

### After (✅ SECURE & FLEXIBLE)
```python
# API keys from environment
api_key = os.getenv("GOOGLE_GEMINI_API_KEY")  # Secure!

# Models from environment
model = os.getenv("TRANSPORT_MODEL", "gemini-2.5-flash")  # Flexible!
```

---

## 🔑 Key Environment Variables

### All Services
```bash
GOOGLE_GEMINI_API_KEY=your-key-here
LOG_LEVEL=INFO
DEBUG_MODE=false
ENVIRONMENT=development
```

### Chat Service
```bash
CHAT_MODEL_NAME=gemini-2.0-flash-exp
EXP_MODEL_NAME=gemini-2.0-flash-exp
ITIN_MODEL_NAME=gemini-2.0-flash-exp
SUM_MODEL_NAME=gemini-2.0-flash-exp
QUERY_MODEL_NAME=gemini-2.0-flash-exp

CHAT_TEMPERATURE=0.7
EXP_TEMPERATURE=0.5
ITIN_TEMPERATURE=0.3
SUM_TEMPERATURE=0.3
```

### Travel Planner Service
```bash
PLANNER_GEMINI_MODEL=gemini-2.0-flash
PLANNER_GEMINI_TEMPERATURE=0.2
DATABASE_URL=postgresql://user:pass@localhost:5432/travel_planner
REDIS_URL=redis://localhost:6379/0
```

### Transport Service
```bash
TRANSPORT_MODEL=gemini-2.5-flash
TRANSPORT_FALLBACK_MODELS=gemini-2.5-flash,gemini-2.0-flash-exp,gemini-1.5-flash
GOOGLE_AI_API_KEY=your-key-here
GOOGLE_AI_API_KEY_2=optional-second-key  # For quota management
RPM=15  # Requests per minute
```

### Sightseeing Service
```bash
SIGHTSEEING_MODEL=gemini-2.5-flash
GOOGLE_MAPS_API_KEY=your-maps-key-here
GEMINI_GENERATE_KEY=your-gemini-key-here
GEMINI_SUGGEST_KEY=your-gemini-key-here
REDIS_URL=redis://localhost:6379/5
CACHE_TTL_SEC=300
```

---

## 🔧 Quick Troubleshooting

### Issue: "API key not found"
```bash
# Check .env file exists
ls chat-service/.env

# Check variable name (case-sensitive!)
grep GOOGLE_GEMINI_API_KEY chat-service/.env

# Restart service
docker-compose restart chat-service
```

### Issue: "Model not found" (404)
```bash
# Update model to newer version in .env
CHAT_MODEL_NAME=gemini-2.0-flash-exp  # Use this instead

# Or try fallback model
CHAT_MODEL_NAME=gemini-1.5-flash
```

### Issue: Quota exceeded (429)
```bash
# Add multiple API keys (transport service)
GOOGLE_AI_API_KEY_2=your-second-key
GOOGLE_AI_API_KEY_3=your-third-key

# Or reduce request rate
RPM=10  # Lower from 15

# Or enable caching
REDIS_URL=redis://localhost:6379/0
```

### Issue: Service won't start
```bash
# Check logs
docker-compose logs chat-service

# Verify .env location
# Must be in service directory!
chat-service/.env  ✅
.env               ❌ (wrong location)

# Check docker-compose.yml has env_file
services:
  chat-service:
    env_file: .env  ✅
```

---

## 📚 Full Documentation

- **Master Guide**: `ENV_CONFIGURATION_ALL_SERVICES.md` (500+ lines)
- **Chat Service**: `chat-service/ENV_CONFIGURATION_GUIDE.md` (600+ lines)
- **Migration Summary**: `ENV_MIGRATION_SUMMARY.md`
- **Service Templates**: Each service has `.env.example`

---

## ✅ Verification Checklist

Before testing:
- [ ] `.env` files created in all 4 service directories
- [ ] `GOOGLE_GEMINI_API_KEY` set in all services
- [ ] `GOOGLE_MAPS_API_KEY` set in sightseeing-service
- [ ] No placeholder values like "your-key-here"
- [ ] Services restarted after updating .env
- [ ] Logs show successful configuration loading
- [ ] Health endpoints respond

---

## 🎯 Testing Enhanced Follow-Up Questions

Once configured, test the enhanced options:

```bash
# Start chat conversation
curl -X POST http://localhost:8000/chat/message \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user",
    "message": "I want to plan a trip"
  }'
```

**You should see**:
- ✅ 15 interest options (adventure, culture, food, etc.)
- ✅ 7 accommodation types (hotel, hostel, resort, etc.)
- ✅ 8+ dietary preferences (vegetarian, vegan, halal, etc.)
- ✅ 12 keyword categories for auto-detection

---

## 🚨 Critical Security Note

**NEVER** commit `.env` files to git:

```bash
# Verify .gitignore has:
.env
*.env
!.env.example
```

**Check no .env files in git**:
```bash
git status
# Should NOT show any .env files (only .env.example)
```

---

## 💡 Pro Tips

1. **Multiple API Keys**: Transport service supports 6 keys for quota management
2. **Model Fallback**: Set `TRANSPORT_FALLBACK_MODELS` for automatic failover
3. **Redis Caching**: Significantly reduces API calls (set `REDIS_URL`)
4. **Temperature Tuning**: 0.2-0.3 for factual, 0.5-0.7 for creative
5. **Environment Profiles**: Create `.env.dev`, `.env.staging`, `.env.prod`

---

## 📞 Need Help?

1. Check logs: `docker-compose logs [service-name]`
2. Review `.env.example` for all available options
3. Read master guide: `ENV_CONFIGURATION_ALL_SERVICES.md`
4. Check troubleshooting section in documentation

---

**Setup Time**: 5 minutes  
**Difficulty**: Easy  
**Status**: ✅ Ready to use
