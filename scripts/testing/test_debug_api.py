#!/usr/bin/env python3
"""Quick debug test to check API response structure"""

import requests
import json

CHAT_SERVICE_URL = "http://localhost:8080/chat/message"

payload = {
    "message": "I want to visit Sri Lanka for 4 days. I love wildlife and national parks.",
    "user_id": "debug_user",
    "thread_id": "debug_thread"
}

print("📤 Sending request...")
print(f"URL: {CHAT_SERVICE_URL}")
print(f"Payload: {json.dumps(payload, indent=2)}")

try:
    response = requests.post(CHAT_SERVICE_URL, json=payload, timeout=60)
    print(f"\n✅ Status Code: {response.status_code}")
    print(f"Headers: {dict(response.headers)}")
    
    if response.status_code == 200:
        result = response.json()
        print(f"\n📦 Response Keys: {list(result.keys())}")
        print(f"\n📄 Full Response:")
        print(json.dumps(result, indent=2, ensure_ascii=False)[:1000])
    else:
        print(f"\n❌ Error Response:")
        print(response.text[:500])
        
except Exception as e:
    print(f"\n❌ Exception: {e}")
    import traceback
    traceback.print_exc()
