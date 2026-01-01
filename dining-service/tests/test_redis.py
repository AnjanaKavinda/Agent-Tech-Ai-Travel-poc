"""
Test Redis connection from Python
"""
import asyncio
from redis import asyncio as redis_async

async def test_redis():
    print("Testing Redis connection...")
    print("=" * 60)
    
    redis_url = "redis://localhost:6379/4"
    print(f"Connecting to: {redis_url}")
    
    try:
        # Create Redis client
        redis_client = redis_async.from_url(redis_url, decode_responses=True)
        print("✓ Redis client created")
        
        # Test ping
        result = await redis_client.ping()
        print(f"✓ PING response: {result}")
        
        # Test set/get
        await redis_client.set("test_key", "test_value")
        print("✓ SET operation successful")
        
        value = await redis_client.get("test_key")
        print(f"✓ GET operation successful: {value}")
        
        # Clean up
        await redis_client.delete("test_key")
        await redis_client.close()
        print("✓ Connection closed")
        
        print("=" * 60)
        print("✅ All Redis tests passed!")
        
    except Exception as e:
        print(f"✗ Error: {type(e).__name__}: {e}")
        print("=" * 60)
        print("❌ Redis connection failed")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_redis())
