# Transport Service LLM Issue - Diagnosis & Fix

## 🔴 Current Issue

**Error:** `502 Bad Gateway - downstream_error: could not generate high-level itinerary`

**Root Cause:** The `run_all_initial_funcs()` function in `utilities.py` is returning `None` for `high_level_itinerary`, which causes the code at line 555-559 in `main.py` to raise an HTTPException.

## 🔍 Code Analysis

### Where the Error is Raised (`main.py` lines 555-559):
```python
if not high_level_itinerary:
    logger.error("LLM failed to produce high-level itinerary (user=%s)", user_id)
    raise HTTPException(
        status_code=502,
        detail="downstream_error: could not generate high-level itinerary"
    )
```

### API Key Configuration (`utilities.py` lines 26-32):
```python
api_key_1 = os.getenv('API_KEY_1')
api_key_2 = os.getenv('API_KEY_2')
api_key_3 = os.getenv('API_KEY_3')
api_key_4 = os.getenv('API_KEY_4')
api_key_5 = os.getenv('API_KEY_5')
api_key_6 = os.getenv('API_KEY_6')
```

### Gemini Client Factory (`utilities.py` lines 72-78):
```python
def _make_client(api_key: Optional[str]):
    # Fallback to a single key if per-slot keys aren't set
    if not api_key:
        api_key = os.getenv("GOOGLE_AI_API_KEY")  # ✅ This is set!
    if not api_key:
        raise ValueError("Missing Google AI API key...")
    return genai.Client(api_key=api_key)
```

## ✅ API Keys Are Present

From checking `transport-service/.env`:
```
GOOGLE_MAPS_API_KEY=AIzaSyBXEfAVURX035W7vTT_9OnCgwdNYrIFols
GOOGLE_AI_API_KEY=AIzaSyAyZ8atNeN7ERLpZ9RkLyWEW3yaebUx7GY
```

The `GOOGLE_AI_API_KEY` is properly configured, and the code has a fallback to use it.

## 🤔 Possible Causes

Since the API key is present, the LLM call itself must be failing. Possible reasons:

### 1. **Actual LLM API Failure**
- The Gemini API call is timing out
- The API key has exceeded quota
- The API key doesn't have proper permissions
- The model name is incorrect
- The prompt is malformed

### 2. **Exception Being Swallowed**
- The code might be catching exceptions and returning `None`
- Need to check `run_all_initial_funcs()` implementation

### 3. **Grounded Search Not Configured**
- The code uses `GoogleSearch()` for grounding
- This might require additional configuration
- Lines 42-43 in utilities.py:
  ```python
  grounding_tool = types.Tool(google_search=GoogleSearch())
  ```

## 🔧 Debugging Steps

### Step 1: Check Service Logs
The service must be printing detailed error logs. We need to see them.

**If running locally (which you mentioned):**
```powershell
# Find the process
Get-Process | Where-Object {$_.ProcessName -like "*python*"}

# Or check where it's running from
# Look for console output or log files
```

### Step 2: Add Detailed Logging
Add more logging to `utilities.py` in the `run_all_initial_funcs()` function to see exactly where it fails.

### Step 3: Test Gemini API Directly
Create a simple test script:

```python
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GOOGLE_AI_API_KEY")
print(f"API Key present: {bool(api_key)}")
print(f"API Key (first 10 chars): {api_key[:10] if api_key else 'MISSING'}")

try:
    client = genai.Client(api_key=api_key)
    print("✅ Client created successfully")
    
    # Try a simple generation
    response = client.models.generate_content(
        model='gemini-2.0-flash-exp',
        contents='Say hello world'
    )
    print(f"✅ API call successful: {response.text}")
    
except Exception as e:
    print(f"❌ Error: {str(e)}")
    import traceback
    traceback.print_exc()
```

Save as `test_gemini_api.py` in transport-service folder and run it.

## 🎯 Quick Fix Options

### Option 1: Check the Running Service Console
Since you mentioned services are running locally, check the console/terminal where transport-service is running. It should show detailed error logs explaining why the LLM call failed.

### Option 2: Restart the Service
After fixing the API key issue earlier, the service might need a restart to pick up the new configuration:

```powershell
# Stop the current service (find the process and kill it)
# Or if using a script, stop it

# Then restart
cd transport-service
python main.py
```

### Option 3: Add a Test API Key Slot
Add these to `transport-service/.env`:
```
API_KEY_1=AIzaSyAyZ8atNeN7ERLpZ9RkLyWEW3yaebUx7GY
API_KEY_2=AIzaSyAyZ8atNeN7ERLpZ9RkLyWEW3yaebUx7GY
API_KEY_3=AIzaSyAyZ8atNeN7ERLpZ9RkLyWEW3yaebUx7GY
API_KEY_4=AIzaSyAyZ8atNeN7ERLpZ9RkLyWEW3yaebUx7GY
API_KEY_5=AIzaSyAyZ8atNeN7ERLpZ9RkLyWEW3yaebUx7GY
API_KEY_6=AIzaSyAyZ8atNeN7ERLpZ9RkLyWEW3yaebUx7GY
```

Then restart the service.

### Option 4: Enable Debug Logging
Set in `transport-service/.env`:
```
LOG_LEVEL=DEBUG
```

This will show much more detailed logging including the actual LLM requests and responses.

## 📋 What To Do Next

**Immediate actions:**

1. **Find and check the service console output** - This is the fastest way to see what's actually failing

2. **Test the API key directly** - Run the test script above to verify the key works

3. **Add API_KEY_1 through API_KEY_6** to the .env file

4. **Set LOG_LEVEL=DEBUG** and restart the service

5. **Check if the service console shows any errors** about:
   - Model not found
   - Quota exceeded
   - Permission denied
   - Timeout
   - Invalid request format

## 💡 Expected Output

When working correctly, the service should log something like:
```
INFO: Started generation of high-level itinerary
INFO: LLM call succeeded, parsing response
INFO: High-level itinerary generated with X segments
```

When failing, it might show:
```
ERROR: LLM call failed: <actual error message>
ERROR: Failed to parse LLM response
ERROR: Model 'gemini-2.0-flash-exp' not found
ERROR: Quota exceeded for API key
```

## 🔍 Where to Look in Code

**Key files to investigate:**
1. `transport-service/utilities.py` - Look for `run_all_initial_funcs()` implementation
2. Look for where the actual LLM call is made
3. Check exception handling - is it silently catching errors?

**Search for:**
```python
# Find where high_level_itinerary is generated
grep -n "high_level_itinerary =" transport-service/utilities.py

# Find LLM generation calls
grep -n "generate_content\|models.generate" transport-service/utilities.py
```

---

**Next Step:** Please check the console output where transport-service is running. That will show us the actual error message from the LLM API call.
