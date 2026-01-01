import asyncio
from google import genai
from dotenv import load_dotenv
import os

load_dotenv()
api_key = os.getenv('GOOGLE_AI_API_KEY')

async def test_models():
    client = genai.Client(api_key=api_key)
    
    models_to_test = [
        "gemini-2.0-flash-exp",
        "gemini-exp-1206", 
        "gemini-2.5-flash",
        "gemini-2.5-pro",
    ]
    
    print("=" * 70)
    print("TESTING AVAILABLE GEMINI MODELS")
    print("=" * 70)
    
    results = {}
    
    for model in models_to_test:
        print(f"\nTesting: {model}")
        try:
            response = await client.aio.models.generate_content(
                model=model,
                contents='Say "Hello!" in one word.'
            )
            
            if response.candidates:
                text = response.candidates[0].content.parts[0].text
                print(f"  ✅ SUCCESS: {text.strip()}")
                results[model] = "AVAILABLE"
            else:
                print(f"  ❌ No candidates in response")
                results[model] = "NO_RESPONSE"
                
        except Exception as e:
            error_str = str(e)
            if "404" in error_str or "NOT_FOUND" in error_str:
                print(f"  ❌ Model not found/not supported")
                results[model] = "NOT_FOUND"
            elif "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                if "limit: 0" in error_str:
                    print(f"  ❌ QUOTA EXHAUSTED (0 available)")
                else:
                    print(f"  ❌ QUOTA EXHAUSTED (used up daily limit)")
                results[model] = "QUOTA_EXHAUSTED"
            else:
                print(f"  ❌ Error: {error_str[:100]}")
                results[model] = "ERROR"
    
    print("\n" + "=" * 70)
    print("RESULTS SUMMARY")
    print("=" * 70)
    
    available = [m for m, s in results.items() if s == "AVAILABLE"]
    exhausted = [m for m, s in results.items() if s == "QUOTA_EXHAUSTED"]
    not_found = [m for m, s in results.items() if s == "NOT_FOUND"]
    
    if available:
        print(f"\n✅ AVAILABLE MODELS ({len(available)}):")
        for model in available:
            print(f"   - {model}")
        print("\n🎉 SERVICE CAN USE THESE MODELS!")
    else:
        print(f"\n❌ NO MODELS AVAILABLE")
    
    if exhausted:
        print(f"\n⏰ QUOTA EXHAUSTED ({len(exhausted)}):")
        for model in exhausted:
            print(f"   - {model}")
        print("   → Resets at midnight Pacific Time")
    
    if not_found:
        print(f"\n🚫 NOT FOUND/SUPPORTED ({len(not_found)}):")
        for model in not_found:
            print(f"   - {model}")
    
    print("\n" + "=" * 70)
    
    if not available:
        print("\n🔴 CRITICAL: No models available!")
        print("\n💡 SOLUTIONS:")
        print("   1. Enable billing: https://aistudio.google.com/")
        print("   2. Wait for quota reset (midnight PT)")
        print("   3. Create new API key: https://aistudio.google.com/apikey")
        print("=" * 70)
        return False
    else:
        print(f"\n✅ SUCCESS: Service can use: {available[0]}")
        print("=" * 70)
        return True

if __name__ == "__main__":
    result = asyncio.run(test_models())
