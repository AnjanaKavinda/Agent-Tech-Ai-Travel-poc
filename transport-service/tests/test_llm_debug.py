"""
Transport Service LLM Debugging Script
Tests each LLM function individually to identify where the failure occurs
"""
import asyncio
import json
import os
import sys
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Check API keys
api_key = os.getenv('GOOGLE_AI_API_KEY')
print("=" * 70)
print("STEP 1: Environment Check")
print("=" * 70)
print(f"GOOGLE_AI_API_KEY present: {bool(api_key)}")
if api_key:
    print(f"API Key (first 10 chars): {api_key[:10]}...")
    print(f"API Key length: {len(api_key)}")
else:
    print("❌ ERROR: No API key found!")
    sys.exit(1)

print("\n" + "=" * 70)
print("STEP 2: Import Test")
print("=" * 70)

try:
    from google.genai import types
    from google import genai
    print("✅ Successfully imported Google Gemini SDK")
except ImportError as e:
    print(f"❌ Failed to import Gemini SDK: {e}")
    sys.exit(1)

print("\n" + "=" * 70)
print("STEP 3: Client Creation Test")
print("=" * 70)

try:
    client = genai.Client(api_key=api_key)
    print("✅ Successfully created Gemini client")
except Exception as e:
    print(f"❌ Failed to create client: {e}")
    sys.exit(1)

print("\n" + "=" * 70)
print("STEP 4: Simple API Call Test")
print("=" * 70)

async def test_simple_call():
    """Test a simple Gemini API call"""
    try:
        response = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents="Say 'Hello, API is working!' in one sentence.",
        )
        
        if response.candidates:
            text = response.candidates[0].content.parts[0].text
            print(f"✅ Simple API call successful!")
            print(f"Response: {text}")
            return True
        else:
            print(f"❌ No candidates in response")
            print(f"Response: {response}")
            return False
    except Exception as e:
        print(f"❌ Simple API call failed: {e}")
        print(f"Error type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        return False

print("\n" + "=" * 70)
print("STEP 5: JSON Response Test")
print("=" * 70)

async def test_json_response():
    """Test JSON response mode"""
    inputs = {
        'role': 'user',
        'parts': [{
            'text': 'Return a JSON object with a single key "status" and value "working"'
        }]
    }
    
    try:
        response = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            )
        )
        
        if response.candidates:
            text = response.candidates[0].content.parts[0].text
            print(f"✅ JSON API call successful!")
            print(f"Response: {text}")
            parsed = json.loads(text)
            print(f"Parsed JSON: {parsed}")
            return True
        else:
            print(f"❌ No candidates in response")
            return False
    except Exception as e:
        print(f"❌ JSON API call failed: {e}")
        import traceback
        traceback.print_exc()
        return False

print("\n" + "=" * 70)
print("STEP 6: Test with System Instructions")
print("=" * 70)

async def test_with_system_instructions():
    """Test with system instructions (like the real function)"""
    system_instruction = """
    You are a travel planning assistant. Generate a JSON response with the following structure:
    {
        "status": "success",
        "message": "System instructions are working"
    }
    """
    
    inputs = {
        'role': 'user',
        'parts': [{
            'text': 'Acknowledge that system instructions are working.'
        }]
    }
    
    try:
        response = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=system_instruction,
            )
        )
        
        if response.candidates:
            text = response.candidates[0].content.parts[0].text
            print(f"✅ System instructions test successful!")
            print(f"Response: {text}")
            return True
        else:
            print(f"❌ No candidates in response")
            return False
    except Exception as e:
        print(f"❌ System instructions test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

print("\n" + "=" * 70)
print("STEP 7: Test get_initial_plan Function")
print("=" * 70)

async def test_get_initial_plan():
    """Test the actual get_initial_plan function from utilities"""
    try:
        from utilit_system_instructions_schemas import INITIAL_PLAN_SYSTEM_INSTRUCTIONS
        from google.genai.types import GoogleSearch
        grounding_tool = types.Tool(google_search=GoogleSearch())
        
        starting_location = "New York, USA"
        main_destinations = {
            "France": {
                "Paris Region": {
                    "Paris": {
                        "coordinates": {"latitude": 48.8566, "longitude": 2.3522},
                        "experiences": 5
                    }
                }
            }
        }
        general_considerations = ["Family friendly", "Budget conscious"]
        
        inputs = {
            'role': 'user',
            'parts': [{
                'text': (
                    f"starting_location: {starting_location}\n"
                    f"general_considerations: {general_considerations}\n"
                    f"main_destinations: {main_destinations}\n"
                    f"itinerary_country_requests: []\n"
                    f"itinerary_region_requests: []\n"
                    f"itinerary_city_requests: []"
                )
            }]
        }
        
        print("Testing with model: gemini-2.5-flash")
        response = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                system_instruction=INITIAL_PLAN_SYSTEM_INSTRUCTIONS,
                tools=[grounding_tool]
            )
        )
        
        if response.candidates:
            generated_plan = response.candidates[0].content.parts[0].text
            print(f"✅ get_initial_plan simulation successful!")
            print(f"Response length: {len(generated_plan)} chars")
            print(f"First 500 chars: {generated_plan[:500]}...")
            return True
        else:
            print(f"❌ No candidates in response")
            print(f"Response object: {response}")
            return False
            
    except Exception as e:
        print(f"❌ get_initial_plan simulation failed: {e}")
        print(f"Error type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        return False

print("\n" + "=" * 70)
print("STEP 8: Test parse_initial_high_level_itinerary Function")
print("=" * 70)

async def test_parse_itinerary():
    """Test the parse_initial_high_level_itinerary function"""
    try:
        from utilit_system_instructions_schemas import PARSE_INITIAL_HIGH_LEVEL_ITINERARY_SYSTEM_INSTRUCTIONS
        
        user_origin = "New York, USA"
        itinerary = "Sample itinerary text for testing"
        id_dict = {
            "countries": [
                {
                    "id": "country_1",
                    "name": "France",
                    "regions": [
                        {
                            "id": "region_1",
                            "name": "Paris Region",
                            "cities": [
                                {
                                    "id": "city_1",
                                    "name": "Paris",
                                    "experiences": []
                                }
                            ]
                        }
                    ]
                }
            ]
        }
        
        inputs = {
            'role': 'user',
            'parts': [{
                'text': (
                    f"user_origin: {user_origin}\n"
                    f"raw_itinerary_details: {itinerary}\n"
                    f"city_ids_map: {id_dict}"
                )
            }]
        }
        
        print("Testing with model: gemini-2.5-flash")
        response = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=inputs,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=PARSE_INITIAL_HIGH_LEVEL_ITINERARY_SYSTEM_INSTRUCTIONS,
            )
        )
        
        if response.candidates:
            text_response = response.candidates[0].content.parts[0].text
            print(f"✅ parse_initial_high_level_itinerary simulation successful!")
            print(f"Response: {text_response[:500]}...")
            parsed = json.loads(text_response)
            print(f"Parsed JSON keys: {list(parsed.keys())}")
            return True
        else:
            print(f"❌ No candidates in response")
            return False
            
    except Exception as e:
        print(f"❌ parse_initial_high_level_itinerary simulation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

# Run all tests
async def run_all_tests():
    print("\n" + "=" * 70)
    print("RUNNING ALL ASYNC TESTS")
    print("=" * 70)
    
    results = {
        "Simple Call": await test_simple_call(),
        "JSON Response": await test_json_response(),
        "System Instructions": await test_with_system_instructions(),
        "get_initial_plan": await test_get_initial_plan(),
        "parse_itinerary": await test_parse_itinerary(),
    }
    
    print("\n" + "=" * 70)
    print("TEST RESULTS SUMMARY")
    print("=" * 70)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name:30} {status}")
    
    total_pass = sum(results.values())
    total_tests = len(results)
    
    print("\n" + "=" * 70)
    print(f"OVERALL: {total_pass}/{total_tests} tests passed")
    print("=" * 70)
    
    if total_pass == total_tests:
        print("\n✅ ALL TESTS PASSED! LLM integration is working correctly.")
        print("\nNext steps:")
        print("1. The issue might be in the service logic, not the LLM calls")
        print("2. Check the request data being passed to run_all_initial_funcs()")
        print("3. Add detailed logging to handle_first_time_call() function")
    else:
        print(f"\n❌ {total_tests - total_pass} test(s) failed. LLM integration has issues.")
        print("\nPossible causes:")
        print("1. API key invalid or expired")
        print("2. Quota exceeded")
        print("3. Model name incorrect")
        print("4. Network/connectivity issues")

if __name__ == "__main__":
    asyncio.run(run_all_tests())
