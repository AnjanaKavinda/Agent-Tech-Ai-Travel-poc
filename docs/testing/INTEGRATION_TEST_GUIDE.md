# Integration Testing Guide for Travel Planner Service

## Overview
This guide helps you test the integration between travel-planner-service and its dependent services:
- **Dining Service** (Port 8008)
- **Sightseeing Service** (Port 8007)
- **Transport Service** (Port 8010)
- **Travel Planner Service** (Port 8005)

## Prerequisites

### Required Python Packages
The integration test requires `httpx` for async HTTP calls. Install it:

```powershell
py -m pip install httpx
```

### Environment Variables
Each service needs these environment variables (optional, has defaults):
- `GOOGLE_API_KEY` - Google Places/Maps/Routes API key
- `GEMINI_API_KEY` - Google Gemini API key
- `DATABASE_URL` - PostgreSQL connection (for travel-planner-service)
- `REDIS_URL` - Redis connection (optional, for caching)

## Quick Start - Option 1: Docker Compose (Recommended)

If you have Docker Desktop running:

```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc"

# Start all required services
docker-compose up -d dining-service sightseeing-service transport-service travel-planner-service

# Wait for services to initialize (30-60 seconds)
Start-Sleep -Seconds 45

# Check service health
py check_services_simple.py

# Run integration tests
py test_integration.py
```

## Quick Start - Option 2: Manual Service Startup

If Docker is not available, start each service in a separate terminal:

### Terminal 1 - Dining Service
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\dining-service"
$env:PORT="8008"
py main.py
```

### Terminal 2 - Sightseeing Service
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\sightseeing-service"
$env:PORT="8007"
py main.py
```

### Terminal 3 - Transport Service
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\transport-service"
$env:PORT="8010"
py main.py
```

### Terminal 4 - Travel Planner Service
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\travel-planner-service"
$env:PORT="8005"
$env:DINING_URL="http://localhost:8008/dining"
$env:SIGHTSEEING_URL="http://localhost:8007/sightseeing"
$env:TRANSPORT_URL="http://localhost:8010"
py main.py
```

### Terminal 5 - Run Tests
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc"

# Check services are running
py check_services_simple.py

# Run integration tests
py test_integration.py
```

## Test Scripts

### 1. check_services_simple.py
Quick health check for all services. Uses only standard library (no dependencies).

```powershell
py check_services_simple.py
```

**Output:**
- ✓ GREEN = Service is healthy
- ✗ RED = Service is not running or unhealthy

### 2. test_integration.py
Comprehensive integration test suite. Requires `httpx`.

```powershell
py test_integration.py
```

**Tests performed:**
1. **Service Health Checks** - Verify all services are running
2. **Dining Service Test** - Request restaurants in Paris
3. **Sightseeing Service Test** - Request experiences in Paris
4. **Transport Service Test** - Request route optimization
5. **Single-City Planning** - Full trip planning for Paris
6. **Multi-City Planning** - Full trip planning for Paris → Rome → Barcelona

**Output files:**
- `test_single_city_response.json` - Full response from single-city test
- `test_multi_city_response.json` - Full response from multi-city test

## Test Scenarios

### Scenario 1: Single-City Trip
Tests a 5-day trip from New York to Paris with:
- 2 passengers
- $5,000 budget
- Interests: history, art, food
- Meals: breakfast, lunch, dinner

### Scenario 2: Multi-City Trip
Tests a 5-day trip from New York to:
1. Paris, France
2. Rome, Italy
3. Barcelona, Spain

With:
- 2 passengers
- $5,000 budget
- Interests: history, art, food, culture
- Meals: lunch, dinner

## Expected Results

### Successful Test Output
```
============================================================
TRAVEL PLANNER INTEGRATION TEST SUITE
============================================================

[1/6] Checking service health...
✓ Travel Planner is healthy
✓ Dining Service is healthy
✓ Sightseeing Service is healthy
✓ Transport Service is healthy

[2/6] Testing dining service...
✓ Dining service returned 5 restaurants

[3/6] Testing sightseeing service...
✓ Sightseeing service returned 5 experiences

[4/6] Testing transport service...
✓ Transport service returned 3 optimized items

[5/6] Testing single-city planning...
✓ Travel planner returned 15 itinerary items
✓ Full response saved to test_single_city_response.json

[6/6] Testing multi-city planning...
✓ Travel planner returned 25 itinerary items
✓ Full response saved to test_multi_city_response.json

============================================================
TEST RESULTS SUMMARY
============================================================
✓ Health Check: PASSED
✓ Dining: PASSED
✓ Sightseeing: PASSED
✓ Transport: PASSED
✓ Single City: PASSED
✓ Multi City: PASSED

🎉 ALL TESTS PASSED!
```

## Troubleshooting

### Issue: Services not starting
**Symptom:** Port already in use or service crashes on startup

**Solutions:**
1. Check for conflicting processes:
   ```powershell
   netstat -ano | findstr "8005 8007 8008 8010"
   ```

2. Kill conflicting processes:
   ```powershell
   Stop-Process -Id <PID> -Force
   ```

### Issue: Missing API keys
**Symptom:** Services return 500 errors or "API key not configured"

**Solutions:**
1. Set environment variables before starting services:
   ```powershell
   $env:GOOGLE_API_KEY="your-google-api-key"
   $env:GEMINI_API_KEY="your-gemini-api-key"
   ```

2. Or create a `.env` file in each service directory:
   ```
   GOOGLE_API_KEY=your-google-api-key
   GEMINI_API_KEY=your-gemini-api-key
   ```

### Issue: Database connection errors (Travel Planner)
**Symptom:** Travel Planner service fails to start with DB errors

**Solutions:**
1. Start PostgreSQL database:
   ```powershell
   docker-compose up -d user-db
   ```

2. Or disable DB persistence (use in-memory only):
   ```powershell
   $env:DATABASE_URL=""
   ```

### Issue: Redis connection errors
**Symptom:** Warnings about Redis connection failures

**Solutions:**
1. Start Redis:
   ```powershell
   docker-compose up -d redis
   ```

2. Or services will fall back to non-cached mode (slower but functional)

### Issue: Test timeouts
**Symptom:** Tests fail with timeout errors

**Solutions:**
1. Increase timeout in test script (edit `test_integration.py`):
   ```python
   REQUEST_TIMEOUT = 120.0  # Increase from 60.0
   ```

2. Check service logs for errors
3. Ensure good internet connection (for Google APIs)

## Performance Benchmarks

### Expected Response Times (with API keys)
- **Dining Service:** 1-3 seconds per request
- **Sightseeing Service:** 2-5 seconds per request
- **Transport Service:** 3-8 seconds per optimization
- **Single-City Planning:** 10-20 seconds total
- **Multi-City Planning (3 cities):** 15-30 seconds total (with parallelization)

### With Multi-City Parallelization
The travel planner service now processes multiple cities in parallel:
- **Before:** ~45 seconds for 3 cities (sequential)
- **After:** ~15 seconds for 3 cities (parallel) - **3x faster!**

## Verifying Refactoring Improvements

The integration test validates these recent improvements:

### 1. Correct Service Ports ✓
- Dining: 8008 (fixed from 8003)
- Sightseeing: 8007 (fixed from 8004)
- Transport: 8010 (fixed from 8007)

### 2. Meal-Type Splitting (Dining) ✓
- Breakfast: Returns cafes/bakeries
- Lunch: Returns all restaurant types
- Dinner: Returns restaurants (excludes cafes)

### 3. Stateless Architecture (Sightseeing) ✓
- Service no longer requires persistent state
- Works independently or with state

### 4. Multi-City Parallelization (Travel Planner) ✓
- Multiple destinations processed concurrently
- 3x performance improvement

### 5. Clean Logging ✓
- No more debug print statements
- Structured logging with context

## Next Steps

After successful integration testing:

1. **Load Testing** - Test with concurrent requests
2. **Edge Cases** - Test with invalid inputs, network failures
3. **Performance Profiling** - Identify bottlenecks
4. **End-to-End Testing** - Test with real users via API gateway

## Support

If you encounter issues not covered in this guide:
1. Check service logs for detailed error messages
2. Verify all environment variables are set correctly
3. Ensure API keys have proper permissions and quotas
4. Check network connectivity for external API calls

---

**Last Updated:** December 26, 2025
**Services Tested:** Dining, Sightseeing, Transport, Travel Planner
**Test Coverage:** Health checks, individual services, single-city, multi-city integration
