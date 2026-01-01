import asyncio
import asyncpg

async def test():
    # Try different connection methods
    urls = [
        'postgresql://app@localhost:5432/travel',  # No password (trust auth)
        'postgresql://app:app@localhost:5432/travel',  # With password
    ]
    
    for i, url in enumerate(urls, 1):
        print(f"\nAttempt {i}: {url.replace(':app@', ':***@')}")
        try:
            conn = await asyncpg.connect(url)
            print("✅ Connected!")
            result = await conn.fetchval("SELECT 1")
            print(f"✅ Query result: {result}")
            user = await conn.fetchval("SELECT current_user")
            db = await conn.fetchval("SELECT current_database()")
            print(f"✅ User: {user}, Database: {db}")
            await conn.close()
            print("✅ SUCCESS - This connection works!")
            return True
        except Exception as e:
            print(f"❌ Error: {e}")
    
    return False

asyncio.run(test())
