# API Keys Migration - Service-Specific .env Files

## Overview
API keys have been moved from the root `.env` file to service-specific `.env` files following microservices best practices.

## Changes Made

### ✅ Festival API Keys (Chat Service)

**Previous Location**: Root `.env` file
**New Location**: `chat-service/.env`

**Keys Moved**:
- `CALENDARIFIC_API_KEY` - For accurate festival/holiday dates
- `ABSTRACT_API_KEY` - Alternative festival calendar source

### File Changes

#### 1. `chat-service/.env`
```properties
# Festival Calendar APIs
CALENDARIFIC_API_KEY=U8cmhLKLBaWCjKk2N1ICY0bTmYs0VdRT
ABSTRACT_API_KEY=025f6fbf61de4b5aa951fbdf8120b2fe
```

#### 2. `chat-service/.env.example`
Updated template with festival API keys section

#### 3. Root `.env`
Removed festival API keys (they only belong in chat-service)

#### 4. Root `.env.example`
Removed festival API keys section

#### 5. `docker-compose.yml`
```yaml
chat-service:
  env_file: 
    - .env                    # Common variables (DB, Redis, etc.)
    - ./chat-service/.env     # Service-specific variables
  environment:
    # No need to explicitly reference festival keys
    # They're loaded automatically from chat-service/.env
```

## Benefits of Service-Specific .env Files

✅ **Better Isolation**: Each service manages its own configuration
✅ **Clearer Dependencies**: Easy to see which service needs which API
✅ **Independent Deployment**: Services can be deployed with different configs
✅ **Security**: Principle of least privilege - services only get keys they need
✅ **Scalability**: Easy to add service-specific configs without polluting root .env

## Current API Key Distribution

### Root `.env` (Common Keys)
- `GOOGLE_API_KEY` - Used by multiple services
- `JWT_SECRET_KEY` - Authentication (shared)
- `POSTGRES_PASSWORD` - Database (shared)
- `SERVICE_TOKEN` - Inter-service auth (shared)

### `chat-service/.env` (Chat-Specific Keys)
- `GOOGLE_GEMINI_API_KEY` - Primary Gemini API
- `CALENDARIFIC_API_KEY` - Festival calendar data
- `ABSTRACT_API_KEY` - Alternative festival calendar

### `transport-service/.env` (If it exists)
- Multiple `GOOGLE_AI_API_KEY_*` - Quota management

## Docker Compose Configuration

The `env_file` directive loads variables in order:
1. First: Root `.env` (common variables)
2. Second: Service `.env` (overrides common, adds service-specific)

```yaml
chat-service:
  env_file: 
    - .env                    # Load common vars
    - ./chat-service/.env     # Load service vars (can override)
```

## Testing

To verify the changes work:

```powershell
# Restart chat service to load new environment
docker-compose restart chat-service

# Or rebuild if needed
docker-compose up -d --build chat-service

# Check logs to verify API keys are loaded
docker-compose logs chat-service | Select-String "CALENDARIFIC"
```

## Migration Complete ✅

- ✅ Festival API keys moved to `chat-service/.env`
- ✅ Root `.env` cleaned up
- ✅ Templates updated (`.env.example` files)
- ✅ Docker Compose configured correctly
- ✅ Documentation updated

## Future Service-Specific Keys

When adding new API keys:

1. **Determine Scope**: Is it used by one service or multiple?
2. **If Single Service**: Add to `{service}/.env`
3. **If Multiple Services**: Add to root `.env`
4. **Update Templates**: Always update `.env.example` files
5. **Document**: Add comments explaining purpose and source

---

**Date**: February 7, 2026
**Status**: ✅ COMPLETE
