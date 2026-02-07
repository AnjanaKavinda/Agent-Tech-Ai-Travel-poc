"""
Test script to diagnose chat-service multi_agents import issue
"""
import sys
import traceback
from pathlib import Path

# Add chat-service to path
sys.path.insert(0, str(Path(__file__).parent))

print("=" * 60)
print("🔍 Diagnosing Multi-Agents Import Issue")
print("=" * 60)

# Test 1: Check if .env file exists and has required keys
print("\n1️⃣  Checking .env file...")
env_path = Path(__file__).parent / '.env'
if env_path.exists():
    print(f"✅ .env file found: {env_path}")
    with open(env_path) as f:
        content = f.read()
        if 'GOOGLE_GEMINI_API_KEY' in content:
            print("✅ GOOGLE_GEMINI_API_KEY found in .env")
        else:
            print("❌ GOOGLE_GEMINI_API_KEY NOT found in .env")
else:
    print(f"❌ .env file NOT found: {env_path}")

# Test 2: Try to import dependencies
print("\n2️⃣  Checking dependencies...")
try:
    import langchain_core
    print("✅ langchain_core installed")
except ImportError as e:
    print(f"❌ langchain_core NOT installed: {e}")

try:
    import langchain_google_genai
    print("✅ langchain_google_genai installed")
except ImportError as e:
    print(f"❌ langchain_google_genai NOT installed: {e}")

try:
    import langgraph
    print("✅ langgraph installed")
except ImportError as e:
    print(f"❌ langgraph NOT installed: {e}")

try:
    import langmem
    print("✅ langmem installed")
except ImportError as e:
    print(f"❌ langmem NOT installed: {e}")

# Test 3: Try to import local modules
print("\n3️⃣  Checking local modules...")
try:
    import agent_tools
    print("✅ agent_tools.py imported")
except Exception as e:
    print(f"❌ agent_tools.py import failed: {e}")
    traceback.print_exc()

try:
    import agent_prompts_schemas
    print("✅ agent_prompts_schemas.py imported")
except Exception as e:
    print(f"❌ agent_prompts_schemas.py import failed: {e}")
    traceback.print_exc()

try:
    import utility_funcs
    print("✅ utility_funcs.py imported")
except Exception as e:
    print(f"❌ utility_funcs.py import failed: {e}")
    traceback.print_exc()

# Test 4: Try to import multi_agents
print("\n4️⃣  Attempting to import multi_agents...")
try:
    import multi_agents
    print("✅ multi_agents.py imported successfully!")
    
    # Check if invoke_agent exists
    if hasattr(multi_agents, 'invoke_agent'):
        print("✅ invoke_agent function found")
    else:
        print("❌ invoke_agent function NOT found")
        
except Exception as e:
    print(f"❌ multi_agents.py import FAILED")
    print(f"\nError Type: {type(e).__name__}")
    print(f"Error Message: {e}")
    print("\nFull Traceback:")
    traceback.print_exc()

print("\n" + "=" * 60)
print("🏁 Diagnosis Complete")
print("=" * 60)
