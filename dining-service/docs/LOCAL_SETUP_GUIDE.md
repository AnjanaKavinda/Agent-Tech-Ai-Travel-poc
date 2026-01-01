# Local Development Setup Guide for Dining Service

## Redis Setup for Local Development

The dining service has been updated to handle Redis connection failures gracefully. The service will continue to work without caching if Redis is unavailable, but for optimal performance, you should run Redis locally.

### ✅ Changes Made

1. **Updated `.env` file**: Changed `REDIS_URL` from `redis://redis:6379/4` to `redis://localhost:6379/4`
2. **Enhanced error handling**: Service now gracefully handles Redis connection failures
3. **Better logging**: Clear messages about Redis status during startup

---

## Option 1: Run Redis with Docker (Recommended)

### Step 1: Start Docker Desktop
Make sure Docker Desktop is running on your Windows machine.

### Step 2: Start Redis Container
Open PowerShell and run:

```powershell
docker run -d --name redis-local -p 6379:6379 redis:latest
```

This will:
- Download the Redis image (if not already present)
- Create a container named `redis-local`
- Expose port 6379 on localhost
- Run Redis in the background

### Step 3: Verify Redis is Running
```powershell
docker ps --filter "name=redis-local"
```

### Step 4: Test Redis Connection
```powershell
docker exec -it redis-local redis-cli ping
```

Expected output: `PONG`

---

## Option 2: Use Docker Compose (For Full Stack)

If you want to run all services together:

```powershell
# Navigate to project root
cd "E:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc"

# Start all services including Redis
docker-compose up -d redis

# Or start everything
docker-compose up -d
```

---

## Option 3: Install Redis on Windows

### Using Chocolatey:
```powershell
choco install redis-64
```

### Using WSL2 (Windows Subsystem for Linux):
```bash
# In WSL2 terminal
sudo apt update
sudo apt install redis-server
redis-server --daemonize yes
```

---

## Testing the Setup

### 1. Start the Dining Service
Run your service in PyCharm or via command line:

```powershell
python "E:\BraiEvo\Travel agent\Project\Agent-Tech-Ai-Travel-poc\dining-service\main.py"
```

### 2. Check Logs
You should see one of these messages:

✅ **If Redis is available:**
```
INFO:dining-service:dining-service startup
INFO:dining-service:Redis client ready: redis://localhost:6379/4
INFO:     Application startup complete.
```

⚠️ **If Redis is not available:**
```
INFO:dining-service:dining-service startup
WARNING:dining-service:Redis connection failed: [Errno 11001] getaddrinfo failed. Service will continue without caching.
INFO:     Application startup complete.
```

---

## Managing Redis (Docker)

### Stop Redis:
```powershell
docker stop redis-local
```

### Start Redis:
```powershell
docker start redis-local
```

### Remove Redis Container:
```powershell
docker rm -f redis-local
```

### View Redis Logs:
```powershell
docker logs redis-local
```

---

## Troubleshooting

### Issue: "getaddrinfo failed" error
**Cause**: Redis is not running or not accessible at localhost:6379

**Solution**: 
1. Start Redis using one of the methods above
2. Or the service will work without caching (with a warning)

### Issue: Port 6379 already in use
**Cause**: Another Redis instance is already running

**Solution**:
```powershell
# Find what's using port 6379
netstat -ano | findstr :6379

# Kill the process (replace PID with actual process ID)
taskkill /PID <PID> /F

# Or use a different port in .env
REDIS_URL=redis://localhost:6380/4
```

### Issue: Docker not running
**Cause**: Docker Desktop is not started

**Solution**: Open Docker Desktop application

---

## For Production/Docker Deployment

When deploying with Docker Compose, revert the `.env` file to use the service name:

```properties
REDIS_URL=redis://redis:6379/4
```

Or better, use environment-specific configuration:
- `.env.local` → `redis://localhost:6379/4`
- `.env.docker` → `redis://redis:6379/4`

---

## Summary

The dining service is now configured to:
- ✅ Work with or without Redis
- ✅ Log clear messages about Redis connection status
- ✅ Gracefully handle connection failures
- ✅ Use localhost for local development
- ✅ No more error spam in the console!

For the best development experience, run Redis locally using the Docker command above.
