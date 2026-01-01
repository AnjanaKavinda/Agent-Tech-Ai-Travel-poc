# Quick Start - Individual Service Testing

## Why Test Individually?
✅ Identify which service has issues
✅ Easier to debug specific problems
✅ Faster feedback loop
✅ Fix issues before integration testing

## 3-Step Process

### Step 1: Start Services (4 Terminals)

**Terminal 1:**
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\dining-service"
py main.py
```

**Terminal 2:**
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\sightseeing-service"
py main.py
```

**Terminal 3:**
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\transport-service"
py main.py
```

**Terminal 4:**
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\travel-planner-service"
$env:DATABASE_URL="disabled"
py main.py
```

Wait for each service to show:
```
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:XXXX
```

### Step 2: Run Individual Tests

**Terminal 5:**
```powershell
cd "e:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc"
py test_individual_services.py
```

The script will test each service and pause between tests.

### Step 3: Fix Issues

If a service fails:
1. Check the service's terminal for error messages
2. Fix the issue
3. Restart the service
4. Re-run the test

## Quick Health Check

Or manually check each service:
```powershell
py check_services_simple.py
```

## Files Created

1. **test_individual_services.py** - Main test script
2. **INDIVIDUAL_SERVICE_TESTING.md** - Complete guide with troubleshooting

## Expected Results

```
✓ Dining: PASSED
✓ Sightseeing: PASSED
✓ Transport: PASSED
✓ Travel Planner: PASSED

🎉 ALL SERVICES PASSED INDIVIDUAL TESTS!
```

## Common Quick Fixes

### Missing Dependencies
```powershell
py -m pip install fastapi uvicorn pydantic httpx asyncio
```

### Port Conflicts
```powershell
netstat -ano | findstr "8008"  # Find process
Stop-Process -Id <PID> -Force   # Kill it
```

### API Key Warnings (Optional)
```powershell
$env:GOOGLE_API_KEY="your-key"
$env:GEMINI_API_KEY="your-key"
```

Services work without keys but return limited data.

---

**Ready? Start with Step 1 above!** 🚀
