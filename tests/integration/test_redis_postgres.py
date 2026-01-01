#!/usr/bin/env python3
"""
Redis & PostgreSQL Connection Test
===================================
Tests connections to Redis and PostgreSQL to verify configuration.
"""

import asyncio
import sys

async def test_redis():
    """Test Redis connection."""
    print("Testing Redis connection...")
    print("-" * 60)
    
    try:
        from redis import asyncio as aioredis
        
        redis = await aioredis.from_url(
            "redis://localhost:6379",
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )
        
        # Test PING
        pong = await redis.ping()
        if not pong:
            print("❌ Redis PING failed")
            await redis.close()
            return False
        
        print("✅ Redis PING successful")
        
        # Test SET/GET
        test_key = "config_test:connection"
        test_value = "test_successful"
        
        await redis.set(test_key, test_value, ex=10)
        retrieved = await redis.get(test_key)
        
        if retrieved != test_value:
            print(f"❌ Redis SET/GET failed: expected '{test_value}', got '{retrieved}'")
            await redis.close()
            return False
        
        print(f"✅ Redis SET/GET successful")
        
        # Get server info
        info = await redis.info("server")
        print(f"   - Redis version: {info.get('redis_version', 'unknown')}")
        print(f"   - Uptime: {info.get('uptime_in_seconds', 0)} seconds")
        
        # Cleanup
        await redis.delete(test_key)
        await redis.close()
        
        print("✅ Redis connection fully validated")
        return True
        
    except ImportError:
        print("❌ Redis library not installed")
        print("   Install: pip install redis")
        return False
    except ConnectionError as e:
        print(f"❌ Cannot connect to Redis: {e}")
        print("   - Check if Redis is running: docker-compose ps redis")
        print("   - Or start Redis: docker-compose up -d redis")
        return False
    except Exception as e:
        print(f"❌ Redis test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_postgres():
    """Test PostgreSQL connection."""
    print("\nTesting PostgreSQL connection...")
    print("-" * 60)
    
    try:
        import asyncpg
        
        # Try to connect
        conn = await asyncpg.connect(
            "postgresql://app:app@localhost:5432/travel",
            timeout=10
        )
        
        print("✅ PostgreSQL connection established")
        
        # Test query
        result = await conn.fetchval("SELECT 1")
        if result != 1:
            print(f"❌ PostgreSQL query failed: expected 1, got {result}")
            await conn.close()
            return False
        
        print("✅ PostgreSQL query successful")
        
        # Get server version
        version = await conn.fetchval("SELECT version()")
        print(f"   - PostgreSQL: {version.split(',')[0]}")
        
        # Check if database exists and is accessible
        db_name = await conn.fetchval("SELECT current_database()")
        print(f"   - Current database: {db_name}")
        
        # Check if we can create tables (test permissions)
        try:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS config_test (
                    id SERIAL PRIMARY KEY,
                    test_value TEXT
                )
            """)
            await conn.execute("INSERT INTO config_test (test_value) VALUES ($1)", "test")
            count = await conn.fetchval("SELECT COUNT(*) FROM config_test")
            await conn.execute("DROP TABLE config_test")
            print(f"✅ PostgreSQL permissions validated (can create/drop tables)")
        except Exception as e:
            print(f"⚠️  Limited permissions: {e}")
        
        await conn.close()
        
        print("✅ PostgreSQL connection fully validated")
        return True
        
    except ImportError:
        print("❌ asyncpg library not installed")
        print("   Install: pip install asyncpg")
        return False
    except ConnectionRefusedError:
        print("❌ Cannot connect to PostgreSQL: Connection refused")
        print("   - Check if PostgreSQL is running: docker-compose ps user-db")
        print("   - Or start PostgreSQL: docker-compose up -d user-db")
        return False
    except asyncpg.InvalidPasswordError:
        print("❌ PostgreSQL authentication failed")
        print("   - Check username/password in connection URL")
        print("   - Default: postgresql://app:app@localhost:5432/travel")
        return False
    except asyncpg.InvalidCatalogNameError:
        print("❌ Database 'travel' does not exist")
        print("   - Create it: docker exec -it $(docker-compose ps -q user-db) createdb -U app travel")
        return False
    except Exception as e:
        print(f"❌ PostgreSQL test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_service_configs():
    """Test that service .env files are configured correctly."""
    print("\nChecking service configurations...")
    print("-" * 60)
    
    import os
    from pathlib import Path
    
    services = [
        ("chat-service", ["REDIS_URL", "DATABASE_URL"]),
        ("travel-planner-service", ["REDIS_URL", "DATABASE_URL"]),
        ("transport-service", ["REDIS_URL", "DATABASE_URL"]),
        ("dining-service", ["REDIS_URL"]),
        ("user-service", ["REDIS_URL", "DATABASE_URL"]),
    ]
    
    all_good = True
    
    for service_name, required_vars in services:
        service_path = Path(__file__).parent / service_name / ".env"
        
        if not service_path.exists():
            print(f"⚠️  {service_name}: .env file not found")
            all_good = False
            continue
        
        # Read .env file
        env_vars = {}
        with open(service_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    env_vars[key.strip()] = value.strip()
        
        # Check required variables
        missing = []
        for var in required_vars:
            if var not in env_vars or not env_vars[var]:
                missing.append(var)
        
        if missing:
            print(f"❌ {service_name}: Missing variables: {', '.join(missing)}")
            all_good = False
        else:
            # Check URLs format
            issues = []
            if "REDIS_URL" in required_vars:
                redis_url = env_vars.get("REDIS_URL", "")
                if not redis_url.startswith("redis://"):
                    issues.append(f"REDIS_URL should start with 'redis://', got: {redis_url}")
            
            if "DATABASE_URL" in required_vars:
                db_url = env_vars.get("DATABASE_URL", "")
                if not db_url.startswith("postgresql"):
                    issues.append(f"DATABASE_URL should start with 'postgresql', got: {db_url}")
            
            if issues:
                print(f"⚠️  {service_name}: Configuration issues:")
                for issue in issues:
                    print(f"   - {issue}")
                all_good = False
            else:
                print(f"✅ {service_name}: Configuration looks good")
    
    return all_good

async def main():
    print("=" * 60)
    print("REDIS & POSTGRESQL CONNECTION TEST")
    print("=" * 60)
    print()
    
    # Test connections
    redis_ok = await test_redis()
    postgres_ok = await test_postgres()
    config_ok = await test_service_configs()
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST RESULTS SUMMARY")
    print("=" * 60)
    print(f"Redis Connection:      {'✅ OK' if redis_ok else '❌ FAIL'}")
    print(f"PostgreSQL Connection: {'✅ OK' if postgres_ok else '❌ FAIL'}")
    print(f"Service Configs:       {'✅ OK' if config_ok else '⚠️  ISSUES'}")
    print("=" * 60)
    print()
    
    if redis_ok and postgres_ok:
        print("🎉 All connections successful!")
        print("   You can now start your services with confidence.")
        print()
        print("Next steps:")
        print("  1. Start services: docker-compose up -d")
        print("  2. Check logs: docker-compose logs -f")
        print("  3. Test endpoints: Run your integration tests")
        return 0
    else:
        print("⚠️  Some connections failed.")
        print()
        print("Troubleshooting:")
        if not redis_ok:
            print("  Redis:")
            print("    - Start: docker-compose up -d redis")
            print("    - Check: docker-compose ps redis")
            print("    - Logs: docker-compose logs redis")
        if not postgres_ok:
            print("  PostgreSQL:")
            print("    - Start: docker-compose up -d user-db")
            print("    - Check: docker-compose ps user-db")
            print("    - Logs: docker-compose logs user-db")
        print()
        print("See REDIS_POSTGRES_SETUP.md for detailed configuration guide.")
        return 1

if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
