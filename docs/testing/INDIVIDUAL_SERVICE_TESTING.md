# Individual Service Testing Guide

## Overview
Before running full integration tests, test each service individually to identify and fix issues.

## Quick Start

### Step 1: Start Services (One at a Time)

Open **4 separate PowerShell terminals** and start each service:

#### Terminal 1 - Dining Service
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\dining-service"
py main.py
```

**Expected output:**
```
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8008
```

#### Terminal 2 - Sightseeing Service
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\sightseeing-service"
py main.py
```

**Expected output:**
```
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8007
```

#### Terminal 3 - Transport Service
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\transport-service"
py main.py
```

**Expected output:**
```
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8010
```

#### Terminal 4 - Travel Planner Service (No Database)
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\travel-planner-service"
$env:DATABASE_URL="disabled"
py main.py
```

**Expected output:**
```
INFO:     planner startup
WARNING:  Database disabled. Service will run without persistence.
INFO:     Database disabled, skipping schema creation
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8005
```

### Step 2: Run Individual Tests

In a **5th terminal**, run the test script:

```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc"
py test_individual_services.py
```

The script will test each service one by one and pause between tests.

## What Gets Tested

### 1. Dining Service (Port 8008)
- ✓ Health endpoint (`/health`)
- ✓ Restaurant recommendations (`/dining`)
- ✓ Meal-type handling
- ✓ Response format

**Sample Request:**
```json
{
  "user_id": "test_user",
  "city": "Paris",
  "meal_type": "lunch",
  "limit": 3
}
```

### 2. Sightseeing Service (Port 8007)
- ✓ Health endpoint (`/health`)
- ✓ Experience recommendations (`/sightseeing`)
- ✓ Interest matching
- ✓ Response format

**Sample Request:**
```json
{
  "user_id": "test_user",
  "city": "Paris",
  "interests": ["history", "art"],
  "limit": 3
}
```

### 3. Transport Service (Port 8010)
- ✓ Health endpoint (`/health`)
- ✓ Route optimization (`/optimize`)
- ✓ Itinerary generation
- ✓ Response format

**Sample Request:**
```json
{
  "user_id": "test_user",
  "origin": "Paris",
  "day_candidates": {
    "1": [
      {
        "name": "Eiffel Tower",
        "address": "Champ de Mars, Paris",
        "tags": ["landmark"]
      }
    ]
  }
}
```

### 4. Travel Planner Service (Port 8005)
- ✓ Health endpoint (`/health`)
- ✓ Ready endpoint (`/ready`)
- ✓ Trip planning (`/plan_experience`)
- ✓ Service integration
- ✓ Response format

**Sample Request:**
```json
{
  "user_id": "test_user",
  "origin": "New York",
  "destination": "Paris",
  "depart_date": "2025-01-25",
  "return_date": "2025-01-28",
  "pax": 2,
  "budget": 5000,
  "prefs": {
    "interests": ["history"],
    "meal_types": ["lunch"]
  }
}
```

## Common Issues and Solutions

### Issue 1: Service Won't Start
**Symptom:** Port already in use error

**Solution:**
```powershell
# Find process using the port
netstat -ano | findstr "8008"  # Replace with your port

# Kill the process
Stop-Process -Id <PID> -Force
```

### Issue 2: Import Errors
**Symptom:** `ModuleNotFoundError: No module named 'fastapi'`

**Solution:**
```powershell
# Install dependencies for each service
cd dining-service
py -m pip install -r requirements.txt

cd ../sightseeing-service
py -m pip install -r requirements.txt

cd ../transport-service
py -m pip install -r requirements.txt

cd ../travel-planner-service
py -m pip install -r requirements.txt
```

### Issue 3: API Key Warnings
**Symptom:** `WARNING: GOOGLE_API_KEY not set`

**Solution:**
Set environment variables before starting services:

```powershell
$env:GOOGLE_API_KEY="your-google-api-key-here"
$env:GEMINI_API_KEY="your-gemini-api-key-here"
```

Or create a `.env` file in each service directory:
```
GOOGLE_API_KEY=your-key-here
GEMINI_API_KEY=your-key-here
```

### Issue 4: Service Returns Empty Results
**Symptom:** Service responds but returns no data

**Possible causes:**
1. Missing API keys (will use fallback/mock data)
2. Invalid city name
3. External API quota exceeded
4. Network connectivity issues

**Solution:**
- Check service logs for error messages
- Verify API keys are valid and have quota
- Test with different city names

### Issue 5: Travel Planner Fails
**Symptom:** Travel Planner service returns errors

**Common causes:**
1. Dependent services not running (dining, sightseeing, transport)
2. Incorrect service URLs
3. Timeout issues

**Solution:**
1. Verify all 3 dependent services are running
2. Check logs for connection errors
3. Increase timeout if needed

## Expected Test Results

### All Services Passing:
```
======================================================================
                        TEST RESULTS SUMMARY
======================================================================

✓ Dining: PASSED
✓ Sightseeing: PASSED
✓ Transport: PASSED
✓ Travel Planner: PASSED

🎉 ALL SERVICES PASSED INDIVIDUAL TESTS!

You can now run full integration tests:
  py test_integration.py
```

### If a Service Fails:
```
✗ Dining: FAILED

Check the service logs and fix the issues before proceeding.
```

## Debugging Tips

### 1. Check Service Logs
Watch the terminal where the service is running for error messages.

### 2. Test Health Endpoint Manually
```powershell
# Using curl (if available)
curl http://localhost:8008/health

# Or using PowerShell
Invoke-WebRequest -Uri http://localhost:8008/health
```

### 3. Test API Endpoint Manually
```powershell
$body = @{
    user_id = "test"
    city = "Paris"
    meal_type = "lunch"
    limit = 3
} | ConvertTo-Json

Invoke-WebRequest -Uri http://localhost:8008/dining `
    -Method POST `
    -Body $body `
    -ContentType "application/json" `
    -Headers @{"x-service-token"="internal"}
```

### 4. Check Port Availability
```powershell
Test-NetConnection -ComputerName localhost -Port 8008
```

## Next Steps

Once all individual service tests pass:

1. **Run Integration Tests:**
   ```powershell
   py test_integration.py
   ```

2. **Run Full Test Suite:**
   ```powershell
   py run_integration_test.py
   ```

3. **Check Output Files:**
   - `test_single_city_response.json`
   - `test_multi_city_response.json`

## Performance Notes

**Expected response times (with API keys):**
- Dining service: 1-3 seconds
- Sightseeing service: 2-5 seconds
- Transport service: 3-8 seconds
- Travel Planner (3-day trip): 10-20 seconds

**Without API keys:**
Services will be faster but return limited/mock data.

## Summary

✅ **Test each service individually** → Find issues early
✅ **Fix issues one by one** → Easier debugging
✅ **Verify all services work** → Then run integration tests
✅ **Check logs carefully** → Understand errors

---

**Ready to test?**

1. Start all 4 services (4 terminals)
2. Run `py test_individual_services.py`
3. Fix any failing services
4. Proceed to integration testing

Good luck! 🚀
