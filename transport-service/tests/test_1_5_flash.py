import asyncio
from google import genai
from dotenv import load_dotenv
import os

load_dotenv()
api_key = os.getenv('GOOGLE_AI_API_KEY')

async def test_1_5_flash():
    try:
        client = genai.Client(api_key=api_key)
        response = await client.aio.models.generate_content(
            model='gemini-3.6-flash',
            contents='Say "Hello from gemini-3.6-flash!" in one sentence.'
        )
        
        if response.candidates:
            print('✅ gemini-3.6-flash WORKS!')
            print('Response:', response.candidates[0].content.parts[0].text)
            return True
        else:
            print('❌ No candidates in response')
            return False
    except Exception as e:
        print(f'❌ gemini-3.6-flash FAILED: {e}')
        return False

if __name__ == "__main__":
    result = asyncio.run(test_1_5_flash())
    if result:
        print('\n✅ SUCCESS: gemini-3.6-flash has available quota!')
        print('The transport service should now work.')
    else:
        print('\n❌ FAILED: All models have quota exhausted.')
        print('SOLUTION: Enable billing at https://aistudio.google.com/')
