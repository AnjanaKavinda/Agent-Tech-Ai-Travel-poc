# Quick Reference: Chat Service Logging

## Quick Start

### View Logs
```bash
cd chat-service
python main.py
```

### Expected Startup Output
```
2024-12-29 10:15:30 - chat-service - INFO - ============================================================
2024-12-29 10:15:30 - chat-service - INFO - 🚀 Chat Service Starting Up
2024-12-29 10:15:30 - chat-service - INFO - ============================================================
2024-12-29 10:15:30 - chat-service - INFO - 📊 Database persistence: DISABLED
2024-12-29 10:15:30 - chat-service - INFO - 💾 Memory service: ENABLED
2024-12-29 10:15:30 - chat-service.agents - INFO - 🔧 Initializing rate-limited models...
2024-12-29 10:15:30 - chat-service.factory - INFO - 🔑 Loaded 2 API key(s) for chat model
2024-12-29 10:15:31 - chat-service - INFO - ✅ Chat Service Ready
```

## Log Levels

Change in `main.py` line 6:

```python
# Production (default)
logging.basicConfig(level=logging.INFO)

# Development/Debug
logging.basicConfig(level=logging.DEBUG)

# Errors only
logging.basicConfig(level=logging.WARNING)
```

## Filter Logs

### By Level
```bash
python main.py 2>&1 | grep "INFO"
python main.py 2>&1 | grep "ERROR"
python main.py 2>&1 | grep "WARNING"
```

### By Component
```bash
python main.py 2>&1 | grep "chat-service.agents"
python main.py 2>&1 | grep "chat-service.utility"
python main.py 2>&1 | grep "chat-service.factory"
```

### By Operation
```bash
python main.py 2>&1 | grep "📨 New Message"     # Requests
python main.py 2>&1 | grep "🧠 Searching"       # Memory operations
python main.py 2>&1 | grep "🤖 Invoking"        # Agent calls
python main.py 2>&1 | grep "✅ Request completed" # Completed requests
```

## Common Patterns

### Request Flow
```
📨 New Message Request          → Request received
👤 User: user_id               → User identification
💬 Message: ...                → Message content
🧠 Searching semantic memory   → Memory search
🎯 Extracting trip entities    → Entity extraction
🤖 Invoking multi-agent        → Agent call
✅ Agent response received     → Agent completed
✅ Request completed           → Response sent
```

### Error Tracking
```bash
# Watch for errors in real-time
python main.py 2>&1 | grep -E "(ERROR|WARNING)"
```

### Memory Operations
```
🧠 Searching semantic memory...    → Search start
✅ Found N relevant memories       → Search success
💾 Storing conversation turn...    → Storage start
✅ Memory stored successfully      → Storage success
❌ Memory service error: ...       → Error occurred
```

### API Quota
```
🔑 Loaded N API key(s)            → Keys loaded
⚠️  Key X in cooldown for Ns      → Rate limited
⚠️  All keys rate limited         → Using fallback
```

## Troubleshooting

### No logs appearing
- Check log level (set to DEBUG)
- Verify imports are correct
- Ensure logger is initialized

### Too many logs
- Change level to WARNING (errors only)
- Suppress specific libraries:
  ```python
  logging.getLogger("httpx").setLevel(logging.WARNING)
  ```

### Missing context
- Enable DEBUG level for detailed info
- Check logger names match component

## Test Request

```bash
curl -X POST http://localhost:8006/message \
  -H "Content-Type: application/json" \
  -d '{
    "message": "I want to visit Sri Lanka for 5 days",
    "thread_id": "test001"
  }'
```

Should produce logs showing:
1. Request received
2. Memory search (if enabled)
3. Entity extraction
4. Agent invocation
5. Follow-up generation
6. Response completion

## Log Components

- **chat-service**: Main service (main.py)
- **chat-service.utility**: Helper functions (utility_funcs.py)
- **chat-service.agents**: Multi-agent orchestration (multi_agents.py)
- **chat-service.factory**: Rate-limited models (model_factory.py)

## Documentation

- **LOGGING_IMPLEMENTATION.md**: Complete details
- **LOGGING_COMPLETE.md**: Summary and status

---

**Status**: ✅ Production Ready
