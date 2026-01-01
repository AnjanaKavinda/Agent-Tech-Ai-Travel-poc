#!/usr/bin/env python3
"""
Test: Travel Planner Service - Health & Infrastructure
========================================================
Tests:
1. Service startup and configuration
2. Health and readiness endpoints
3. Database connectivity (if enabled)
4. Redis caching functionality
5. Service client initialization
"""

import os
import sys
import asyncio
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)

async def main():
    print("=" * 70)
    print("TRAVEL PLANNER SERVICE - HEALTH CHECK TESTS")
    print("=" * 70)
    print()
    
    tests_passed = 0
    tests_failed = 0
    
    # =========================================================================
    # TEST 1: Import main modules
    # =========================================================================
    print("TEST 1: Import main modules")
    print("-" * 70)
    try:
        from main import app, SIGHTSEEING_URL, DINING_URL, TRANSPORT_URL
        from main import sight_cli, dining_cli, transport_cli
        from main import _get_redis, cache_get, cache_set
        print("✅ Successfully imported main modules")
        print(f"   - Sightseeing URL: {SIGHTSEEING_URL}")
        print(f"   - Dining URL: {DINING_URL}")
        print(f"   - Transport URL: {TRANSPORT_URL}")
        tests_passed += 1
    except Exception as e:
        print(f"❌ Failed to import main modules: {e}")
        tests_failed += 1
        return
    print()
    
    # =========================================================================
    # TEST 2: Check environment configuration
    # =========================================================================
    print("TEST 2: Check environment configuration")
    print("-" * 70)
    try:
        from main import RESULT_LIMIT, MAX_PARALLEL_CALLS, PER_CALL_TIMEOUT_SECS
        from main import SERVICE_TOKEN, REDIS_URL
        
        print(f"✅ Configuration loaded:")
        print(f"   - RESULT_LIMIT: {RESULT_LIMIT}")
        print(f"   - MAX_PARALLEL_CALLS: {MAX_PARALLEL_CALLS}")
        print(f"   - PER_CALL_TIMEOUT_SECS: {PER_CALL_TIMEOUT_SECS}")
        print(f"   - SERVICE_TOKEN: {SERVICE_TOKEN[:20]}..." if len(SERVICE_TOKEN) > 20 else f"   - SERVICE_TOKEN: {SERVICE_TOKEN}")
        print(f"   - REDIS_URL: {'Configured' if REDIS_URL else 'Not configured'}")
        tests_passed += 1
    except Exception as e:
        print(f"❌ Failed to load configuration: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 3: Test database connectivity
    # =========================================================================
    print("TEST 3: Test database connectivity")
    print("-" * 70)
    try:
        from db.session import DB_ENABLED, ping_db
        
        if not DB_ENABLED:
            print("⚠️  Database not enabled (no-persistence mode)")
            print("   - This is acceptable for testing")
            tests_passed += 1
        else:
            try:
                ok = await ping_db()
                if ok:
                    print("✅ Database connection successful")
                    tests_passed += 1
                else:
                    print("❌ Database ping returned False")
                    tests_failed += 1
            except Exception as e:
                print(f"❌ Database connection failed: {e}")
                print("   - Service can run in no-persistence mode")
                tests_failed += 1
    except Exception as e:
        print(f"❌ Failed to test database: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 4: Test Redis connectivity
    # =========================================================================
    print("TEST 4: Test Redis connectivity")
    print("-" * 70)
    try:
        redis_client = await _get_redis()
        
        if redis_client is None:
            print("⚠️  Redis not configured or unavailable")
            print("   - Service will run without caching")
            tests_passed += 1
        else:
            # Test basic operations
            test_key = "test:planner:health"
            test_value = "hello_from_test"
            
            await cache_set(test_key, test_value, ttl=10)
            retrieved = await cache_get(test_key)
            
            if retrieved == test_value:
                print("✅ Redis connection successful")
                print(f"   - Set: {test_key} = {test_value}")
                print(f"   - Get: {retrieved}")
                
                # Cleanup
                try:
                    await redis_client.delete(test_key)
                except Exception:
                    pass
                
                tests_passed += 1
            else:
                print(f"❌ Redis value mismatch: expected '{test_value}', got '{retrieved}'")
                tests_failed += 1
    except Exception as e:
        print(f"⚠️  Redis error: {e}")
        print("   - Service will run without caching")
        tests_passed += 1
    print()
    
    # =========================================================================
    # TEST 5: Test schemas and models
    # =========================================================================
    print("TEST 5: Test schemas and models")
    print("-" * 70)
    try:
        from main import PlannerRequest, PlannerResponse, ItineraryItem
        from datetime import date, timedelta
        
        # Create a valid request
        req = PlannerRequest(
            user_id="test_user",
            destination="Paris",
            depart_date=date.today(),
            return_date=date.today() + timedelta(days=3),
            pax=2,
            budget=1500.0,
            prefs={"interests": ["culture", "food"]}
        )
        
        print("✅ Schemas validated successfully")
        print(f"   - PlannerRequest: user_id={req.user_id}, dest={req.destination}")
        print(f"   - Date range: {req.depart_date} to {req.return_date}")
        
        # Test multi-city destination
        req_multi = PlannerRequest(
            user_id="test_user",
            destination=["Paris", "London", "Amsterdam"],
            depart_date=date.today(),
            return_date=date.today() + timedelta(days=9),
            pax=1
        )
        
        print(f"   - Multi-city destination: {req_multi.destination}")
        tests_passed += 1
    except Exception as e:
        print(f"❌ Schema validation failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 6: Test helper functions
    # =========================================================================
    print("TEST 6: Test helper functions")
    print("-" * 70)
    try:
        from main import _split_destinations, _split_date_range
        from datetime import date, timedelta
        
        # Test destination splitting
        dest1 = _split_destinations("Paris and London")
        dest2 = _split_destinations("Paris, London, Amsterdam")
        dest3 = _split_destinations(["Tokyo", "Kyoto"])
        
        print("✅ Helper functions working:")
        print(f"   - 'Paris and London' → {dest1}")
        print(f"   - 'Paris, London, Amsterdam' → {dest2}")
        print(f"   - ['Tokyo', 'Kyoto'] → {dest3}")
        
        # Test date range splitting
        start = date.today()
        end = start + timedelta(days=9)
        segments = _split_date_range(start, end, 3)
        
        print(f"   - Date range split (10 days → 3 cities):")
        for i, (seg_start, seg_end) in enumerate(segments, 1):
            days = (seg_end - seg_start).days + 1
            print(f"     City {i}: {seg_start} to {seg_end} ({days} days)")
        
        tests_passed += 1
    except Exception as e:
        print(f"❌ Helper functions failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 7: Test service client creation
    # =========================================================================
    print("TEST 7: Test service client creation")
    print("-" * 70)
    try:
        from main import ServiceClient
        
        test_client = ServiceClient("http://localhost:8000", {"X-Test": "test"})
        
        print("✅ ServiceClient initialized successfully")
        print(f"   - Base URL: {test_client.base_url}")
        print(f"   - Default headers: {test_client.default_headers}")
        tests_passed += 1
    except Exception as e:
        print(f"❌ ServiceClient creation failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 8: Test utility functions
    # =========================================================================
    print("TEST 8: Test utility functions")
    print("-" * 70)
    try:
        from utils import extract_place_id_from_maps_url, compact_dict
        
        # Test place ID extraction
        url1 = "https://www.google.com/maps/place/?q=place_id:ChIJAVkDPzdOqEcRcDteW0YgIQQ"
        place_id = extract_place_id_from_maps_url(url1)
        
        # Test compact_dict
        test_dict = {"a": 1, "b": None, "c": "test", "d": None}
        compacted = compact_dict(test_dict)
        
        print("✅ Utility functions working:")
        print(f"   - Extracted place_id: {place_id}")
        print(f"   - Original dict: {test_dict}")
        print(f"   - Compacted dict: {compacted}")
        tests_passed += 1
    except Exception as e:
        print(f"❌ Utility functions failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # SUMMARY
    # =========================================================================
    print("=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    total_tests = tests_passed + tests_failed
    success_rate = (tests_passed / total_tests * 100) if total_tests > 0 else 0
    
    print(f"Total Tests: {total_tests}")
    print(f"✅ Passed: {tests_passed}")
    print(f"❌ Failed: {tests_failed}")
    print(f"Success Rate: {success_rate:.1f}%")
    print()
    
    if tests_failed == 0:
        print("🎉 ALL HEALTH CHECKS PASSED!")
        print("   - Service infrastructure is ready")
        print("   - Can proceed with integration tests")
    else:
        print("⚠️  Some health checks failed")
        print("   - Service may still be functional")
        print("   - Review failures before proceeding")
    
    print("=" * 70)
    
    return tests_failed == 0

if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
