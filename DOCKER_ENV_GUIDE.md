# 🔧 Docker Environment Configuration Guide

## Current Setup Understanding

You have **two .env file strategies**:

1. **Service-specific `.env` files** (in each service folder)
   - Used for local development
   - Configure `localhost`, `127.0.0.1` addresses
   - Example: `chat-service/.env`, `travel-planner-service/.env`

2. **Root `.env` file** (in project root)
   - Used for Docker Compose deployment
   - Overrides service-specific settings
   - Uses Docker network service names

## 🎯 Solution: Environment Variable Override Strategy

Docker Compose will:
1. Load service-specific `.env` files first
2. Override with environment variables from `docker-compose.yml`
3. Override with root `.env` file variables

This means **you don't need to edit your service `.env` files** - just ensure the root `.env` is properly configured!

## ✅ What's Already Done

The `docker-compose.yml` has been updated to:
- Load both root `.env` and service-specific `.env` files
- Override critical variables for Docker networking
- Set proper Gemini model names

## 🔑 Critical Variables to Set in Root .env

Your root `.env` file should have:

```env
# Google API Key (will override service-specific files)
GOOGLE_API_KEY=AIzaSyCGBLuzwHHrD0t5Kn5Jg3xfHtqwqkSIPpg
GOOGLE_GEMINI_API_KEY=AIzaSyCGBLuzwHHrD0t5Kn5Jg3xfHtqwqkSIPpg

# Stable Gemini Models (override experimental ones)
CHAT_MODEL_NAME=gemini-2.0-flash
EXP_MODEL_NAME=gemini-2.0-flash
ITIN_MODEL_NAME=gemini-2.0-flash
SUM_MODEL_NAME=gemini-2.0-flash
QUERY_MODEL_NAME=gemini-2.0-flash
GEMINI_MODEL=gemini-2.0-flash
```

## 🚀 Two Ways to Fix

### Option 1: Update Root .env (RECOMMENDED)

Just ensure your root `.env` has the correct API key and model names. Docker Compose will override the service-specific settings automatically.

**Restart command:**
```powershell
docker-compose down
docker-compose up -d
```

### Option 2: Update Each Service .env

If you prefer to update service-specific files:

**In `chat-service/.env`:**
```env
# Change from:
CHAT_MODEL_NAME=gemini-2.0-flash
# To:
CHAT_MODEL_NAME=gemini-2.0-flash

# Also update:
EXP_MODEL_NAME=gemini-2.0-flash
ITIN_MODEL_NAME=gemini-2.0-flash
SUM_MODEL_NAME=gemini-2.0-flash
GEMINI_MODEL=gemini-2.0-flash
```

**Rebuild command:**
```powershell
docker-compose down
docker-compose build --no-cache chat-service
docker-compose up -d
```

## 🔍 Check Current Configuration

### See what's being used:
```powershell
# Check environment variables in running container
docker-compose exec chat-service env | grep -i gemini
docker-compose exec chat-service env | grep -i model
docker-compose exec chat-service env | grep -i memory
```

### Check if API key is loaded:
```powershell
docker-compose exec chat-service env | grep -i google_api
```

## 🐛 Current Issues & Fixes

### Issue 1: Model 404 Error
**Error:** `gemini-2.0-flash is not found`

**Fix:** Use stable model `gemini-2.0-flash` instead

**Where to change:**
- Root `.env`: Update model names
- OR Service `.env`: Update model names in each service

### Issue 2: Memory Service Connection
**Error:** `Cannot connect to host localhost:8009`

**Fix:** Already done in `docker-compose.yml`:
```yaml
MEMORY_SERVICE_URL: http://memory-service:8000
MEMO_BASE_URL: http://memory-service:8000
```

## 📋 Quick Fix Steps

1. **Check your root `.env` file exists and has:**
   ```env
   GOOGLE_API_KEY=AIzaSyCGBLuzwHHrD0t5Kn5Jg3xfHtqwqkSIPpg
   CHAT_MODEL_NAME=gemini-2.0-flash
   ```

2. **Restart services:**
   ```powershell
   docker-compose down
   docker-compose up -d
   ```

3. **Check logs:**
   ```powershell
   docker-compose logs chat-service --tail=50
   ```

4. **Test again:**
   ```powershell
   $body = @{
       user_id = "demo_user"
       message = "Plan a 3-day trip to Sri Lanka"
   } | ConvertTo-Json
   
   Invoke-RestMethod -Uri "http://localhost:8080/api/chat/chat" `
       -Method POST -Headers @{"Content-Type"="application/json"} -Body $body
   ```

## 💡 Best Practice Recommendation

**For Development:** Keep service-specific `.env` files with localhost addresses

**For Docker/Production:** Use root `.env` with Docker service names - the `docker-compose.yml` overrides will handle the networking automatically.

## 🎯 Priority Actions

1. ✅ Root `.env` has your API key
2. ✅ Root `.env` has stable model names (`gemini-2.0-flash`)
3. ✅ `docker-compose.yml` overrides service URLs (already done)
4. 🔄 Restart services

After restart, the errors should be resolved!

## 🆘 Still Not Working?

If after restart you still see errors:

```powershell
# Full rebuild
docker-compose down -v
docker-compose build --no-cache
docker-compose up -d

# Check environment in container
docker-compose exec chat-service env | grep MODEL
```

The `docker-compose.yml` environment section will override whatever is in the service `.env` files, so the Docker networking should work correctly.
