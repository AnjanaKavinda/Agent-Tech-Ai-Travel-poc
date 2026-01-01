# API Key Loading Fix - December 26, 2025

## Issue: "400 API Key not found" Runtime Error

### Problem
After fixing the import errors, the chat service was still failing at runtime with:
```
google.api_core.exceptions.InvalidArgument: 400 API Key not found. Please pass a valid API key.
```

### Root Cause
The `.env` file was not being loaded correctly when running from PyCharm debugger or from different working directories. Both `model_factory.py` and `multi_agents.py` were using `load_dotenv()` without an explicit path, which depends on the current working directory.

### Solution Applied

#### 1. **model_factory.py** - Explicit .env Path
```python
# Before:
from dotenv import load_dotenv
load_dotenv()

# After:
from pathlib import Path
from dotenv import load_dotenv
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)
```

#### 2. **multi_agents.py** - Explicit .env Path
```python
# Before:
from dotenv import load_dotenv
load_dotenv()  # loads .env

# After:
from pathlib import Path
from dotenv import load_dotenv
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)
```

#### 3. **model_factory.py** - Added Debug Output
```python
def _load_keys(self, base_key_name: str) -> List[str]:
    # ... key loading logic ...
    
    # Debug: Print first 10 chars of each key
    print(f"🔍 Debug: Loaded {len(keys)} key(s) for {base_key_name}: {[k[:10]+'...' if len(k) > 10 else k for k in keys]}")
    
    return keys
```

```python
# Before creating model
print(f"🔍 Creating {model_type} model with key: {selected_key[:10] if selected_key else 'NONE'}... (length: {len(selected_key) if selected_key else 0})")

if not selected_key or len(selected_key) < 10:
    raise ValueError(f"Invalid API key for {model_type}: key is None or too short")
```

### Verification

**Test Command:**
```bash
python -c "from multi_agents import model_chat; print('SUCCESS')"
```

**Expected Output:**
```
🔍 Debug: Loaded 1 key(s) for chat: ['AIzaSyBIqE...']
🔑 Loaded 1 API key(s) for chat model
🔍 Creating chat model with key: AIzaSyBIqE... (length: 39)
🔍 Debug: Loaded 1 key(s) for exp: ['AIzaSyBIqE...']
🔑 Loaded 1 API key(s) for exp model
🔍 Creating exp model with key: AIzaSyBIqE... (length: 39)
🔍 Debug: Loaded 1 key(s) for itin: ['AIzaSyBIqE...']
🔑 Loaded 1 API key(s) for itin model
🔍 Creating itin model with key: AIzaSyBIqE... (length: 39)
🔍 Debug: Loaded 1 key(s) for sum: ['AIzaSyBIqE...']
🔑 Loaded 1 API key(s) for sum model
🔍 Creating sum model with key: AIzaSyBIqE... (length: 39)
SUCCESS
```

### Impact

✅ **Fixed**: API key now loads correctly regardless of working directory  
✅ **Fixed**: PyCharm debugger can now run the service  
✅ **Fixed**: All 4 models (chat, exp, itin, sum) get valid API keys  
✅ **Added**: Debug output to verify key loading  

### Files Modified

1. ✅ `chat-service/model_factory.py`
   - Line 13: Added `from pathlib import Path`
   - Lines 17-18: Explicit .env path loading
   - Lines 84-87: Added debug output for loaded keys
   - Lines 211-214: Added key validation before model creation

2. ✅ `chat-service/multi_agents.py`
   - Line 2: Added `from pathlib import Path`
   - Lines 19-20: Explicit .env path loading

### Environment Variable Structure

The `.env` file should contain:
```bash
GOOGLE_GEMINI_API_KEY=AIzaSy... # 39 characters, starts with AIzaSy
```

The factory supports multiple keys:
- `GOOGLE_GEMINI_API_KEY` - Primary key (used by all 4 models)
- `GOOGLE_GEMINI_API_KEY_2` through `_6` - Alternate keys for quota management
- `chat`, `exp`, `itin`, `sum` - Model-specific keys (optional)

### Next Steps

1. ✅ Restart chat service from PyCharm
2. ✅ Test request: "Add Nuwara Eliya and Anuradhapura"
3. ✅ Verify real agent response (not stub)
4. ⚠️ Optional: Remove debug print statements after verification

---

**Status**: ✅ COMPLETE - API keys loading correctly  
**Date**: December 26, 2025  
**Branch**: bugfix/database-update-lahiru
