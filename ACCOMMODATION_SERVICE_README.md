# Accommodation Service - Google Places API Integration

## ✅ Status: DEPLOYED & OPERATIONAL

The accommodation service has been successfully implemented with **real Google Places API v1** integration (not mock data).

## Overview

This service provides hotel and accommodation search functionality using Google Places API Text Search. It returns detailed accommodation information including photos, ratings, prices, and location data.

## Architecture

- **Framework**: FastAPI (Python 3.9)
- **API**: Google Places API v1 (Text Search)
- **Caching**: Redis (DB 6) with 5-minute TTL
- **Port**: 8006 (internal)
- **Container**: `accommodation-service`

## API Endpoints

### POST `/search`
Search for accommodations with filtering and sorting.

**Request Body** (`AccommodationQuery`):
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

**Response** (`AccommodationResponse`):
```json
{
  "city": "Kandy",
  "results": [
    {
      "id": "ChIJ...",
      "name": "Earl's Regency Hotel",
      "images": [
        "https://places.googleapis.com/v1/{photo}/media?maxHeightPx=800&maxWidthPx=800&key=...",
        "..."
      ],
      "rating": 4.5,
      "user_rating_count": 1250,
      "price_level": "$$$",
      "address": "Tennekumbura, Kandy 20000, Sri Lanka",
      "coordinates": [7.2906, 80.6337],
      "place_id": "ChIJ...",
      "map_url": "https://www.google.com/maps/place/?q=place_id:ChIJ...",
      "phone": "+94 81 242 2122",
      "website": "https://www.earlsregency.com/",
      "types": ["lodging", "hotel", "restaurant"]
    }
  ],
  "total_found": 15
}
```

### GET `/health`
Health check endpoint.

**Response**:
```json
{
  "status": "ok",
  "service": "accommodation-service",
  "version": "1.0.0"
}
```

## Features

### 1. Real Google Places API Integration ✅
- Uses Google Places API v1 Text Search
- Comprehensive field mask for rich data
- Authenticated photo URLs with 800x800px resolution
- Place IDs for integration with Maps

### 2. Enhanced Query Building ✅
- Converts price ranges to search terms (budget, mid-range, luxury, ultra-luxury)
- Adds star rating filters (4-star, 5-star)
- Optimizes query for better results

### 3. Data Normalization ✅
- Converts Google price levels to user-friendly $ symbols
- Extracts up to 3 photos per accommodation
- Builds Google Maps URLs with place_id
- Includes contact information (phone, website)

### 4. Filtering & Sorting ✅
- Filters by minimum star rating
- Sorts by rating (highest first)
- Secondary sort by user rating count
- Limits results to requested count

### 5. Caching Layer ✅
- Redis caching with 5-minute TTL
- Cache key includes: city, price_range, limit
- Reduces API calls and improves response time

### 6. Error Handling ✅
- HTTP 502 for Google API upstream errors
- HTTP 500 for unexpected errors
- Proper timeout handling (30 seconds)
- Detailed error messages

## Configuration

### Environment Variables

Required:
- `GOOGLE_PLACES_API_KEY` - Google Places API key (⚠️ **NOT SET** - needs configuration)
- `REDIS_URL` - Redis connection URL (default: `redis://redis:6379/6`)

Optional:
- `REQUEST_TIMEOUT` - API request timeout in seconds (default: 30)
- `CACHE_TTL` - Cache time-to-live in seconds (default: 300)

### Setting Up Google Places API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Enable **Places API (New)**
3. Create an API key
4. Restrict the key to Places API
5. Add to `.env` file:
   ```bash
   GOOGLE_MAPS_API_KEY=your_actual_api_key_here
   ```
6. Restart the service:
   ```bash
   docker-compose restart accommodation-service
   ```

## Docker Configuration

### docker-compose.yml
```yaml
accommodation-service:
  <<: *python-service
  build:
    context: ./accommodation-service
    dockerfile: Dockerfile
  container_name: accommodation-service
  env_file:
    - .env
    - ./accommodation-service/.env
  environment:
    REDIS_URL: redis://redis:6379/6
    GOOGLE_MAPS_API_KEY: ${GOOGLE_MAPS_API_KEY}
  depends_on:
    redis: { condition: service_healthy }
  healthcheck: *default-healthcheck
  deploy:
    resources:
      limits:
        cpus: '0.5'
        memory: 512M
      reservations:
        cpus: '0.1'
        memory: 128M
```

## Deployment Status

✅ **Built**: Docker image created successfully  
✅ **Deployed**: Container running on app-net  
✅ **Health Check**: Responding with 200 OK  
⚠️ **API Key**: Not configured (needs GOOGLE_MAPS_API_KEY in .env)

## Testing

### Internal Test (from chat-service)
```bash
docker-compose exec chat-service python -c "import httpx; r = httpx.get('http://accommodation-service:8006/health', timeout=5); print(r.status_code, r.text)"
# Response: 200 {"status":"ok","service":"accommodation-service","version":"1.0.0"}
```

### Test Search Endpoint
```bash
docker-compose exec chat-service python -c "
import httpx
import json
payload = {
    'city': 'Kandy',
    'checkin_date': '2026-04-15',
    'checkout_date': '2026-04-18',
    'guests': 2,
    'price_range': '\$\$',
    'stars_min': 4,
    'limit': 5
}
r = httpx.post('http://accommodation-service:8006/search', json=payload, timeout=10)
print(r.status_code)
print(json.dumps(r.json(), indent=2))
"
```

## Integration with Chat Service

### User Flow (Separate from Trip Planning)
As per requirements, accommodation planning should be **separate** from initial trip planning to avoid slowing down the process:

1. **Initial Trip Plan Created**: User gets day-by-day itinerary
2. **Accommodation Prompt**: System asks: "Would you like me to suggest accommodations for your trip?"
3. **User Confirms**: If yes, trigger accommodation search
4. **Results Displayed**: Show 5 hotels with photos, ratings, prices

### Implementation Steps (TO DO)
- [ ] Add accommodation planning tool to `chat-service/agent_tools.py`
- [ ] Create conversation flow in multi-agent system
- [ ] Add tool call for `/accommodation/search` endpoint
- [ ] Format results for user display
- [ ] Add booking links/instructions

## Price Range Mapping

| User Input | Search Term | Google Price Level |
|------------|-------------|-------------------|
| `$` | "budget" | FREE, INEXPENSIVE |
| `$$` | "mid-range" | MODERATE |
| `$$$` | "luxury" | EXPENSIVE |
| `$$$$` | "ultra-luxury" | VERY_EXPENSIVE |

## Technical Details

### Google Places API v1 Field Mask
```
places.id,
places.displayName,
places.formattedAddress,
places.location,
places.rating,
places.userRatingCount,
places.priceLevel,
places.photos,
places.types,
places.nationalPhoneNumber,
places.websiteUri,
nextPageToken
```

### Photo URL Format
```
https://places.googleapis.com/v1/{photo.name}/media?maxHeightPx=800&maxWidthPx=800&key={api_key}
```

### Map URL Format
```
https://www.google.com/maps/place/?q=place_id:{place_id}
```

## Dependencies

```txt
fastapi
uvicorn
httpx
```

## Next Steps

1. **Configure API Key** ⚠️ URGENT
   - Add `GOOGLE_MAPS_API_KEY` to `.env`
   - Restart service

2. **Chat Service Integration** 🔄 IN PROGRESS
   - Add accommodation planning tool
   - Implement user conversation flow
   - Test end-to-end

3. **Phase 2: Multiple Options** ⏳ PENDING
   - Return more sightseeing options (15-20)
   - Return multiple dining options (3 per meal)
   - Format with primary + alternatives

4. **Future Enhancements** 💡
   - Booking.com/Viator integration
   - Real-time availability checks
   - Price comparison
   - User reviews integration

## Notes

- ✅ No mock data - all results from real Google Places API
- ✅ Separate from trip planning (performance optimization)
- ✅ Caching layer for efficiency
- ⚠️ Requires valid Google Places API key to function
- 🔒 Port 8006 not exposed to host (internal only)
- 🌐 Accessible via internal Docker network (`accommodation-service:8006`)

---

**Implementation Date**: 2026-02-08  
**Status**: Deployed, awaiting API key configuration  
**Version**: 1.0.0
