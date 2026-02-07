# Service-Specific Environment Configuration Summary

## Architecture Overview

This application follows **microservices architecture** where each service has its own `.env` file for service-specific configuration, while common configuration is shared via the root `.env` file.

## Environment File Structure

```
Agent-Tech-Ai-Travel-poc/
├── .env                          # Common/shared environment variables
├── .env.example                  # Template for common variables
│
├── chat-service/
│   ├── .env                      # Chat service specific config
│   └── .env.example              # Template
│
├── transport-service/
│   ├── .env                      # Transport service specific config
│   └── .env.example              # Template
│
├── travel-planner-service/
│   ├── .env                      # Planner service specific config
│   └── .env.example              # Template
│
├── sightseeing-service/
│   ├── .env                      # Sightseeing service specific config
│   └── .env.example              # Template
│
├── dining-service/
│   ├── .env                      # Dining service specific config
│   └── .env.example              # Template
│
├── accommodation-service/
│   ├── .env                      # Accommodation service specific config
│   └── .env.example              # Template
│
├── auth-service/
│   ├── .env                      # Auth service specific config
│   └── .env.example              # Template
│
├── user-service/
│   ├── .env                      # User service specific config
│   └── .env.example              # Template
│
├── memory-service/
│   ├── .env                      # Memory service specific config
│   └── .env.example              # Template
│
├── api-gateway/
│   ├── .env                      # Gateway specific config
│   └── .env.example              # Template
│
└── flight-service/
    ├── .env                      # Flight service specific config
    └── .env.example              # Template
```

## API Key Distribution

### Root `.env` - Shared Configuration
These keys are used by **multiple services**:

- `GOOGLE_API_KEY` - Used by: chat, planner, transport, sightseeing, dining
- `JWT_SECRET_KEY` - Used by: auth-service, user-service
- `POSTGRES_PASSWORD` - Used by: all services with database
- `SERVICE_TOKEN` - Inter-service authentication
- `REDIS_URL` - Caching layer

### Service-Specific Keys

#### `chat-service/.env`
```properties
GOOGLE_GEMINI_API_KEY=<key>         # Primary Gemini API
CALENDARIFIC_API_KEY=<key>          # Festival calendar data ✅ MOVED HERE
ABSTRACT_API_KEY=<key>              # Alternative festival calendar ✅ MOVED HERE
LANGSMITH_API_KEY=<optional>        # LLM monitoring
```

#### `transport-service/.env`
```properties
GOOGLE_AI_API_KEY=<key>             # Primary API
GOOGLE_AI_API_KEY_2=<key>           # Quota management
GOOGLE_AI_API_KEY_3=<key>           # Quota management
GOOGLE_AI_API_KEY_4=<key>           # Quota management
GOOGLE_AI_API_KEY_5=<key>           # Quota management
GOOGLE_AI_API_KEY_6=<key>           # Quota management
```

#### Other Services
Each service can have its own specific API keys as needed.

## Docker Compose Integration

Each service in `docker-compose.yml` loads environment variables in order:

```yaml
service-name:
  env_file: 
    - .env                    # Load common variables first
    - ./service-name/.env     # Then load service-specific (can override)
  environment:
    # Explicit variable passing (optional)
    # Variables from env_file are already available
```

### Example: Chat Service
```yaml
chat-service:
  env_file: 
    - .env                         # Common: GOOGLE_API_KEY, POSTGRES_PASSWORD
    - ./chat-service/.env          # Specific: CALENDARIFIC_API_KEY, ABSTRACT_API_KEY
  environment:
    REDIS_URL: redis://redis:6379/0
    GOOGLE_API_KEY: ${GOOGLE_API_KEY}  # From root .env
    # CALENDARIFIC_API_KEY automatically loaded from chat-service/.env
```

## Key Loading Priority

When the same variable is defined in multiple places:

1. **Highest Priority**: `environment:` section in docker-compose.yml
2. **Medium Priority**: Service-specific `.env` file
3. **Lowest Priority**: Root `.env` file

Example:
```
Root .env:           GOOGLE_API_KEY=abc123
Service .env:        GOOGLE_API_KEY=xyz789  ← This wins
docker-compose.yml:  GOOGLE_API_KEY=${GOOGLE_API_KEY}  ← Uses service .env value
```

## Best Practices

### ✅ DO:
- Put **shared keys** in root `.env`
- Put **service-specific keys** in `{service}/.env`
- Keep `.env` files in `.gitignore`
- Always create `.env.example` templates
- Document each key with comments
- Use descriptive variable names

### ❌ DON'T:
- Hardcode secrets in code files
- Commit `.env` files to version control
- Put all keys in root `.env` (breaks isolation)
- Duplicate keys across multiple files (choose one location)

## Security Checklist

✅ All services have their own `.env` files
✅ Root `.env` contains only shared configuration
✅ No hardcoded API keys in source code
✅ All `.env` files are in `.gitignore`
✅ `.env.example` templates provided for all services
✅ Festival API keys moved to `chat-service/.env` (single service usage)
✅ Docker Compose correctly configured to load service .env files

## Recent Changes (February 7, 2026)

**MOVED**: Festival Calendar API keys from root `.env` to `chat-service/.env`
- ✅ `CALENDARIFIC_API_KEY` - Now in chat-service/.env
- ✅ `ABSTRACT_API_KEY` - Now in chat-service/.env

**REASON**: These keys are only used by chat-service for festival date validation

**FILES UPDATED**:
1. `chat-service/.env` - Added festival API keys
2. `chat-service/.env.example` - Added festival API keys template
3. Root `.env` - Removed festival API keys
4. Root `.env.example` - Removed festival API keys section
5. `docker-compose.yml` - Removed explicit festival key references (loaded from service .env)

## Testing Configuration

To verify environment variables are loaded correctly:

```powershell
# Check what variables a service sees
docker-compose exec chat-service env | Select-String "CALENDARIFIC"

# Restart service to reload .env
docker-compose restart chat-service

# Rebuild service (if Dockerfile changed)
docker-compose up -d --build chat-service

# View service logs
docker-compose logs chat-service --tail=50
```

## Troubleshooting

### Problem: "Environment variable not found"
**Solution**: Check loading order (root .env → service .env → docker-compose environment)

### Problem: "Using wrong API key"
**Solution**: Check if key is defined in multiple places, higher priority wins

### Problem: "Service can't read .env file"
**Solution**: Verify `env_file:` directive in docker-compose.yml includes service .env

---

## Summary

✅ **Microservices Pattern**: Each service manages its own configuration
✅ **Shared Config**: Common keys in root `.env`
✅ **Service-Specific**: Unique keys in `{service}/.env`
✅ **Security**: No hardcoded secrets, proper .gitignore
✅ **Documentation**: All templates and examples provided
✅ **Docker Integration**: Correct env_file directives in docker-compose.yml

**Status**: ✅ PRODUCTION READY

---

**Last Updated**: February 7, 2026
**Configuration Pattern**: Service-Specific Environment Files
