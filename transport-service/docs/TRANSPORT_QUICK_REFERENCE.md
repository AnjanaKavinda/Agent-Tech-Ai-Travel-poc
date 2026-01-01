# Transport Service - Quick Reference

## 🎯 Purpose
Multi-city itinerary orchestration service with LLM-powered day-by-day planning and route optimization.

## 📍 Service Details
- **Port:** 8010
- **Endpoints:** 4 (2 operational, 2 with issues)
- **Technology:** FastAPI + Gemini AI + Google Grounded Search

## ✅ What's Working
```
✓ Service running on port 8010
✓ Health check (/health)
✓ Readiness check (/readyz)
✓ API accepting requests
✓ State management functional
✓ Route optimization logic present
```

## ❌ What's Not Working
```
✗ LLM integration (502 Bad Gateway)
✗ Itinerary generation failing
✗ "downstream_error: could not generate high-level itinerary"
```

## 🔧 Quick Diagnosis

### Check Service Status
```powershell
# Test health
curl http://localhost:8010/health

# Test readiness
curl http://localhost:8010/readyz
```

### Test Script
```powershell
python test_transport_service.py
```

### Check Logs
```powershell
# If running with docker-compose
docker-compose logs transport-service

# Look for these errors:
# - "could not generate high-level itinerary"
# - API key errors
# - Timeout errors
# - Gemini API errors
```

## 🚨 Root Cause Analysis

### LLM Integration Issue
**Error:** `502 Bad Gateway - downstream_error: could not generate high-level itinerary`

**Likely Causes:**
1. Missing/invalid `GEMINI_API_KEY` in `.env`
2. Google Search API not configured
3. API quota exceeded
4. Network timeout
5. LLM prompt/schema issues

**Quick Fix:**
```bash
# 1. Check .env file exists
ls .env

# 2. Verify GEMINI_API_KEY is set
cat .env | grep GEMINI_API_KEY

# 3. Test Gemini API separately
python -c "import os; from dotenv import load_dotenv; load_dotenv(); print(os.getenv('GEMINI_API_KEY'))"

# 4. If missing, add to .env
echo "GEMINI_API_KEY=your_actual_key_here" >> .env

# 5. Restart service
docker-compose restart transport-service
```

## 📊 Service Comparison

| Feature | Status | vs Dining | vs Sightseeing |
|---------|--------|-----------|----------------|
| Health checks | ✅ Working | Same | Same |
| Duration filtering | ❌ Missing | ✅ Has | ✅ Has |
| Parallel processing | ❌ Missing | ✅ Has | ✅ Has |
| Caching | ❌ Missing | ✅ Redis | ✅ Redis |
| LLM integration | ⚠️ Failing | N/A | ✅ Working |
| Route optimization | ⚠️ Basic | N/A | N/A |

## 🎯 Optimization Needed

### Priority 1: Fix LLM (CRITICAL)
- Debug Gemini API connection
- Add error logging
- Implement fallback mechanism

### Priority 2: Add Duration Filtering
- Filter experiences by trip length
- Similar to dining/sightseeing services
- Estimated time: 2-3 hours

### Priority 3: Add Parallel Processing
- Use `asyncio.gather()` for multi-city
- 2-4x speedup expected
- Estimated time: 3-4 hours

### Priority 4: Add Caching
- Redis cache for itineraries
- 90%+ response time improvement
- Estimated time: 2-3 hours

## 📝 API Examples

### Working Endpoint
```python
import requests

# Health check
response = requests.get("http://localhost:8010/health")
print(response.json())
# Output: {"status": "ok"}
```

### Failing Endpoint (Current Issue)
```python
import requests

payload = {
    "user_id": "test_user",
    "city": "Paris",
    "origin": "London",
    "candidates": {
        "sightseeing": [...],
        "dining": [...],
        "transport": [...]
    }
}

response = requests.post(
    "http://localhost:8010/plan_from_candidates",
    json=payload
)
# Currently returns: 502 Bad Gateway
```

## 🔍 Testing Matrix

| Test | Status | Command |
|------|--------|---------|
| Health check | ✅ Pass | `curl http://localhost:8010/health` |
| Readiness | ✅ Pass | `curl http://localhost:8010/readyz` |
| Multi-city itinerary | ❌ Fail | `python test_transport_service.py` |
| Single-city itinerary | ❌ Fail | `python test_transport_service.py` |

**Pass Rate:** 2/4 (50%)

## 📈 Optimization Roadmap

```
Current State          After Fix           After Optimization
─────────────         ─────────────       ───────────────────
✅ Health checks   →  ✅ Health checks  → ✅ Health checks
✅ State mgmt      →  ✅ State mgmt     → ✅ State mgmt + Cache
⚠️ LLM (failing)   →  ✅ LLM working    → ✅ LLM working
❌ Duration filter →  ❌ Duration filter → ✅ Duration filter
❌ Parallel        →  ❌ Parallel       → ✅ Parallel processing
❌ Caching         →  ❌ Caching        → ✅ Redis caching
⚠️ Route optim     →  ⚠️ Route optim    → ✅ Enhanced routing

Pass Rate: 50%     →  75%               → 100%
Performance: Slow  →  Moderate          → Fast (3-4x)
```

## 🚀 Quick Actions

### Immediate (Today)
1. ✅ Document current state (DONE)
2. ⏳ Debug LLM integration
3. ⏳ Add error logging
4. ⏳ Test Gemini API separately

### Short-term (This Week)
1. Fix LLM issues
2. Add duration-based filtering
3. Implement parallel processing
4. Add comprehensive tests

### Medium-term (Next Week)
1. Add Redis caching
2. Enhance route optimization
3. Integration testing
4. Performance benchmarking

## 💡 Key Insights

1. **Service is running** - Infrastructure is healthy
2. **LLM is the blocker** - Everything else depends on this working
3. **Missing optimizations** - Dining/sightseeing have features this service needs
4. **Clear path forward** - Fix LLM → Add optimizations → Test

## 📞 Related Documentation
- Full analysis: `TRANSPORT_SERVICE_ANALYSIS.md`
- Test script: `test_transport_service.py`
- Service code: `transport-service/main.py`
- Schema definitions: `transport-service/utilit_system_instructions_schemas.py`

---

**Status:** ⚠️ Service operational but LLM integration failing  
**Priority:** 🔴 HIGH - Core functionality blocked  
**Next Step:** Debug Gemini API connection and configuration
