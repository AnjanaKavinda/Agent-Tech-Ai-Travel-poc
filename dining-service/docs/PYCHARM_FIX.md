# PyCharm Environment Variable Issue - Solutions

## Problem
PyCharm is using cached environment variables, so REDIS_URL is still pointing to `redis://redis:6379/4` instead of `redis://localhost:6379/4`.

## Solutions (Try in order)

### Solution 1: Restart PyCharm Run Configuration ⭐ (Quickest)
1. In PyCharm, click the **dropdown next to the Run button**
2. Select **"Edit Configurations..."**
3. Find your `main.py` configuration
4. Click **OK** (this forces PyCharm to reload)
5. Run again

### Solution 2: Clear Run Configuration Cache
1. Stop the current run (if running)
2. **File** → **Invalidate Caches...**
3. Check **"Clear file system cache and Local History"**
4. Click **"Invalidate and Restart"**
5. Wait for PyCharm to restart
6. Run the dining service again

### Solution 3: Create New Run Configuration
1. Right-click on `dining-service/main.py`
2. Select **"Modify Run Configuration..."** or **"Run 'main'"**
3. In the configuration dialog:
   - **Working directory**: Set to `E:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\dining-service`
   - **Environment variables**: Add explicitly: `REDIS_URL=redis://localhost:6379/4`
4. Click **OK** and run

### Solution 4: Set Environment Variable Explicitly in PyCharm
1. Open Run Configuration (**Run** → **Edit Configurations**)
2. Find your `main.py` configuration  
3. Click the **folder icon** next to "Environment variables"
4. Click **+** to add:
   - **Name**: `REDIS_URL`
   - **Value**: `redis://localhost:6379/4`
5. Click **OK** twice
6. Run again

### Solution 5: Run from Terminal Instead (Guaranteed to work)
```powershell
cd "E:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\dining-service"
& "E:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\.venv\Scripts\python.exe" main.py
```

## Verification
When you run the service, you should now see:
```
INFO:dining-service:Configuration loaded - REDIS_URL: redis://localhost:6379/4
INFO:dining-service:dining-service startup
INFO:dining-service:Attempting to connect to Redis at: redis://localhost:6379/4
INFO:dining-service:✓ Redis connection successful: redis://localhost:6379/4
```

Instead of the getaddrinfo error.

## Why This Happens
PyCharm caches environment variables when you first run a configuration. Even though you updated the `.env` file, PyCharm is still using the old cached values.
