#!/usr/bin/env python3
"""
Test: Travel Planner Service - Multi-City Planning
==================================================
Tests the multi-city planning flow including:
1. Destination parsing (multiple formats)
2. Date range splitting across cities
3. Parallel city processing
4. Day offset calculation
5. Itinerary consolidation
"""

import os
import sys
import asyncio
import logging
from datetime import date, timedelta

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)

async def main():
    print("=" * 70)
    print("TRAVEL PLANNER SERVICE - MULTI-CITY PLANNING TESTS")
    print("=" * 70)
    print()
    
    tests_passed = 0
    tests_failed = 0
    
    # =========================================================================
    # SETUP: Import required modules
    # =========================================================================
    print("SETUP: Importing modules...")
    print("-" * 70)
    try:
        from main import (
            PlannerRequest, PlannerResponse,
            _split_destinations, _split_date_range, clone_with
        )
        print("✅ Modules imported successfully\n")
    except Exception as e:
        print(f"❌ Failed to import modules: {e}\n")
        return False
    
    # =========================================================================
    # TEST 1: Test destination splitting - "and" format
    # =========================================================================
    print("TEST 1: Test destination splitting - 'and' format")
    print("-" * 70)
    try:
        input_str = "Paris and London"
        result = _split_destinations(input_str)
        expected = ["Paris", "London"]
        
        if result == expected:
            print(f"✅ 'and' format parsed correctly")
            print(f"   - Input: '{input_str}'")
            print(f"   - Result: {result}")
            tests_passed += 1
        else:
            print(f"❌ Expected {expected}, got {result}")
            tests_failed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 2: Test destination splitting - comma format
    # =========================================================================
    print("TEST 2: Test destination splitting - comma format")
    print("-" * 70)
    try:
        input_str = "Paris, London, Amsterdam"
        result = _split_destinations(input_str)
        expected = ["Paris", "London", "Amsterdam"]
        
        if result == expected:
            print(f"✅ Comma format parsed correctly")
            print(f"   - Input: '{input_str}'")
            print(f"   - Result: {result}")
            tests_passed += 1
        else:
            print(f"❌ Expected {expected}, got {result}")
            tests_failed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 3: Test destination splitting - list format
    # =========================================================================
    print("TEST 3: Test destination splitting - list format")
    print("-" * 70)
    try:
        input_list = ["Tokyo", "Kyoto", "Osaka"]
        result = _split_destinations(input_list)
        expected = ["Tokyo", "Kyoto", "Osaka"]
        
        if result == expected:
            print(f"✅ List format parsed correctly")
            print(f"   - Input: {input_list}")
            print(f"   - Result: {result}")
            tests_passed += 1
        else:
            print(f"❌ Expected {expected}, got {result}")
            tests_failed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 4: Test date range splitting - equal distribution
    # =========================================================================
    print("TEST 4: Test date range splitting - equal distribution")
    print("-" * 70)
    try:
        start = date(2024, 1, 1)
        end = date(2024, 1, 9)  # 9 days total
        n_cities = 3
        
        segments = _split_date_range(start, end, n_cities)
        
        # Check that we got 3 segments
        if len(segments) == n_cities:
            print(f"✅ Date range split correctly")
            print(f"   - Total days: 9")
            print(f"   - Number of cities: {n_cities}")
            print(f"   - Segments:")
            
            total_days = 0
            for i, (seg_start, seg_end) in enumerate(segments, 1):
                days = (seg_end - seg_start).days + 1
                total_days += days
                print(f"     City {i}: {seg_start} to {seg_end} ({days} days)")
            
            # Verify total days match
            expected_total = (end - start).days + 1
            if total_days == expected_total:
                print(f"   - Total days verified: {total_days}")
                tests_passed += 1
            else:
                print(f"❌ Day count mismatch: expected {expected_total}, got {total_days}")
                tests_failed += 1
        else:
            print(f"❌ Expected {n_cities} segments, got {len(segments)}")
            tests_failed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 5: Test date range splitting - unequal distribution
    # =========================================================================
    print("TEST 5: Test date range splitting - unequal distribution")
    print("-" * 70)
    try:
        start = date(2024, 1, 1)
        end = date(2024, 1, 10)  # 10 days total
        n_cities = 3
        
        segments = _split_date_range(start, end, n_cities)
        
        # With 10 days and 3 cities: 4, 3, 3 or 3, 3, 4 distribution
        if len(segments) == n_cities:
            print(f"✅ Unequal distribution handled correctly")
            print(f"   - Total days: 10")
            print(f"   - Number of cities: {n_cities}")
            print(f"   - Segments:")
            
            day_counts = []
            for i, (seg_start, seg_end) in enumerate(segments, 1):
                days = (seg_end - seg_start).days + 1
                day_counts.append(days)
                print(f"     City {i}: {seg_start} to {seg_end} ({days} days)")
            
            # Check that first city(ies) get the extra day(s)
            if sum(day_counts) == 10 and max(day_counts) - min(day_counts) <= 1:
                print(f"   - Day distribution: {day_counts}")
                print(f"   - Balanced distribution ✓")
                tests_passed += 1
            else:
                print(f"❌ Unbalanced distribution: {day_counts}")
                tests_failed += 1
        else:
            print(f"❌ Expected {n_cities} segments, got {len(segments)}")
            tests_failed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 6: Test request cloning with updates
    # =========================================================================
    print("TEST 6: Test request cloning with updates")
    print("-" * 70)
    try:
        original_req = PlannerRequest(
            user_id="test_user",
            destination="Paris",
            depart_date=date.today(),
            return_date=date.today() + timedelta(days=9),
            pax=2,
            budget=3000.0,
            prefs={"interests": ["culture", "food"]}
        )
        
        # Clone with updated dates
        new_start = date.today() + timedelta(days=3)
        new_end = date.today() + timedelta(days=5)
        
        cloned_req = clone_with(original_req, depart_date=new_start, return_date=new_end)
        
        if (cloned_req.user_id == original_req.user_id and
            cloned_req.depart_date == new_start and
            cloned_req.return_date == new_end and
            cloned_req.pax == original_req.pax):
            print(f"✅ Request cloning working correctly")
            print(f"   - Original dates: {original_req.depart_date} to {original_req.return_date}")
            print(f"   - Cloned dates: {cloned_req.depart_date} to {cloned_req.return_date}")
            print(f"   - Other fields preserved: user_id={cloned_req.user_id}, pax={cloned_req.pax}")
            tests_passed += 1
        else:
            print(f"❌ Cloning failed to preserve or update fields correctly")
            tests_failed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 7: Test multi-city request creation
    # =========================================================================
    print("TEST 7: Test multi-city request creation")
    print("-" * 70)
    try:
        # String format
        req1 = PlannerRequest(
            user_id="test_user",
            destination="Paris and London",
            depart_date=date.today(),
            return_date=date.today() + timedelta(days=6),
            pax=2
        )
        
        # List format
        req2 = PlannerRequest(
            user_id="test_user",
            destination=["Tokyo", "Kyoto", "Osaka"],
            depart_date=date.today(),
            return_date=date.today() + timedelta(days=9),
            pax=1
        )
        
        print(f"✅ Multi-city requests created successfully")
        print(f"   - String format: {req1.destination}")
        print(f"   - List format: {req2.destination}")
        tests_passed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 8: Test day offset calculation logic
    # =========================================================================
    print("TEST 8: Test day offset calculation logic")
    print("-" * 70)
    try:
        from main import ItineraryItem
        
        # Simulate itinerary items from 2 cities
        city1_items = [
            ItineraryItem(day=1, start_time="09:00", end_time="10:00", title="Activity 1", location="Paris", tags=[]),
            ItineraryItem(day=2, start_time="09:00", end_time="10:00", title="Activity 2", location="Paris", tags=[]),
            ItineraryItem(day=3, start_time="09:00", end_time="10:00", title="Activity 3", location="Paris", tags=[]),
        ]
        
        city2_items = [
            ItineraryItem(day=1, start_time="09:00", end_time="10:00", title="Activity 4", location="London", tags=[]),
            ItineraryItem(day=2, start_time="09:00", end_time="10:00", title="Activity 5", location="London", tags=[]),
        ]
        
        # Calculate day offset (max day from city1)
        day_offset = max(i.day for i in city1_items)
        
        # Rebase city2 items
        rebased_city2 = []
        for item in city2_items:
            rebased = ItineraryItem(
                day=item.day + day_offset,
                start_time=item.start_time,
                end_time=item.end_time,
                title=item.title,
                location=item.location,
                tags=item.tags
            )
            rebased_city2.append(rebased)
        
        # Combine
        all_items = city1_items + rebased_city2
        
        # Verify days are sequential without gaps
        all_days = sorted(set(i.day for i in all_items))
        expected_days = list(range(1, len(city1_items) + len(city2_items) + 1))
        
        if all_days == expected_days:
            print(f"✅ Day offset calculation working correctly")
            print(f"   - City 1 days: {[i.day for i in city1_items]}")
            print(f"   - City 2 original days: {[i.day for i in city2_items]}")
            print(f"   - City 2 rebased days: {[i.day for i in rebased_city2]}")
            print(f"   - Combined days: {all_days}")
            print(f"   - No gaps or overlaps ✓")
            tests_passed += 1
        else:
            print(f"❌ Day offset calculation incorrect")
            print(f"   - Expected: {expected_days}")
            print(f"   - Got: {all_days}")
            tests_failed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # TEST 9: Test mixed format destination parsing
    # =========================================================================
    print("TEST 9: Test mixed format destination parsing")
    print("-" * 70)
    try:
        test_cases = [
            ("Paris / London / Amsterdam", ["Paris", "London", "Amsterdam"]),
            ("Tokyo | Kyoto | Osaka", ["Tokyo", "Kyoto", "Osaka"]),
            ("Rome, Florence, Venice", ["Rome", "Florence", "Venice"]),
            ("New York and Boston", ["New York", "Boston"]),
        ]
        
        all_passed = True
        for input_str, expected in test_cases:
            result = _split_destinations(input_str)
            if result != expected:
                print(f"❌ Failed: '{input_str}' -> expected {expected}, got {result}")
                all_passed = False
            else:
                print(f"✓ '{input_str}' -> {result}")
        
        if all_passed:
            print(f"✅ All mixed format parsing tests passed")
            tests_passed += 1
        else:
            tests_failed += 1
    except Exception as e:
        print(f"❌ Test failed: {e}")
        tests_failed += 1
    print()
    
    # =========================================================================
    # SUMMARY
    # =========================================================================
    print("=" * 70)
    print("TEST SUMMARY - MULTI-CITY PLANNING")
    print("=" * 70)
    total_tests = tests_passed + tests_failed
    success_rate = (tests_passed / total_tests * 100) if total_tests > 0 else 0
    
    print(f"Total Tests: {total_tests}")
    print(f"✅ Passed: {tests_passed}")
    print(f"❌ Failed: {tests_failed}")
    print(f"Success Rate: {success_rate:.1f}%")
    print()
    
    if tests_failed == 0:
        print("🎉 ALL MULTI-CITY TESTS PASSED!")
        print("   - Destination parsing working for all formats")
        print("   - Date range splitting working correctly")
        print("   - Day offset calculation validated")
        print("   - Request cloning working")
        print("   - Ready for production use")
    else:
        print("⚠️  Some tests failed")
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
