"""
Test script for Gemini 2.x (google-ai unified SDK)

Usage:
    1. pip install -U google-ai
    2. export GOOGLE_GENAI_API_KEY="your_api_key"
    3. python test_gemini_client.py
"""

import os
import asyncio
import traceback

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None


async def test_gemini_2x():
    """Runs a Gemini 2.x generation test with simple prompt."""
    if not genai:
        print("❌ google-ai SDK not installed. Run: pip install -U google-ai")
        return

    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GOOGLE_GENAI_API_KEY") or os.getenv("GOOGLE_GEMINI_API_KEY")
    if not api_key:
        print("❌ Missing GOOGLE_API_KEY, GOOGLE_GENAI_API_KEY or GOOGLE_GEMINI_API_KEY environment variable.")
        return

    model_name = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
    prompt_content = "Explain how AI works in a few words"

    try:
        # Create client and configuration
        client = genai.Client(api_key=api_key)
        config = types.GenerateContentConfig(temperature=0.1)

        print(f"🚀 Sending request to Gemini model: {model_name}...")
        # Run in background thread (since .generate_content is sync)
        resp = await asyncio.to_thread(
            client.models.generate_content,
            model=model_name,
            contents=[prompt_content],
            config=config
        )

        # Check the response
        text = getattr(resp, "text", None)
        if text:
            print("\n✅ Gemini response text:\n")
            print(text)
        else:
            print("\n⚠️ No text field found in response. Full object:")
            print(dir(resp))

    except Exception as e:
        print("\n❌ Gemini test failed:", e)
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_gemini_2x())
