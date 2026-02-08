# 🎯 Quick Reference: Accommodation Feature

## Status: ✅ 95% Complete - Deployed, Awaiting API Key

---

## 📦 What's Deployed

| Component | Status | Port | Details |
|-----------|--------|------|---------|
| **accommodation-service** | ✅ Running | 8006 | Google Places API integration |
| **chat-service** | ✅ Running | 8000 | Tool integrated, ready to use |

---

## 🔧 Quick Setup

### 1. Configure API Key
```bash
# Edit .env file
nano .env

# Add this line (uncomment if exists):
GOOGLE_MAPS_API_KEY=your_actual_google_places_api_key_here

# Save and exit
```

### 2. Restart Services
```bash
docker-compose restart accommodation-service chat-service
```

### 3. Verify
```bash
# Check health
docker-compose exec chat-service curl http://accommodation-service:8006/health

# Expected: {"status":"ok","service":"accommodation-service","version":"1.0.0"}
```

---

## 💬 User Conversations

### Scenario 1: After Trip Planning
```
User: "Plan a 3-day trip to Sri Lanka"
AI:   [Creates trip plan]
AI:   "Would you like me to suggest accommodations for your trip? 🏨"
User: "Yes, mid-range hotels"
AI:   [Shows hotels in Kandy, Ella, Colombo]
```

### Scenario 2: Direct Request
```
User: "Find hotels in Kandy"
AI:   [Shows 5 hotels with ratings, prices, photos]
```

### Scenario 3: With Preferences
```
User: "Luxury 5-star hotels in Colombo"
AI:   [Shows premium hotels, $$$$ price range]
```

---

## 🛠️ Testing Commands

### Test Accommodation Service Directly
```bash
docker-compose exec chat-service python -c "
import httpx
import json

response = httpx.post(
    'http://accommodation-service:8006/search',
    json={
        'city': 'Kandy',
        'price_range': '\$\$',
        'stars_min': 4,
        'limit': 5
    },
    timeout=10
)

print(f'Status: {response.status_code}')
print(json.dumps(response.json(), indent=2))
"
```

### Test Chat Agent Tool
```bash
# Via API (if gateway is exposed on port 8080)
curl -X POST http://localhost:8080/chat/sessions \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test-user-123"}'

# Note the session_id from response, then:
curl -X POST http://localhost:8080/chat/sessions/{session_id}/messages \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Find me hotels in Kandy",
    "user_id": "test-user-123"
  }'
```

---

## 📊 Key Endpoints

### Accommodation Service
- **POST** `/search` - Search accommodations
- **GET** `/health` - Health check

### Request Format
```json
{
  "city": "Kandy",
  "checkin_date": "2026-04-15",
  "checkout_date": "2026-04-18",
  "guests": 2,
  "price_range": "$$",
  "stars_min": 4,
  "limit": 5
}
```

### Response Format
```json
{
  "city": "Kandy",
  "results": [
    {
      "name": "Earl's Regency Hotel",
      "images": ["url1", "url2", "url3"],
      "rating": 4.5,
      "user_rating_count": 1250,
      "price_level": "$$$",
      "address": "Tennekumbura, Kandy",
      "map_url": "https://www.google.com/maps/...",
      "phone": "+94 81 242 2122",
      "website": "https://www.earlsregency.com/"
    }
  ],
  "total_found": 15
}
```

---

## 🐛 Troubleshooting

### Service Shows (unhealthy)
**Cause**: Google Places API key not configured or invalid  
**Fix**: Add valid API key to `.env`, restart services

### "Connection failed" Error
**Cause**: Accommodation service not running  
**Check**: `docker-compose ps accommodation-service`  
**Fix**: `docker-compose up -d accommodation-service`

### Empty Results
**Cause**: No hotels found matching criteria  
**Try**: 
- Use more common city names
- Relax filters (remove price_range or stars_min)
- Check if API key has Places API enabled

### API Key Error
**Message**: "The accommodation service is not fully configured yet"  
**Fix**: 
1. Get API key from Google Cloud Console
2. Enable "Places API (New)"
3. Add to `.env`: `GOOGLE_MAPS_API_KEY=AIza...`
4. Restart: `docker-compose restart accommodation-service`

---

## 📚 Documentation

| File | Purpose |
|------|---------|
| `ACCOMMODATION_SERVICE_README.md` | Service API documentation |
| `CHAT_ACCOMMODATION_INTEGRATION.md` | Chat integration guide |
| `PHASE_2_4_STATUS.md` | Overall progress tracking |
| `ACCOMMODATION_INTEGRATION_SUMMARY.md` | Complete implementation details |
| `QUICK_REFERENCE.md` | This file |

---

## ⚙️ Environment Variables

```bash
# Required
GOOGLE_MAPS_API_KEY=your_api_key_here

# Optional (has defaults)
ACCOMMODATION_SERVICE_URL=http://accommodation-service:8006
REQUEST_TIMEOUT=30
CACHE_TTL=300
```

---

## 🎯 Quick Wins

### Get API Key (5 minutes)
1. Go to https://console.cloud.google.com/
2. Create or select a project
3. Enable "Places API (New)"
4. Create API key
5. Copy key to `.env`

### Test End-to-End (2 minutes)
1. Start chat via UI or API
2. Say: "Find hotels in Kandy"
3. Verify response has hotels with ratings

### Verify Caching (1 minute)
```bash
# First request (slow)
time docker-compose exec chat-service python -c "..."

# Second request (fast, from cache)
time docker-compose exec chat-service python -c "..."
```

---

## 🚀 Next Steps

1. ⚠️ **Configure API key** (REQUIRED)
2. 🧪 **Test conversation flow**
3. 📊 **Monitor usage logs**
4. 🎨 **Collect user feedback**
5. 🔄 **Proceed to Phase 2** (Multiple Options)

---

## 📞 Support

**Implementation Date**: 2026-02-08  
**Version**: 1.0.0  
**Status**: Production-ready (pending API key)

**Documentation Files**:
- See `ACCOMMODATION_SERVICE_README.md` for API details
- See `CHAT_ACCOMMODATION_INTEGRATION.md` for integration examples
- See `PHASE_2_4_STATUS.md` for overall progress

---

**TL;DR**: Add `GOOGLE_MAPS_API_KEY` to `.env`, restart services, test "Find hotels in Kandy" ✨
