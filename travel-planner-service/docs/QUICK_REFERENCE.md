# Travel Planner Service - Quick Reference

## 🚀 Quick Start

### Single City Trip
```bash
curl -X POST http://localhost:8005/plan_experience \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "origin": "New York, NY",
    "destination": "Paris",
    "depart_date": "2024-06-01",
    "return_date": "2024-06-05",
    "pax": 2,
    "budget": 3000.0,
    "prefs": {
      "interests": ["art", "food", "history"],
      "pace": "moderate"
    }
  }'
```

### Multi-City Trip (Parallel Processing)
```bash
curl -X POST http://localhost:8005/plan_experience \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "origin": "San Francisco, CA",
    "destination": ["Paris", "Rome", "Barcelona"],
    "depart_date": "2024-06-01",
    "return_date": "2024-06-15",
    "pax": 2,
    "budget": 8000.0,
    "prefs": {
      "interests": ["art", "food", "architecture"],
      "pace": "relaxed"
    }
  }'
```

---

## 📋 API Endpoints

### Active Endpoints

#### `POST /plan_experience`
**Purpose:** Generate complete day-wise itinerary for single or multi-city trips  
**Status:** ✅ Active (v1.3.0)  
**Performance:** 3x faster for multi-city (parallel processing)

**Request Schema:**
```json
{
  "user_id": "string (required)",
  "origin": "string (optional)",
  "destination": "string | string[] (required)",
  "depart_date": "date (required, YYYY-MM-DD)",
  "return_date": "date (required, YYYY-MM-DD)",
  "pax": "integer (1-50, default: 1)",
  "budget": "float (≥0, optional)",
  "prefs": {
    "interests": ["string"],
    "pace": "relaxed | moderate | fast",
    "dietary": ["vegetarian", "vegan", "halal", ...]
  }
}
```

**Response Schema:**
```json
{
  "itinerary": [
    {
      "day": 1,
      "start_time": "09:00",
      "end_time": "12:00",
      "title": "Activity Name",
      "location": "City Name",
      "tags": ["category1", "category2"],
      "meta": {
        "address": "Full Address",
        "rating": 4.5,
        "price_level": 2,
        "coordinates": {"lat": 48.8584, "lng": 2.2945}
      }
    }
  ],
  "errors": {}
}
```

---

#### `GET /health`
**Purpose:** Health check endpoint  
**Response:** `{"status": "ok"}`

---

### Deprecated Endpoints

#### `POST /manage_day_wise_itinerary` ❌
**Status:** 410 Gone (deprecated since v1.3.0)  
**Migration:** Use `/plan_experience` instead  
**Reason:** Replaced by faster, multi-city-aware endpoint

---

## ⚙️ Configuration

### Required Environment Variables
```bash
# PostgreSQL (itinerary persistence)
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/travel_planner

# Service URLs
SIGHTSEEING_URL=http://localhost:8007/sightseeing
DINING_URL=http://localhost:8008/dining
TRANSPORT_URL=http://localhost:8010
```

### Optional Environment Variables
```bash
# Redis (caching, highly recommended)
REDIS_URL=redis://localhost:6379/0

# Performance tuning
RESULT_LIMIT=12  # Candidates per city (default: 12)
MAX_PARALLEL_CALLS=4  # Max concurrent API calls (default: 4)
PER_CALL_TIMEOUT_SECS=10.0  # Timeout per call (default: 10.0)

# Security
SERVICE_TOKEN=your_internal_token  # Inter-service auth
```

---

## 🔍 Common Usage Patterns

### Pattern 1: Weekend Getaway (Single City)
```python
import requests

response = requests.post(
    "http://localhost:8005/plan_experience",
    json={
        "user_id": "user456",
        "destination": "London",
        "depart_date": "2024-07-20",
        "return_date": "2024-07-22",
        "pax": 2,
        "prefs": {
            "interests": ["museums", "theater", "food"],
            "pace": "moderate"
        }
    }
)

itinerary = response.json()["itinerary"]
for item in itinerary:
    print(f"Day {item['day']}: {item['title']} at {item['start_time']}")
```

### Pattern 2: Europe Tour (Multi-City)
```python
response = requests.post(
    "http://localhost:8005/plan_experience",
    json={
        "user_id": "user789",
        "origin": "Chicago, IL",
        "destination": ["Amsterdam", "Berlin", "Prague", "Vienna"],
        "depart_date": "2024-09-01",
        "return_date": "2024-09-14",
        "pax": 4,
        "budget": 12000.0,
        "prefs": {
            "interests": ["history", "art", "nightlife"],
            "pace": "fast"
        }
    }
)

# Multi-city processed in parallel (3-5x faster than sequential)
```

### Pattern 3: With Idempotency Key (Retry Safety)
```python
import uuid

idempotency_key = str(uuid.uuid4())

response = requests.post(
    "http://localhost:8005/plan_experience",
    headers={"Idempotency-Key": idempotency_key},
    json={
        "user_id": "user101",
        "destination": "Tokyo",
        "depart_date": "2024-10-15",
        "return_date": "2024-10-20",
        "pax": 1
    }
)

# Safe to retry with same key if request fails
```

---

## 🛠️ Troubleshooting

### Issue: Slow Response Times
**Symptoms:** Requests taking >30 seconds  
**Possible Causes:**
1. Redis not configured (no caching)
2. Downstream services slow
3. Too many cities in multi-city request

**Solutions:**
```bash
# 1. Enable Redis caching
export REDIS_URL=redis://localhost:6379/0

# 2. Check downstream service health
curl http://localhost:8007/health  # Sightseeing
curl http://localhost:8008/health  # Dining
curl http://localhost:8010/health  # Transport

# 3. Reduce MAX_PARALLEL_CALLS for slower systems
export MAX_PARALLEL_CALLS=2
```

---

### Issue: Empty Itinerary
**Symptoms:** `{"itinerary": [], "errors": {...}}`  
**Possible Causes:**
1. No results from sightseeing/dining services
2. Budget too low
3. Invalid destination

**Solutions:**
```bash
# 1. Check logs for service errors
docker-compose logs travel-planner-service

# 2. Test downstream services directly
curl -X POST http://localhost:8007/sightseeing/search \
  -H "Content-Type: application/json" \
  -d '{"city": "Paris", "prefs": {}, "limit": 12}'

# 3. Increase budget or remove budget constraint
# "budget": null  # No budget limit
```

---

### Issue: Redis Connection Errors
**Symptoms:** Logs show "redis connection failed"  
**Impact:** Service still works but caching disabled (slower)

**Solutions:**
```bash
# 1. Start Redis
docker-compose up -d redis

# 2. Verify Redis is running
redis-cli ping  # Should return "PONG"

# 3. Check connection string
echo $REDIS_URL  # Should match your Redis instance
```

---

### Issue: Validation Errors
**Symptoms:** `422 Unprocessable Entity`  
**Common Mistakes:**

```python
# ❌ WRONG
{
  "pax": 0,  # Must be 1-50
  "budget": -100,  # Must be ≥0
  "return_date": "2024-06-01",
  "depart_date": "2024-06-10"  # return_date < depart_date
}

# ✅ CORRECT
{
  "pax": 2,
  "budget": 5000.0,
  "depart_date": "2024-06-01",
  "return_date": "2024-06-10"
}
```

---

## 📊 Monitoring

### Key Metrics to Watch

```bash
# Response time (should be <10s for multi-city)
grep "plan_experience complete" logs | grep "elapsed_ms"

# Cache hit rate (higher = better performance)
grep "fanout cache hit" logs | wc -l

# Redis health checks (should pass every 60s)
grep "Redis health check passed" logs

# Error rate (should be <1%)
grep "ERROR" logs | wc -l
```

### Health Check Script
```bash
#!/bin/bash
# check_planner_health.sh

HEALTH=$(curl -s http://localhost:8005/health)
if [[ "$HEALTH" == *"ok"* ]]; then
    echo "✅ Travel Planner Service: Healthy"
else
    echo "❌ Travel Planner Service: Down"
    exit 1
fi

# Check dependencies
curl -sf http://localhost:8007/health > /dev/null && echo "✅ Sightseeing: Healthy" || echo "❌ Sightseeing: Down"
curl -sf http://localhost:8008/health > /dev/null && echo "✅ Dining: Healthy" || echo "❌ Dining: Down"
curl -sf http://localhost:8010/health > /dev/null && echo "✅ Transport: Healthy" || echo "❌ Transport: Down"
redis-cli ping > /dev/null 2>&1 && echo "✅ Redis: Healthy" || echo "⚠️ Redis: Down (caching disabled)"
```

---

## 🔐 Security Notes

### Inter-Service Authentication
```bash
# Set service token (should be same across all services)
export SERVICE_TOKEN=your_secure_token_here

# Services will include this in requests:
# Header: X-Service-Auth: your_secure_token_here
```

### Rate Limiting (Recommended)
```python
# Use API gateway (NGINX) for rate limiting
# Example: 100 requests per minute per user_id

# Or implement in-app rate limiting:
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.post("/plan_experience")
@limiter.limit("10/minute")
async def plan_experience(request: Request, req: PlannerRequest):
    ...
```

---

## 📈 Performance Tips

### 1. Enable Redis Caching
**Impact:** 10x faster for repeated requests
```bash
export REDIS_URL=redis://localhost:6379/0
```

### 2. Use Idempotency Keys
**Impact:** Safe retries without duplicate processing
```python
headers = {"Idempotency-Key": str(uuid.uuid4())}
```

### 3. Optimize Preferences
**Impact:** Faster candidate filtering
```python
# ✅ GOOD: Specific interests
"prefs": {"interests": ["art", "food"]}

# ❌ BAD: Too broad
"prefs": {"interests": ["everything"]}
```

### 4. Batch Multi-City Requests
**Impact:** 3x faster than separate single-city requests
```python
# ✅ GOOD: One multi-city request
"destination": ["Paris", "Rome", "Barcelona"]

# ❌ BAD: Three separate requests
# Request 1: "destination": "Paris"
# Request 2: "destination": "Rome"
# Request 3: "destination": "Barcelona"
```

---

## 📚 Additional Resources

- [Full Refactoring Summary](./REFACTORING_SUMMARY.md) - Detailed technical changes
- [Architecture Overview](../docs/architecture.md) - System design
- [API Changelog](./CHANGELOG.md) - Version history
- [Contributing Guide](../CONTRIBUTING.md) - Development guidelines

---

## 🆘 Support

**Logs:**
```bash
docker-compose logs -f travel-planner-service
```

**Interactive Testing:**
```bash
# Start service
docker-compose up travel-planner-service

# In another terminal, test endpoints
curl http://localhost:8005/health
```

**Common Commands:**
```bash
# Restart service
docker-compose restart travel-planner-service

# View recent errors
docker-compose logs travel-planner-service | grep ERROR | tail -20

# Check Redis status
docker-compose exec redis redis-cli ping
```

---

**Last Updated:** 2024  
**Version:** 1.3.0  
**Need Help?** Check [REFACTORING_SUMMARY.md](./REFACTORING_SUMMARY.md) or contact the team.
