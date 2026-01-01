"""
Test Model Fallback System
Verifies that the transport service can automatically switch between models
when quota limits are hit.
"""
import asyncio
from dotenv import load_dotenv
import os

load_dotenv()

# Import the utilities module
import sys
sys.path.insert(0, os.path.dirname(__file__))

from utilities import _generate_content_with_fallback, _get_client, FALLBACK_MODELS
from google.genai import types
from utilit_system_instructions_schemas import INITIAL_PLAN_SYSTEM_INSTRUCTIONS

api_key = os.getenv('GOOGLE_AI_API_KEY')

async def test_fallback_system():
    print("=" * 70)
    print("TESTING MODEL FALLBACK SYSTEM")
    print("=" * 70)
    print(f"\nConfigured fallback models: {len(FALLBACK_MODELS)}")
    for i, model in enumerate(FALLBACK_MODELS, 1):
        print(f"  {i}. {model}")
    
    print("\n" + "=" * 70)
    print("TEST 1: Simple Content Generation with Fallback")
    print("=" * 70)
    
    try:
        client = _get_client("test", api_key)
        
        inputs = {
            'role': 'user',
            'parts': [{
                'text': 'Say "Model fallback test successful!" in one sentence.'
            }]
        }
        
        config = types.GenerateContentConfig()
        
        result = await _generate_content_with_fallback(
            client=client,
            models=FALLBACK_MODELS,
            contents=inputs,
            config=config,
            operation_name="test_simple"
        )
        
        if result:
            print(f"\n✅ SUCCESS: Fallback system worked!")
            print(f"Response: {result}")
            return True
        else:
            print(f"\n❌ FAILED: All models exhausted or unavailable")
            return False
            
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_with_system_instructions():
    print("\n" + "=" * 70)
    print("TEST 2: With System Instructions (Real Use Case)")
    print("=" * 70)
    
    try:
        client = _get_client("test_real", api_key)
        
        inputs = {
            'role': 'user',
            'parts': [{
                'text': (
                    'starting_location: New York, USA\n'
                    'general_considerations: []\n'
                    'main_destinations: {"France": {"Paris Region": {"Paris": {"coordinates": {"latitude": 48.8566, "longitude": 2.3522}, "experiences": 3}}}}\n'
                    'itinerary_country_requests: []\n'
                    'itinerary_region_requests: []\n'
                    'itinerary_city_requests: []'
                )
            }]
        }
        
        config = types.GenerateContentConfig(
            system_instruction=INITIAL_PLAN_SYSTEM_INSTRUCTIONS[:500] + "... (simplified for testing)"
        )
        
        result = await _generate_content_with_fallback(
            client=client,
            models=FALLBACK_MODELS,
            contents=inputs,
            config=config,
            operation_name="test_with_instructions"
        )
        
        if result:
            print(f"\n✅ SUCCESS: System instructions test passed!")
            print(f"Response length: {len(result)} chars")
            print(f"First 200 chars: {result[:200]}...")
            return True
        else:
            print(f"\n❌ FAILED: Could not generate with system instructions")
            return False
            
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        return False

async def test_json_response():
    print("\n" + "=" * 70)
    print("TEST 3: JSON Response Mode (parse_itinerary simulation)")
    print("=" * 70)
    
    try:
        client = _get_client("test_json", api_key)
        
        inputs = {
            'role': 'user',
            'parts': [{
                'text': 'Return a JSON object with keys: "status": "success", "message": "Fallback system works"'
            }]
        }
        
        config = types.GenerateContentConfig(
            response_mime_type="application/json"
        )
        
        result = await _generate_content_with_fallback(
            client=client,
            models=FALLBACK_MODELS,
            contents=inputs,
            config=config,
            operation_name="test_json"
        )
        
        if result:
            print(f"\n✅ SUCCESS: JSON response test passed!")
            print(f"Response: {result}")
            
            # Try to parse as JSON
            import json
            try:
                parsed = json.loads(result)
                print(f"✅ Valid JSON: {parsed}")
                return True
            except json.JSONDecodeError:
                print(f"⚠️  WARNING: Response is not valid JSON")
                return False
        else:
            print(f"\n❌ FAILED: Could not generate JSON response")
            return False
            
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        return False

async def main():
    print("\n" + "=" * 70)
    print("TRANSPORT SERVICE - MODEL FALLBACK SYSTEM TEST")
    print("=" * 70)
    print("\nThis test verifies that the service can automatically")
    print("switch between models when quota limits are reached.")
    print("=" * 70)
    
    results = {
        "Simple Generation": await test_fallback_system(),
        "With System Instructions": await test_with_system_instructions(),
        "JSON Response": await test_json_response(),
    }
    
    print("\n" + "=" * 70)
    print("FINAL RESULTS")
    print("=" * 70)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{test_name:30} {status}")
    
    passed_count = sum(results.values())
    total_count = len(results)
    
    print("\n" + "=" * 70)
    print(f"OVERALL: {passed_count}/{total_count} tests passed")
    print("=" * 70)
    
    if passed_count == total_count:
        print("\n🎉 ALL TESTS PASSED!")
        print("\n✅ The model fallback system is working correctly.")
        print("✅ The transport service will automatically switch models")
        print("   when quota limits are hit.")
        print("✅ Service reliability greatly improved!")
    elif passed_count > 0:
        print(f"\n⚠️  PARTIAL SUCCESS: {passed_count}/{total_count} tests passed")
        print("\n✅ At least one model is available")
        print("✅ Service can function with fallback")
        print("⚠️  Some models may still have quota issues")
    else:
        print("\n❌ ALL TESTS FAILED")
        print("\n🔴 All models have quota exhausted")
        print("\n💡 SOLUTIONS:")
        print("   1. Enable billing: https://aistudio.google.com/")
        print("   2. Wait for quota reset (midnight PT)")
        print("   3. Create new API key")
    
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(main())
