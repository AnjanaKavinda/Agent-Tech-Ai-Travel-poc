# Environment Variables Configuration - All Services

**Complete Guide to Environment Variables Across All Microservices**

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Quick Start](#quick-start)
3. [Critical Security Note](#critical-security-note)
4. [Service-by-Service Configuration](#service-by-service-configuration)
   - [Chat Service](#chat-service)
   - [Travel Planner Service](#travel-planner-service)
   - [Transport Service](#transport-service)
   - [Sightseeing Service](#sightseeing-service)
5. [Shared Configuration Patterns](#shared-configuration-patterns)
6. [API Keys & Secrets Management](#api-keys--secrets-management)
7. [Environment-Specific Configurations](#environment-specific-configurations)
8. [Troubleshooting](#troubleshooting)

---

## Overview

This document provides a comprehensive guide to all environment variables used across the Agent Tech AI Travel microservices architecture. All services have been updated to use environment variables instead of hardcoded values for better security, flexibility, and maintainability.

### Migration Benefits

✅ **Security**: No API keys or secrets in source code  
✅ **Flexibility**: Easy model switching without code changes  
✅ **Maintainability**: Centralized configuration management  
✅ **Deployment**: Different configs for dev/staging/prod  
✅ **Quota Management**: Quick failover between API keys  

---

## Quick Start

### 1. Copy Environment Templates

Each service has a `.env.example` file. Copy and configure:

```powershell
# Chat Service
cd chat-service
Copy-Item .env.example .env

# Travel Planner Service
cd ..\travel-planner-service
Copy-Item .env.example .env

# Transport Service
cd ..\transport-service
Copy-Item .env.example .env

# Sightseeing Service
cd ..\sightseeing-service
Copy-Item .env.example .env
```

### 2. Configure Critical Variables

At minimum, set these in each service's `.env`:

```bash
# Google Gemini API Key (ALL SERVICES)
GOOGLE_GEMINI_API_KEY=your-actual-api-key-here

# Google Maps API Key (Sightseeing Service only)
GOOGLE_MAPS_API_KEY=your-google-maps-key-here
```

### 3. Start Services

```powershell
docker-compose up -d
```

---

## Critical Security Note

⚠️ **NEVER COMMIT `.env` FILES TO VERSION CONTROL**

**Security Issue Found & Fixed:**
- **travel-planner-service**: Had exposed API key hardcoded in `llm/gemini_client.py` ❌
- **Fixed**: Now loads from `GOOGLE_GEMINI_API_KEY` environment variable ✅

**Best Practices:**
1. Keep `.env` files in `.gitignore`
2. Use different API keys for dev/staging/prod
3. Rotate keys regularly
4. Use secret management tools in production (AWS Secrets Manager, Azure Key Vault, etc.)
5. Never log API keys
6. Validate keys on startup

---

## Service-by-Service Configuration

### Chat Service

**Location**: `chat-service/.env`  
**Required Variables**: 10+  
**Template**: `chat-service/.env.example`

#### Essential Configuration

```bash
# === API Keys ===
GOOGLE_GEMINI_API_KEY=your-key-here

# === Model Configuration ===
CHAT_MODEL_NAME=gemini-2.0-flash-exp        # Chat agent model
EXP_MODEL_NAME=gemini-2.0-flash-exp         # Experience agent model
ITIN_MODEL_NAME=gemini-2.0-flash-exp        # Itinerary agent model
SUM_MODEL_NAME=gemini-2.0-flash-exp         # Summarization model
QUERY_MODEL_NAME=gemini-2.0-flash-exp       # Follow-up generation

# === Temperature Settings ===
CHAT_TEMPERATURE=0.7        # Higher = more creative
EXP_TEMPERATURE=0.5
ITIN_TEMPERATURE=0.3
SUM_TEMPERATURE=0.3

# === Behavior ===
MODEL_MAX_RETRIES=3
MODEL_TIMEOUT=60
```

#### Full Documentation
See `chat-service/ENV_CONFIGURATION_GUIDE.md` for complete details.

---

### Travel Planner Service

**Location**: `travel-planner-service/.env`  
**Required Variables**: 8+  
**Template**: `travel-planner-service/.env.example`

#### Essential Configuration

```bash
# === API Keys ===
GOOGLE_GEMINI_API_KEY=your-key-here
GEMINI_API_KEY=your-key-here  # Alternative env var name

# === Model Configuration ===
PLANNER_GEMINI_MODEL=gemini-2.0-flash
PLANNER_GEMINI_TEMPERATURE=0.2

# === Database ===
DATABASE_URL=postgresql://user:pass@host:5432/travel_planner

# === Redis ===
REDIS_URL=redis://localhost:6379/0

# === Service URLs ===
TRANSPORT_SERVICE_URL=http://transport-service:8000
SIGHTSEEING_SERVICE_URL=http://sightseeing-service:8000
DINING_SERVICE_URL=http://dining-service:8000
ACCOMMODATION_SERVICE_URL=http://accommodation-service:8000
FLIGHT_SERVICE_URL=http://flight-service:8000
```

#### Key Features

- **GeminiClient Wrapper**: Loads API key from env with validation
- **Model Flexibility**: Easy switching between Gemini models
- **Temperature Control**: Configurable creativity level
- **Service Discovery**: All service URLs externalized

#### Security Fix Applied

**Before** (❌ CRITICAL SECURITY ISSUE):
```python
# llm/gemini_client.py - Line 47
api_key = "AIzaSyBIqEc4V5-o4GxsrKo3djWYgao6hZZR4oM"  # EXPOSED!
```

**After** (✅ SECURE):
```python
# llm/gemini_client.py - Line 47
api_key = os.getenv("GOOGLE_GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Gemini API key not found...")
```

---

### Transport Service

**Location**: `transport-service/.env`  
**Required Variables**: 12+  
**Template**: `transport-service/.env.example`

#### Essential Configuration

```bash
# === API Keys (Multiple for Quota Management) ===
GOOGLE_AI_API_KEY=your-primary-key-here
GOOGLE_AI_API_KEY_2=your-secondary-key-here  # Optional
GOOGLE_AI_API_KEY_3=your-tertiary-key-here   # Optional
GOOGLE_AI_API_KEY_4=your-fourth-key-here     # Optional
GOOGLE_AI_API_KEY_5=your-fifth-key-here      # Optional
GOOGLE_AI_API_KEY_6=your-sixth-key-here      # Optional

# === Model Configuration ===
TRANSPORT_MODEL=gemini-2.5-flash

# === Fallback Models (comma-separated, priority order) ===
TRANSPORT_FALLBACK_MODELS=gemini-2.5-flash,gemini-2.0-flash-exp,gemini-exp-1206,gemini-1.5-flash-8b,gemini-1.5-flash,gemini-1.5-pro

# === Rate Limiting ===
RPM=15  # Requests per minute (15 for free tier, 1000 for paid)

# === Database ===
DATABASE_URL=postgresql://user:pass@host:5432/transport_db

# === Redis ===
REDIS_URL=redis://localhost:6379/1
```

#### Key Features

- **Multi-Key Quota Management**: 6 API keys = 120 requests/day (20 per key)
- **Automatic Fallback**: Tries models in priority order when quota exceeded
- **Flexible Model Configuration**: Override default model or entire fallback list
- **Rate Limiting**: RPM configuration matches API tier

#### Changes Applied

**Before** (❌ HARDCODED):
```python
# utilities.py - Lines 62-67
FALLBACK_MODELS = [
    "gemini-2.5-flash",      # Hardcoded
    "gemini-2.0-flash-exp",
    # ... 4 more hardcoded models
]
```

**After** (✅ CONFIGURABLE):
```python
# utilities.py - Lines 62-82
_default_fallback_models = [...]
_fallback_models_str = os.getenv("TRANSPORT_FALLBACK_MODELS", "")
if _fallback_models_str.strip():
    FALLBACK_MODELS = [m.strip() for m in _fallback_models_str.split(",")]
else:
    FALLBACK_MODELS = _default_fallback_models

TRANSPORT_MODEL = os.getenv("TRANSPORT_MODEL", FALLBACK_MODELS[0])
```

**6 Direct Model Calls Fixed**:
- All `model="gemini-2.5-flash"` replaced with `model=TRANSPORT_MODEL`
- Lines updated: 512, 554, 1082, 1495, 1611, 1658

---

### Sightseeing Service

**Location**: `sightseeing-service/.env`  
**Required Variables**: 8+  
**Template**: `sightseeing-service/.env.example`

#### Essential Configuration

```bash
# === API Keys ===
GOOGLE_MAPS_API_KEY=your-google-maps-key-here
GEMINI_GENERATE_KEY=your-gemini-generate-key-here
GEMINI_SUGGEST_KEY=your-gemini-suggest-key-here

# === Model Configuration ===
SIGHTSEEING_MODEL=gemini-2.5-flash

# === Redis ===
REDIS_URL=redis://localhost:6379/5
CACHE_TTL_SEC=300

# === Google Maps API ===
REQUEST_TIMEOUT_SECS=12
GOOGLE_PAGINATION_DELAY_SECS=1.2

# === Attractions ===
DEFAULT_ATTRACTION_LIMIT=12
MIN_ATTRACTIONS=3
MAX_ATTRACTIONS=25
ATTRACTIONS_PER_DAY=3
```

#### Key Features

- **Google Maps Integration**: Configurable API key and rate limits
- **Dual Gemini Keys**: Separate keys for generate vs. suggest operations
- **Cache Configuration**: Redis with in-memory fallback
- **Dynamic Attraction Limits**: Adjusts based on trip duration

#### Changes Applied

**Before** (❌ HARDCODED):
```python
# main.py - Line 307
model="gemini-2.5-flash",  # Hardcoded in _gemini_generate_dataset

# main.py - Line 328
model="gemini-2.5-flash",  # Hardcoded in _gemini_suggest
```

**After** (✅ CONFIGURABLE):
```python
# main.py - Line 42
SIGHTSEEING_MODEL = os.getenv("SIGHTSEEING_MODEL", "gemini-2.5-flash")

# main.py - Line 307
model=SIGHTSEEING_MODEL,  # Now uses env var

# main.py - Line 328
model=SIGHTSEEING_MODEL,  # Now uses env var
```

---

## Shared Configuration Patterns

### Common Variables Across Services

| Variable | Services | Purpose |
|----------|----------|---------|
| `GOOGLE_GEMINI_API_KEY` | All LLM services | Gemini API authentication |
| `REDIS_URL` | All services | Caching layer |
| `DATABASE_URL` | Planner, Transport, Chat | PostgreSQL connection |
| `LOG_LEVEL` | All services | Logging verbosity |
| `DEBUG_MODE` | All services | Enable debug features |
| `ENVIRONMENT` | All services | dev/staging/prod |
| `CORS_ORIGINS` | All services | CORS configuration |

### Model Naming Conventions

**Recommended naming pattern:**
- `{SERVICE}_MODEL`: Primary model (e.g., `TRANSPORT_MODEL`)
- `{SERVICE}_FALLBACK_MODELS`: Comma-separated fallback list
- `{AGENT}_MODEL_NAME`: Agent-specific models (e.g., `CHAT_MODEL_NAME`)

**Available Gemini Models (as of Jan 2025):**
- `gemini-2.5-flash` - Latest, fastest, cheapest ⭐ Recommended
- `gemini-2.0-flash-exp` - Experimental 2.0
- `gemini-exp-1206` - December experimental
- `gemini-1.5-flash-8b` - Smaller, faster variant
- `gemini-1.5-flash` - Stable 1.5
- `gemini-1.5-pro` - Higher quality, slower

### Temperature Guidelines

| Temperature | Use Case | Services |
|------------|----------|----------|
| 0.0-0.3 | Factual, deterministic tasks | Itinerary, Transport |
| 0.3-0.5 | Balanced creativity | Experience planning |
| 0.5-0.7 | Creative suggestions | Chat, Recommendations |
| 0.7-1.0 | Highly creative/varied | Not recommended for travel |

---

## API Keys & Secrets Management

### Development

```bash
# .env file (local development)
GOOGLE_GEMINI_API_KEY=your-dev-key-here
```

### Staging

```bash
# .env.staging
GOOGLE_GEMINI_API_KEY=your-staging-key-here
```

### Production

**Option 1: Environment Variables (Docker/K8s)**
```yaml
# docker-compose.prod.yml
services:
  chat-service:
    environment:
      - GOOGLE_GEMINI_API_KEY=${GOOGLE_GEMINI_API_KEY}
```

**Option 2: Secret Management**
```bash
# AWS Secrets Manager
aws secretsmanager get-secret-value --secret-id prod/gemini-api-key

# Azure Key Vault
az keyvault secret show --name gemini-api-key --vault-name my-vault

# Kubernetes Secrets
kubectl create secret generic gemini-api-key --from-literal=key=your-key
```

### Key Rotation Strategy

1. Generate new API key
2. Add as secondary key (e.g., `GOOGLE_AI_API_KEY_2`)
3. Monitor traffic split
4. Update primary key
5. Remove old key after grace period

---

## Environment-Specific Configurations

### Development Environment

```bash
# .env.development
ENVIRONMENT=development
DEBUG_MODE=true
LOG_LEVEL=DEBUG
LOG_REQUESTS=true
LOG_SQL_QUERIES=true

# Use single API key
GOOGLE_GEMINI_API_KEY=dev-key-here

# Use faster models
CHAT_MODEL_NAME=gemini-2.0-flash-exp
TRANSPORT_MODEL=gemini-2.5-flash

# Higher timeouts for debugging
MODEL_TIMEOUT=120
API_TIMEOUT=60

# Local services
REDIS_URL=redis://localhost:6379/0
DATABASE_URL=postgresql://localhost:5432/travel_dev
```

### Staging Environment

```bash
# .env.staging
ENVIRONMENT=staging
DEBUG_MODE=false
LOG_LEVEL=INFO
LOG_REQUESTS=true

# Use staging keys
GOOGLE_GEMINI_API_KEY=staging-key-here

# Production-like models
CHAT_MODEL_NAME=gemini-2.0-flash
TRANSPORT_MODEL=gemini-2.5-flash

# Standard timeouts
MODEL_TIMEOUT=60
API_TIMEOUT=30

# Staging infrastructure
REDIS_URL=redis://redis-staging:6379/0
DATABASE_URL=postgresql://db-staging:5432/travel_staging
```

### Production Environment

```bash
# .env.production
ENVIRONMENT=production
DEBUG_MODE=false
LOG_LEVEL=WARNING
LOG_REQUESTS=false

# Use multiple production keys for quota management
GOOGLE_GEMINI_API_KEY=prod-key-1-here
GOOGLE_AI_API_KEY_2=prod-key-2-here
GOOGLE_AI_API_KEY_3=prod-key-3-here

# Stable models with fallbacks
CHAT_MODEL_NAME=gemini-2.0-flash
TRANSPORT_MODEL=gemini-2.5-flash
TRANSPORT_FALLBACK_MODELS=gemini-2.5-flash,gemini-2.0-flash-exp,gemini-1.5-flash

# Production timeouts
MODEL_TIMEOUT=30
API_TIMEOUT=15

# Production infrastructure
REDIS_URL=redis://redis-prod:6379/0
DATABASE_URL=postgresql://db-prod:5432/travel_prod

# Enable monitoring
SENTRY_DSN=https://your-sentry-dsn
ENABLE_METRICS=true
```

---

## Troubleshooting

### Issue: "API key not found"

**Symptoms:**
```
RuntimeError: Gemini API key not found. Please set GOOGLE_GEMINI_API_KEY or GEMINI_API_KEY environment variable.
```

**Solutions:**
1. Check `.env` file exists in service directory
2. Verify variable name matches (check for typos)
3. Restart service to load new env vars
4. Check Docker/K8s env var injection

### Issue: "Model not found" (404 error)

**Symptoms:**
```
404: models/gemini-1.5-flash is not found for API version v1beta
```

**Solutions:**
1. Update model name to newer version (e.g., `gemini-2.0-flash-exp`)
2. Check available models at https://ai.google.dev/models/gemini
3. Verify API key has access to requested model
4. Set fallback models for resilience

### Issue: Quota exceeded (429 error)

**Symptoms:**
```
429: Resource has been exhausted (e.g. check quota)
```

**Solutions:**
1. **Transport Service**: Add multiple API keys (`GOOGLE_AI_API_KEY_2`, etc.)
2. **All Services**: Enable model fallback
3. **Chat Service**: Increase `MODEL_TIMEOUT` to allow fallback time
4. Reduce `RPM` value to stay within quota
5. Upgrade to paid tier for higher limits
6. Use Redis caching to reduce API calls

### Issue: Service can't connect to other services

**Symptoms:**
```
Connection refused to http://transport-service:8000
```

**Solutions:**
1. Check `*_SERVICE_URL` env vars are correct
2. Verify service names match Docker Compose
3. Ensure services are on same network
4. Check firewall/security group rules

### Issue: Redis connection failed

**Symptoms:**
```
Redis connection failed: Connection refused
```

**Solutions:**
1. Check `REDIS_URL` format: `redis://host:port/db`
2. Verify Redis service is running
3. Services fall back to in-memory cache automatically
4. Set `ENABLE_REDIS_CACHE=false` to disable Redis requirement

### Issue: Database connection failed

**Symptoms:**
```
OperationalError: could not connect to server
```

**Solutions:**
1. Check `DATABASE_URL` format: `postgresql://user:pass@host:port/db`
2. Verify database service is running
3. Check database credentials
4. Ensure database exists (`createdb travel_planner`)
5. Run migrations: `alembic upgrade head`

### Issue: Environment variables not loading

**Symptoms:**
```
Using default value instead of env var
```

**Solutions:**
1. Verify `.env` file location (must be in service directory)
2. Check for `load_dotenv()` in code
3. Restart service after changing `.env`
4. Docker: Check `env_file` or `environment` in docker-compose.yml
5. Use `docker-compose config` to verify env var values

### Debug Checklist

✅ `.env` file exists and is in correct directory  
✅ `.env` file is not committed to git  
✅ All required variables are set  
✅ Variable names match exactly (case-sensitive)  
✅ No extra spaces around `=` in `.env`  
✅ Service restarted after changing `.env`  
✅ Docker: Using `env_file: .env` in docker-compose.yml  
✅ Kubernetes: ConfigMap/Secret correctly mounted  

---

## Configuration Validation

### Startup Validation Script

Create a validation script for each service:

**validate_env.py**:
```python
import os
import sys
from dotenv import load_dotenv

load_dotenv()

REQUIRED_VARS = [
    "GOOGLE_GEMINI_API_KEY",
    "DATABASE_URL",
    "REDIS_URL",
]

OPTIONAL_VARS = [
    "CHAT_MODEL_NAME",
    "LOG_LEVEL",
    "DEBUG_MODE",
]

def validate():
    missing = []
    for var in REQUIRED_VARS:
        if not os.getenv(var):
            missing.append(var)
    
    if missing:
        print("❌ Missing required environment variables:")
        for var in missing:
            print(f"  - {var}")
        sys.exit(1)
    
    print("✅ All required environment variables are set")
    
    print("\n📋 Configuration:")
    for var in REQUIRED_VARS + OPTIONAL_VARS:
        value = os.getenv(var, "NOT SET")
        # Mask sensitive values
        if "KEY" in var or "SECRET" in var or "PASSWORD" in var:
            value = value[:8] + "..." if value != "NOT SET" else "NOT SET"
        print(f"  {var}: {value}")

if __name__ == "__main__":
    validate()
```

Run before starting services:
```bash
python validate_env.py
```

---

## Summary of Changes

### Files Modified

1. **travel-planner-service/llm/gemini_client.py**
   - ❌ Removed hardcoded API key (CRITICAL SECURITY FIX)
   - ✅ Added env var loading with validation
   - ✅ Externalized model and temperature defaults

2. **transport-service/utilities.py**
   - ❌ Removed hardcoded FALLBACK_MODELS list
   - ❌ Removed 6 hardcoded model references
   - ✅ Added `TRANSPORT_FALLBACK_MODELS` env var
   - ✅ Added `TRANSPORT_MODEL` env var
   - ✅ Updated all model calls to use env var

3. **sightseeing-service/main.py**
   - ❌ Removed 2 hardcoded model references
   - ✅ Added `SIGHTSEEING_MODEL` env var
   - ✅ Updated model calls to use env var

4. **chat-service/** (Previously completed)
   - ✅ All 10+ configs externalized
   - ✅ Comprehensive `.env.example` created
   - ✅ Full documentation in `ENV_CONFIGURATION_GUIDE.md`

### Files Created

1. **travel-planner-service/.env.example** - Complete template (150+ lines)
2. **transport-service/.env.example** - Complete template (180+ lines)
3. **sightseeing-service/.env.example** - Complete template (200+ lines)
4. **ENV_CONFIGURATION_ALL_SERVICES.md** - This master guide

### Services Scanned

✅ **chat-service** - Fully migrated  
✅ **travel-planner-service** - Security issue fixed + migrated  
✅ **transport-service** - Fully migrated with fallback system  
✅ **sightseeing-service** - Fully migrated  
✅ **memory-service** - No LLM/hardcoded values found  
✅ **dining-service** - No LLM/hardcoded values found  
✅ **accommodation-service** - No LLM/hardcoded values found  
✅ **flight-service** - No LLM/hardcoded values found  

---

## Next Steps

1. **Copy .env.example files**:
   ```powershell
   Get-ChildItem -Path . -Filter .env.example -Recurse | ForEach-Object {
       Copy-Item $_.FullName ($_.FullName -replace '\.example$', '')
   }
   ```

2. **Fill in API keys**:
   - Get Gemini API key: https://ai.google.dev/
   - Get Google Maps API key: https://console.cloud.google.com/apis/credentials

3. **Configure each service**:
   - Review each `.env` file
   - Update API keys, database URLs, service URLs
   - Adjust model preferences if needed

4. **Test configuration**:
   ```powershell
   # Start services
   docker-compose up -d
   
   # Check logs for env var loading
   docker-compose logs chat-service | Select-String "DEBUG"
   docker-compose logs transport-service | Select-String "fallback models"
   
   # Test API endpoints
   curl http://localhost:8000/health
   ```

5. **Monitor quotas**:
   - Check Gemini API usage: https://console.cloud.google.com/apis/dashboard
   - Set up alerts for quota thresholds
   - Configure fallback models for resilience

---

## Support & Resources

- **Gemini API Documentation**: https://ai.google.dev/docs
- **Google Maps API Documentation**: https://developers.google.com/maps/documentation
- **Environment Variables Best Practices**: https://12factor.net/config
- **Docker Secrets Management**: https://docs.docker.com/engine/swarm/secrets/
- **Kubernetes ConfigMaps/Secrets**: https://kubernetes.io/docs/concepts/configuration/

---

**Last Updated**: January 2025  
**Status**: ✅ All services migrated to environment variables  
**Security**: ✅ No hardcoded API keys remaining  
**Documentation**: ✅ Complete
