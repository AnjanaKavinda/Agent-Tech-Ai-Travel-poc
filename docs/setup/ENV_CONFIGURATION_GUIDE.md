# Environment Variable Configuration Guide

**Last Updated:** January 4, 2026  
**Status:** ✅ All hardcoded values moved to environment variables

## Overview

The chat-service now uses **environment variables** for all configuration settings. This provides:
- ✅ **Flexibility** - Change settings without code modifications
- ✅ **Security** - Keep sensitive data out of source code
- ✅ **Environment Separation** - Different configs for dev/staging/prod
- ✅ **Easy Deployment** - Configure via Docker, K8s, or cloud platforms

## Quick Start

1. **Copy the example file:**
   ```bash
   cp chat-service/.env.example chat-service/.env
   ```

2. **Edit `.env` file** and add your actual values

3. **Restart the service** to apply changes

## Configuration Categories

### 1. API Keys (Required)

#### Primary Gemini API Key
```env
GOOGLE_GEMINI_API_KEY=your_api_key_here
```
**Required:** Yes  
**Description:** Main Google Gemini API key for all models  
**Get Key:** https://ai.google.dev/

#### Alternate API Keys (Optional)
```env
GOOGLE_GEMINI_API_KEY_2=another_key
GOOGLE_GEMINI_API_KEY_3=yet_another_key
# ... up to _6
```
**Required:** No  
**Description:** Additional keys for rate limit rotation  
**Use Case:** Free tier accounts with multiple keys to distribute load

#### Model-Specific Keys (Optional)
```env
chat=specific_key_for_chat_model
exp=specific_key_for_experience_model
itin=specific_key_for_itinerary_model
sum=specific_key_for_summarization_model
```
**Required:** No  
**Description:** Dedicated keys per model type  
**Priority:** Overrides `GOOGLE_GEMINI_API_KEY` if set

### 2. Model Configuration

#### Model Names
```env
CHAT_MODEL_NAME=models/gemini-2.0-flash-exp
EXP_MODEL_NAME=models/gemini-2.0-flash-exp
ITIN_MODEL_NAME=models/gemini-2.0-flash-exp
SUM_MODEL_NAME=models/gemini-2.0-flash-exp
QUERY_MODEL_NAME=gemini-2.0-flash-exp
```

**Available Models:**

| Model Name | Description | Rate Limit (Free) | Best For |
|------------|-------------|-------------------|----------|
| `models/gemini-2.0-flash-exp` | Latest experimental | Limited | Testing, Development |
| `models/gemini-1.5-flash-latest` | Stable Flash | 15 RPM, 1500 RPD | Production |
| `models/gemini-1.5-pro-latest` | Most capable | 2 RPM, 50 RPD | Complex tasks |

**Note:** Use `models/` prefix for v1beta API

#### Temperature Settings
```env
CHAT_TEMPERATURE=0.7
EXP_TEMPERATURE=0.7
ITIN_TEMPERATURE=0.7
SUM_TEMPERATURE=0.8
```
**Range:** 0.0 - 1.0  
**Default:** 0.7 for agents, 0.8 for summarization

| Value | Behavior |
|-------|----------|
| 0.0-0.3 | Focused, deterministic |
| 0.4-0.7 | Balanced (recommended) |
| 0.8-1.0 | Creative, varied |

#### Retry & Timeout
```env
MODEL_MAX_RETRIES=3
MODEL_TIMEOUT=0  # 0 = no timeout
```
**Description:**
- `MODEL_MAX_RETRIES`: Number of retry attempts on failure
- `MODEL_TIMEOUT`: Request timeout in seconds (0 = disabled)

### 3. Service URLs

```env
PLANNER_URL=http://localhost:8005
MEMO_BASE_URL=http://localhost:8009
```
**Description:** URLs for dependent services  
**Production:** Update to actual service URLs

### 4. Authentication

```env
SERVICE_TOKEN=internal
MEMO_SERVICE_TOKEN=internal
```
**Description:** Internal service-to-service authentication tokens  
**Production:** Use strong, unique tokens

### 5. Session Management

```env
SESSION_TTL_SECONDS=3600  # 1 hour
```
**Description:** How long to keep user sessions in memory  
**Recommended:** 3600 (1 hour) to 7200 (2 hours)

### 6. Memory Service

```env
ENABLE_MEMORY=true
MEMORY_TOP_K=8
```
**Description:**
- `ENABLE_MEMORY`: Enable/disable semantic memory search
- `MEMORY_TOP_K`: Number of relevant memories to retrieve

### 7. Caching

```env
ENABLE_CACHE=true
CACHE_TTL_SECONDS=300  # 5 minutes
REDIS_URL=  # Optional Redis connection
```
**Description:**
- In-memory caching by default
- Set `REDIS_URL` for distributed caching
- Format: `redis://host:port` or `redis://user:pass@host:port/db`

### 8. Rate Limiting & Budgeting

```env
REQUEST_MAX_LLM_CALLS=4
```
**Description:** Maximum LLM API calls per user request  
**Purpose:** Cost control and performance

### 9. Observability

```env
ENABLE_LANGSMITH=false
LANGSMITH_API_KEY=
LANGCHAIN_API_KEY=
LANGSMITH_PROJECT=chat-service
```
**Description:** LangSmith tracing integration  
**Use:** Set `ENABLE_LANGSMITH=true` for debugging and monitoring

### 10. Progressive Disclosure

```env
MIN_COMPLETION_FOR_PLANNING=50
MAX_FOLLOW_UP_QUESTIONS=3
```
**Description:**
- `MIN_COMPLETION_FOR_PLANNING`: % completion before triggering planning
- `MAX_FOLLOW_UP_QUESTIONS`: Maximum follow-up questions to generate

## Environment-Specific Configurations

### Development
```env
CHAT_MODEL_NAME=models/gemini-2.0-flash-exp
DEBUG=true
LOG_LEVEL=DEBUG
ENABLE_LANGSMITH=true
ENABLE_CACHE=false  # Easier debugging
```

### Staging
```env
CHAT_MODEL_NAME=models/gemini-1.5-flash-latest
DEBUG=false
LOG_LEVEL=INFO
ENABLE_CACHE=true
REDIS_URL=redis://staging-redis:6379
```

### Production
```env
CHAT_MODEL_NAME=models/gemini-1.5-flash-latest
DEBUG=false
LOG_LEVEL=WARNING
ENABLE_CACHE=true
REDIS_URL=redis://prod-redis-cluster:6379
SESSION_TTL_SECONDS=7200
REQUEST_MAX_LLM_CALLS=4
```

## API Key Rotation Strategy

The system supports **automatic key rotation** to handle rate limits:

### Single Key Setup
```env
GOOGLE_GEMINI_API_KEY=key1
```
Simple, but hits rate limits quickly.

### Multi-Key Setup (Recommended for Free Tier)
```env
GOOGLE_GEMINI_API_KEY=key1
GOOGLE_GEMINI_API_KEY_2=key2
GOOGLE_GEMINI_API_KEY_3=key3
```
**Benefits:**
- 3x the rate limit capacity
- Automatic failover on quota errors
- Round-robin distribution

### Model-Specific Keys (Advanced)
```env
# Separate keys per model type
chat=key_for_chat_agent
exp=key_for_experience_agent
itin=key_for_itinerary_agent
sum=key_for_summarization

# Plus alternates for each
chat_2=another_chat_key
exp_2=another_exp_key
```
**Benefits:**
- Isolated quotas per agent
- Better monitoring per model
- Maximum throughput

## Best Practices

### Security
1. ✅ **Never commit `.env`** to version control
2. ✅ Add `.env` to `.gitignore`
3. ✅ Use environment-specific files (`.env.development`, `.env.production`)
4. ✅ Rotate API keys periodically
5. ✅ Use strong SERVICE_TOKEN values in production

### Performance
1. ✅ Enable caching in production
2. ✅ Use Redis for distributed caching
3. ✅ Set appropriate `SESSION_TTL_SECONDS`
4. ✅ Configure `REQUEST_MAX_LLM_CALLS` based on budget

### Reliability
1. ✅ Use multiple API keys for rate limit handling
2. ✅ Set `MODEL_MAX_RETRIES=3` or higher
3. ✅ Use stable models (`gemini-1.5-flash-latest`) in production
4. ✅ Monitor API usage at https://ai.dev/usage

### Cost Control
1. ✅ Set `REQUEST_MAX_LLM_CALLS` to limit API usage
2. ✅ Enable caching to reduce duplicate calls
3. ✅ Use appropriate temperature settings
4. ✅ Monitor with `ENABLE_LANGSMITH=true`

## Validation

The service **validates configuration on startup** and will:
- ❌ **Fail** if `GOOGLE_GEMINI_API_KEY` is missing
- ⚠️ **Warn** if optional services (memory, redis) are unavailable
- ✅ **Log** all loaded settings (except sensitive values)

## Migration from Hardcoded Values

### Before (Hardcoded)
```python
model_name="models/gemini-2.0-flash-exp"  # Hardcoded!
temperature=0.7  # Hardcoded!
```

### After (Environment Variables)
```python
model_name = os.getenv("CHAT_MODEL_NAME", "models/gemini-2.0-flash-exp")
temperature = float(os.getenv("CHAT_TEMPERATURE", "0.7"))
```

**Benefits:**
- Change model without code changes
- Different models per environment
- Easy A/B testing

## Troubleshooting

### Issue: "No API keys found"
**Solution:** Set `GOOGLE_GEMINI_API_KEY` in `.env`

### Issue: "404 model not found"
**Solution:** Update model name with `models/` prefix:
```env
CHAT_MODEL_NAME=models/gemini-2.0-flash-exp
```

### Issue: "429 Quota exceeded"
**Solutions:**
1. Add alternate keys (`GOOGLE_GEMINI_API_KEY_2`, etc.)
2. Wait for quota reset
3. Switch to a different model with higher limits

### Issue: Service not loading .env
**Solution:** Ensure `.env` file is in `chat-service/` directory

## References

- **Gemini API Docs:** https://ai.google.dev/gemini-api/docs
- **Rate Limits:** https://ai.google.dev/gemini-api/docs/rate-limits
- **Usage Monitoring:** https://ai.dev/usage
- **Model Catalog:** https://ai.google.dev/gemini-api/docs/models/gemini

## Summary

✅ **All configuration externalized** to environment variables  
✅ **No hardcoded values** in source code  
✅ **Flexible deployment** across environments  
✅ **Security best practices** followed  
✅ **Production-ready** with proper defaults  

**Next Steps:**
1. Copy `.env.example` to `.env`
2. Add your API keys
3. Customize settings for your environment
4. Restart the service
5. Monitor and adjust as needed
