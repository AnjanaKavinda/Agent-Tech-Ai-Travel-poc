# Service Startup and Testing Guide

## 🚨 Issues Fixed

1. ✅ **Transport URL corrected** in `.env`: `http://localhost:8010`
2. ✅ **Redis URL corrected** in `.env`: `redis://localhost:6379/1`
3. ⚠️ **Sightseeing service** needs to be started

---

## 🚀 Quick Start: All Services

Run these commands in separate PowerShell windows:

### 1. Start Sightseeing Service
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\sightseeing-service"
& "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe" main.py
```
**Expected:** `Uvicorn running on http://0.0.0.0:8004`

### 2. Start Dining Service (if not running)
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\dining-service"
& "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe" main.py
```
**Expected:** `Uvicorn running on http://0.0.0.0:8003`

### 3. Start Transport Service (if not running)
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\transport-service"
& "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe" main.py
```
**Expected:** `Uvicorn running on http://0.0.0.0:8010`

### 4. Restart Travel Planner Service
```powershell
# Stop current process (Ctrl+C in the terminal running it)
# Then start fresh:
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\travel-planner-service"
& "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe" main.py
```
**Expected:** `Uvicorn running on http://0.0.0.0:8005`

---

## ✅ Verify Services

```powershell
# Check all service health endpoints
curl http://localhost:8003/health  # Dining
curl http://localhost:8004/health  # Sightseeing
curl http://localhost:8005/health  # Travel Planner
curl http://localhost:8010/health  # Transport
```

**Expected:** All should return `{"status":"ok"}` or similar

---

## 🧪 Test Multi-City Request

Once all services are running, use this payload in Swagger (`http://localhost:8005/docs`):

### Endpoint: `POST /plan_experience`

```json
{
  "user_id": "test_user_123",
  "destination": ["Paris", "London", "Rome"],
  "depart_date": "2026-02-01",
  "return_date": "2026-02-11",
  "pax": 2,
  "budget": 5000,
  "prefs": {
    "interests": ["culture", "food", "history"],
    "diet": ["vegetarian"],
    "cuisine": ["Italian", "French"]
  }
}
```

---

## 📊 Service Port Reference

| Service | Port | URL | Status |
|---------|------|-----|--------|
| **Dining** | 8003 | http://localhost:8003 | ✅ Running |
| **Sightseeing** | 8004 | http://localhost:8004 | ❌ **Start This!** |
| **Travel Planner** | 8005 | http://localhost:8005 | ⚠️ **Restart After Config Change** |
| **Transport** | 8010 | http://localhost:8010 | ✅ Running |

---

## 🔄 Quick Service Restart Script

Save this as `start_all_services.ps1`:

```powershell
# Start all services in separate windows

# Sightseeing
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd 'e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\sightseeing-service'; & 'e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe' main.py"
)

Start-Sleep -Seconds 2

# Dining
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd 'e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\dining-service'; & 'e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe' main.py"
)

Start-Sleep -Seconds 2

# Transport
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd 'e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\transport-service'; & 'e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe' main.py"
)

Start-Sleep -Seconds 2

# Travel Planner
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd 'e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\travel-planner-service'; & 'e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe' main.py"
)

Write-Host "All services started in separate windows!"
Write-Host "Wait 10-15 seconds for all services to be ready..."
```

Run it:
```powershell
.\start_all_services.ps1
```

---

## 🐛 Troubleshooting

### Issue: "POST exception (will retry if attempts remain)"
**Cause:** Service is not running or wrong URL
**Fix:** Check service is running on correct port

### Issue: "404 Not Found"
**Cause:** Wrong endpoint or wrong port
**Fix:** Verify `.env` file has correct URLs

### Issue: "Redis connection failed"
**Cause:** Redis not running or wrong URL
**Fix:** 
- Start Redis: `docker-compose up -d redis`
- Or update `.env` to use `redis://localhost:6379`

### Issue: Empty itinerary
**Cause:** One or more services failing
**Fix:** Start all required services and restart travel-planner

---

## ✅ Expected Log Output (Success)

When everything works, you should see:
```
INFO travel-planner plan_experience received
INFO travel-planner starting parallel multi-city processing
INFO httpx HTTP Request: POST http://localhost:8004/sightseeing/search "HTTP/1.1 200 OK"
INFO httpx HTTP Request: POST http://localhost:8003/dining/suggest "HTTP/1.1 200 OK"
INFO travel-planner transport candidates built
INFO httpx HTTP Request: POST http://localhost:8010/plan_from_candidates "HTTP/1.1 200 OK"
INFO travel-planner parallel processing complete
INFO travel-planner plan_experience complete (multi-city)
```

---

**Next Steps:**
1. ✅ Start sightseeing service (port 8004)
2. ✅ Restart travel-planner service to pick up new config
3. ✅ Test the multi-city payload again
4. 🎉 Enjoy your working multi-city planner!
