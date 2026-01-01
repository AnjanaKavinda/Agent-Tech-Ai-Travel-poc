"""
Test Gemini API Connection for Transport Service

This script tests if the Gemini API key is working correctly.
"""

import os
import sys
from dotenv import load_dotenv

# Load from transport-service .env
env_path = "transport-service/.env"
if os.path.exists(env_path):
    load_dotenv(env_path)
    print(f"✅ Loaded .env from: {env_path}")
else:
    load_dotenv()
    print(f"⚠️  {env_path} not found, using system .env")

# Check API keys
api_key = os.getenv("GOOGLE_AI_API_KEY")
api_key_1 = os.getenv("API_KEY_1")

print("\n" + "="*80)
print("API KEY STATUS")
print("="*80)
print(f"GOOGLE_AI_API_KEY present: {bool(api_key)}")
if api_key:
    print(f"GOOGLE_AI_API_KEY (first 20 chars): {api_key[:20]}...")
    print(f"GOOGLE_AI_API_KEY (length): {len(api_key)} characters")

print(f"\nAPI_KEY_1 present: {bool(api_key_1)}")
if api_key_1:
    print(f"API_KEY_1 (first 20 chars): {api_key_1[:20]}...")

# If no key found
if not api_key and not api_key_1:
    print("\n❌ No API key found!")
    print("   Please set GOOGLE_AI_API_KEY in transport-service/.env")
    sys.exit(1)

# Use whichever key is available
test_key = api_key_1 or api_key

print("\n" + "="*80)
print("TESTING GEMINI API")
print("="*80)

try:
    from google import genai
    print("✅ google-genai package imported successfully")
    
    # Create client
    print(f"\nCreating Gemini client...")
    client = genai.Client(api_key=test_key)
    print("✅ Gemini client created successfully")
    
    # Test simple generation
    print(f"\nTesting API call with model: gemini-2.0-flash-exp")
    print("Sending prompt: 'Say hello world'")
    
    response = client.models.generate_content(
        model='gemini-2.0-flash-exp',
        contents='Say hello world'
    )
    
    print(f"✅ API call successful!")
    print(f"\nResponse text: {response.text}")
    
    # Test with grounded search (if that's the issue)
    print("\n" + "="*80)
    print("TESTING WITH GOOGLE SEARCH GROUNDING")
    print("="*80)
    
    from google.genai.types import GoogleSearch, Tool
    grounding_tool = Tool(google_search=GoogleSearch())
    
    print("Testing grounded search query...")
    response = client.models.generate_content(
        model='gemini-2.0-flash-exp',
        contents='What are the top tourist attractions in Paris?',
        config={"tools": [grounding_tool]}
    )
    
    print(f"✅ Grounded search successful!")
    print(f"\nResponse text (first 200 chars): {response.text[:200]}...")
    
    print("\n" + "="*80)
    print("✅ ALL TESTS PASSED!")
    print("="*80)
    print("\n✨ Gemini API is working correctly!")
    print("   The issue must be in the transport service code itself.")
    print("\n💡 Next steps:")
    print("   1. Check the transport service console for detailed error logs")
    print("   2. Look for exceptions in run_all_initial_funcs()")
    print("   3. Add more debug logging to utilities.py")
    print("   4. Check if the prompt/request format is correct")
    
except ImportError as e:
    print(f"\n❌ Import Error: {str(e)}")
    print("\n💡 Install required package:")
    print("   pip install google-genai")
    sys.exit(1)
    
except Exception as e:
    error_str = str(e)
    print(f"\n❌ Error: {error_str}")
    
    # Analyze common errors
    print("\n🔍 Error Analysis:")
    if "API_KEY" in error_str.upper() or "PERMISSION" in error_str.upper():
        print("   ⚠️  API Key issue:")
        print("      - Key might be invalid")
        print("      - Key might not have proper permissions")
        print("      - Key might be for wrong project")
        
    elif "QUOTA" in error_str.upper() or "RATE" in error_str.upper():
        print("   ⚠️  Quota/Rate limit issue:")
        print("      - API quota might be exceeded")
        print("      - Too many requests")
        print("      - Need to wait or upgrade quota")
        
    elif "MODEL" in error_str.upper() or "NOT_FOUND" in error_str.upper():
        print("   ⚠️  Model issue:")
        print("      - Model name might be incorrect")
        print("      - Model might not be available in your region")
        print("      - Try a different model like 'gemini-1.5-flash'")
        
    elif "TIMEOUT" in error_str.upper():
        print("   ⚠️  Timeout issue:")
        print("      - Request is taking too long")
        print("      - Network connectivity issues")
        print("      - Server might be slow")
    
    else:
        print("   ⚠️  Unknown error - see full traceback below")
    
    print("\n📋 Full traceback:")
    import traceback
    traceback.print_exc()
    
    sys.exit(1)
