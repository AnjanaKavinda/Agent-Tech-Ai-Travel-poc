import asyncio
import asyncpg
import socket

async def test():
    print(f"Local hostname: {socket.gethostname()}")
    print(f"Local IP addresses: {socket.gethostbyname_ex(socket.gethostname())}")
    
    # Try without password using trust auth
    print("\n=== Testing with explicit IP ===")
    
    urls_to_try = [
        ('127.0.0.1', 'IPv4 localhost with password'),
        ('::1', 'IPv6 localhost with password'),
        ('host.docker.internal', 'Docker host with password'),
    ]
    
    for host, desc in urls_to_try:
        url = f'postgresql://app:app@{host}:5432/travel'
        print(f"\n{desc}: {url.replace(':app@', ':***@')}")
        try:
            conn = await asyncpg.connect(url, timeout=5)
            print(f"✅ SUCCESS with {desc}!")
            result = await conn.fetchval("SELECT 1")
            print(f"   Query result: {result}")
            await conn.close()
            return True, url
        except asyncpg.InvalidPasswordError as e:
            print(f"❌ Password auth failed: {e}")
        except Exception as e:
            print(f"❌ Connection failed: {type(e).__name__}: {e}")
    
    return False, None

success, url = asyncio.run(test())
if not success:
    print("\n" + "="*60)
    print("All connection attempts failed!")
    print("="*60)
