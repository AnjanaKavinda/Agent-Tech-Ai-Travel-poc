# Sightseeing Service - Quick Reference Guide

## Service Information
- **Port**: 8007
- **Root Path**: /sightseeing
- **Version**: 1.2.1

---

## API Endpoints

### 1. Health Check
```
GET /health
Response: {"status": "ok"}
```

### 2. Suggest Experiences
```
POST /suggest_experiences
```

**Request**:
```json
{
  "user_id": "user_123",
  "queries": [
    "romantic activities in Venice",
    "family-friendly attractions in Rome"
  ]
}
```

**Response**:
```json
{
  "user_id": "user_123",
  "results": {
    "Gondola Ride": "Traditional Venetian boat experience",
    "St. Mark's Square": "Historic plaza with cafes",
    "Colosseum": "Ancient Roman amphitheater"
  }
}
```

### 3. Plan Experiences (Stateless Mode - Recommended)
```
POST /plan_experiences
```

**Request** (Stateless):
```json
{
  "user_id": "user_123",
  "current_experience_data": [...],  // Pass existing state
  "user_preferences": ["10-day trip to Italy", "art focus"],
  "add_countries": ["Italy"],
  "add_cities": ["Venice"],
  "remove_experiences_ids": ["exp_5"]
}
```

**Request** (Legacy Mode - Backward Compatible):
```json
{
  "user_id": "user_123",
  // No current_experience_data - uses in-memory state
  "user_preferences": ["10-day trip to Italy"],
  "add_countries": ["Italy"]
}
```

**Response**:
```json
{
  "user_id": "user_123",
  "raw_response": [...],           // Full hierarchical data with IDs
  "summarized_response": [...],    // Clean version without IDs
  "updates": {                     // What changed
    "new_countries_add": {...},
    "countries_remove": {...},
    ...
  }
}
```

### 4. Search Attractions
```
POST /search
```

**Request**:
```json
{
  "city": "Florence",
  "prefs": {
    "type": ["museum", "art_gallery"]
  },
  "limit": 15
}
```

**Response**:
```json
{
  "items": [
    {
      "id": "ChIJrTLr-GyuEmsRBfy61i59si0",
      "title": "Uffizi Gallery",
      "place_id": "ChIJrTLr-GyuEmsRBfy61i59si0",
      "lat": 43.7677,
      "lng": 11.2559,
      "map_url": "https://www.google.com/maps/place/?q=place_id:...",
      "directions_url": "https://www.google.com/maps/dir/?api=1&destination=...",
      "day": 1,
      "dwell_min": 90,
      "tags": ["sightseeing", "museum", "art_gallery", "rating:4.7"]
    }
  ]
}
```

---

## Environment Variables

### Required (No Defaults):
```bash
GOOGLE_MAPS_API_KEY=your_key_here
GEMINI_GENERATE_KEY=your_key_here
GEMINI_SUGGEST_KEY=your_key_here
```

### Optional (With Defaults):
```bash
REDIS_URL=redis://redis:6379/5     # Default: redis://redis:6379/5
REQUEST_TIMEOUT_SECS=12             # Default: 12
CACHE_TTL_SEC=300                   # Default: 300 (5 min)
PAGINATION_DELAY_SECS=1.2           # Default: 1.2
```

---

## Key Features

### ✅ Implemented
- Google Places API v1 integration
- Gemini LLM-powered experience generation
- Hierarchical data model (country → region → city → experience)
- Real-time coordinate enrichment
- Redis caching with fallback
- Stateless operation mode
- Comprehensive logging
- Backward compatibility

### 🔧 Caching Strategy
- **Key Format**: `sights:{city}:{limit}:{prefs_json}`
- **TTL**: 5 minutes (300 seconds)
- **Storage**: Redis (primary), in-memory (fallback)
- **Scope**: Shared across all service instances

### 📊 Logging Levels
- **INFO**: Normal operations, request/response summaries
- **WARNING**: Missing configuration, legacy mode usage
- **ERROR**: API failures, Redis connection issues
- **DEBUG**: Detailed request parameters (disabled in production)

---

## Common Use Cases

### Use Case 1: Create New Travel Plan
```python
import requests

response = requests.post(
    "http://localhost:8007/sightseeing/plan_experiences",
    json={
        "user_id": "user_123",
        "current_experience_data": [],  # Empty = new plan
        "user_preferences": [
            "10-day trip to Italy",
            "Focus on Renaissance art",
            "Visit Rome and Florence"
        ],
        "add_countries": ["Italy"]
    }
)

data = response.json()
# Save data["raw_response"] as user's travel plan
```

### Use Case 2: Add City to Existing Plan
```python
# Load existing plan
current_plan = get_user_plan("user_123")

response = requests.post(
    "http://localhost:8007/sightseeing/plan_experiences",
    json={
        "user_id": "user_123",
        "current_experience_data": current_plan,  # Pass existing
        "add_cities": ["Venice"]
    }
)

updated_plan = response.json()["raw_response"]
# Save updated plan
```

### Use Case 3: Search for Restaurants
```python
response = requests.post(
    "http://localhost:8007/sightseeing/search",
    json={
        "city": "Rome",
        "prefs": {
            "type": ["restaurant"],
            "keyword": "vegetarian Italian"
        },
        "limit": 10
    }
)

restaurants = response.json()["items"]
```

---

## Error Handling

### Common Errors

**400 - Bad Request**:
```json
{"error": "missing_city"}
```
**Solution**: Provide `city` parameter in /search request

**500 - Configuration Error**:
```json
{"error": "missing_google_maps_api_key"}
```
**Solution**: Set `GOOGLE_MAPS_API_KEY` environment variable

**502 - Upstream Failure**:
```json
{
  "error": "places_upstream_failed",
  "upstream_status": 429,
  "detail": "Rate limit exceeded"
}
```
**Solution**: Wait and retry, or check API quota

**500 - Prompt Missing**:
```json
{
  "error": "prompt_missing",
  "file": "/app/prompts/structured_gen.txt"
}
```
**Solution**: Ensure `prompts/` directory exists with required files

---

## Performance Tips

### 1. Use Caching Effectively
- Repeated searches for same city use cache (5-min TTL)
- Cache keys include preferences - vary params = new cache entry
- Monitor cache hit rate in logs

### 2. Batch Operations
- Add multiple cities in single request instead of multiple calls
- Use `add_cities: ["Rome", "Florence", "Venice"]`

### 3. Optimize Preferences
- Be specific with search preferences to reduce result processing
- Use `limit` parameter to control result size

### 4. Monitor Logs
- Watch for "Cache HIT" vs "Cache MISS" patterns
- Track coordinate enrichment success rates
- Monitor Google Places API call frequency

---

## Troubleshooting

### Issue: Service Won't Start
**Check**:
1. Port 8007 available?
2. Prompt files exist in `prompts/` directory?
3. Environment variables set?

### Issue: No Search Results
**Check**:
1. Google Maps API key valid?
2. City name spelled correctly?
3. Check logs for API errors

### Issue: Slow Response Times
**Check**:
1. Redis connection working? (check logs)
2. Google Places API latency? (check logs)
3. Too many fixed-location experiences requiring coord enrichment?

### Issue: State Not Persisting
**Solution**: 
- Use stateless mode by passing `current_experience_data`
- Have Travel Planner manage state in database
- Don't rely on service in-memory state

---

## Migration from Legacy to Stateless Mode

### Step 1: Update Travel Planner
```python
# Add state management
def get_user_experience_data(user_id: str):
    # Load from database
    return db.query(UserExperiences).filter_by(user_id=user_id).first()

def save_user_experience_data(user_id: str, data: dict):
    # Save to database
    db.merge(UserExperiences(user_id=user_id, data=data))
```

### Step 2: Update API Calls
```python
# Before (Legacy):
response = requests.post(url, json={"user_id": uid, ...})

# After (Stateless):
current_state = get_user_experience_data(uid)
response = requests.post(url, json={
    "user_id": uid,
    "current_experience_data": current_state,
    ...
})
save_user_experience_data(uid, response.json()["raw_response"])
```

### Step 3: Monitor Logs
- Watch for "Using provided experience data (stateless mode)" messages
- Confirm no "falling back to in-memory state" warnings

---

## Redis Integration

### Check Redis Connection:
```bash
docker exec -it <redis-container> redis-cli

# Test connection
127.0.0.1:6379> PING
PONG

# Check keys
127.0.0.1:6379> KEYS sights:*
1) "sights:Rome:15:{...}"
2) "sights:Florence:10:{...}"

# Check TTL
127.0.0.1:6379> TTL sights:Rome:15:{...}
(integer) 243  # seconds remaining

# Get cached value
127.0.0.1:6379> GET sights:Rome:15:{...}
```

### Monitor Cache Performance:
```bash
# Watch logs for cache metrics
docker-compose logs -f sightseeing-service | grep -E "Cache (HIT|MISS)"
```

---

## Health Check

### Docker Compose Health Check:
```yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:8007/health"]
  interval: 30s
  timeout: 10s
  retries: 3
```

### Manual Health Check:
```bash
curl http://localhost:8007/health
# Expected: {"status":"ok"}
```

---

## Support

### Log Locations:
- Docker: `docker-compose logs sightseeing-service`
- File: Check service container logs
- Level: INFO (default), DEBUG (development)

### Key Metrics to Monitor:
- Request count per endpoint
- Cache hit rate
- Google Places API call frequency
- Coordinate enrichment success rate
- Average response time
- Error rate by type

---

## Quick Commands

```bash
# Start service
docker-compose up -d sightseeing-service

# View logs
docker-compose logs -f sightseeing-service

# Restart service
docker-compose restart sightseeing-service

# Check health
curl http://localhost:8007/health

# Test search endpoint
curl -X POST http://localhost:8007/sightseeing/search \
  -H "Content-Type: application/json" \
  -d '{"city":"Rome","limit":5}'

# Check Redis
docker exec -it <redis-container> redis-cli KEYS sights:*

# Monitor cache
docker-compose logs -f sightseeing-service | grep Cache
```

---

**Last Updated**: December 26, 2025  
**Version**: 1.2.1  
**Status**: Production Ready ✅
