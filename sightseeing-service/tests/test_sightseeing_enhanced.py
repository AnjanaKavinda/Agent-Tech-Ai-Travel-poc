#!/usr/bin/env python3
"""
Test suite for duration-based and parallel sightseeing recommendations
"""

import json
import urllib.request
import time
from urllib.parse import urljoin

BASE_URL = "http://localhost:8007"

def print_success(text):
    print(f"✓ {text}")

def print_error(text):
    print(f"✗ {text}")

def print_info(text):
    print(f"ℹ {text}")

def print_header(text):
    print(f"\n{'='*70}")
    print(f"{text}")
    print(f"{'='*70}")

def test_duration_based_single_city():
    """Test duration-based attraction limits for single city."""
    print_header("TEST 1: Duration-Based Attraction Recommendations")
    
    test_cases = [
        (1, "2025-12-27", "2025-12-28", 5, "Day trip"),
        (2, "2025-12-27", "2025-12-29", 8, "Weekend"),
        (3, "2025-12-27", "2025-12-30", 10, "Long weekend"),
        (7, "2025-12-27", "2026-01-03", 18, "Full week"),
    ]
    
    print(f"\n{'Duration':<15} {'Expected':<12} {'Actual':<12} {'Status'}")
    print("-" * 70)
    
    results = []
    for days, start, end, expected, description in test_cases:
        request_data = {
            "city": "Paris",
            "prefs": {"interests": ["museums"]},
            "in_date": start,
            "out_date": end,
            "limit": 25  # High limit to test duration-based reduction
        }
        
        try:
            url = urljoin(BASE_URL, "/search")
            req = urllib.request.Request(
                url,
                data=json.dumps(request_data).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode())
                actual = len(data.get("items", []))
                
                # Allow ±2 tolerance
                status = "✓" if abs(actual - expected) <= 2 else "✗"
                print(f"{description:<15} {expected:<12} {actual:<12} {status}")
                results.append(abs(actual - expected) <= 2)
        except Exception as e:
            print(f"{description:<15} {expected:<12} {'ERROR':<12} ✗")
            print(f"  Error: {str(e)[:50]}")
            results.append(False)
    
    if all(results):
        print_success("\n✓ Duration-based recommendations working correctly!")
        return True
    else:
        print_error(f"\n✗ {len([r for r in results if not r])} test(s) failed")
        return False

def test_bulk_search_parallel():
    """Test bulk search with parallel processing and duration-based optimization."""
    print_header("TEST 2: Bulk Search with Parallel Processing")
    
    request_data = {
        "cities": ["Paris", "London", "Rome"],
        "prefs": {"interests": ["historical", "museums"]},
        "locations": [
            {"in_date": "2025-12-27", "out_date": "2025-12-28"},  # 1 day - expect ~5
            {"in_date": "2025-12-28", "out_date": "2025-12-31"},  # 3 days - expect ~10
            {"in_date": "2025-12-31", "out_date": "2026-01-07"},  # 7 days - expect ~18
        ]
    }
    
    try:
        url = urljoin(BASE_URL, "/search_bulk")
        req = urllib.request.Request(
            url,
            data=json.dumps(request_data).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        print_info("Sending parallel bulk search request...")
        start_time = time.time()
        
        with urllib.request.urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode())
        
        duration = time.time() - start_time
        
        if "results" in data:
            results = data["results"]
            print_success(f"Bulk search completed in {duration:.2f}s")
            
            print(f"\n{'City':<15} {'Duration':<12} {'Attractions':<15} {'Expected':<12} {'Status'}")
            print("-" * 70)
            
            expected = [5, 10, 18]
            all_match = True
            
            for i, result in enumerate(results):
                city = result.get("city", "Unknown")
                count = len(result.get("items", []))
                duration_days = result.get("duration_days")
                exp = expected[i]
                
                # Allow ±2 tolerance
                status = "✓" if abs(count - exp) <= 2 else "✗"
                if abs(count - exp) > 2:
                    all_match = False
                
                print(f"{city:<15} {duration_days or 'N/A':<12} {count:<15} {exp:<12} {status}")
            
            total = sum(len(r.get("items", [])) for r in results)
            print(f"\nTotal attractions: {total}")
            print(f"Response time: {duration:.2f}s")
            print(f"Average per city: {duration/len(results):.2f}s")
            
            if all_match:
                print_success("\n✓ Bulk search with duration-based optimization working!")
                return True
            else:
                print_error("\n✗ Some city results don't match expected counts")
                return False
        else:
            print_error("Invalid response format")
            return False
            
    except Exception as e:
        print_error(f"Request failed: {str(e)}")
        return False

def test_bulk_vs_sequential_performance():
    """Compare bulk parallel vs sequential performance."""
    print_header("TEST 3: Parallel vs Sequential Performance")
    
    cities = ["Paris", "London", "Rome"]
    
    # Sequential (individual calls)
    print_info("Testing sequential approach...")
    seq_start = time.time()
    seq_counts = []
    
    for city in cities:
        try:
            request_data = {
                "city": city,
                "prefs": {},
                "limit": 10
            }
            url = urljoin(BASE_URL, "/search")
            req = urllib.request.Request(
                url,
                data=json.dumps(request_data).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode())
                seq_counts.append(len(data.get("items", [])))
        except Exception as e:
            seq_counts.append(0)
    
    seq_time = time.time() - seq_start
    
    # Parallel (bulk call)
    print_info("Testing parallel bulk approach...")
    par_start = time.time()
    
    try:
        request_data = {
            "cities": cities,
            "prefs": {},
        }
        url = urljoin(BASE_URL, "/search_bulk")
        req = urllib.request.Request(
            url,
            data=json.dumps(request_data).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode())
            par_counts = [len(r.get("items", [])) for r in data.get("results", [])]
    except Exception as e:
        print_error(f"Parallel request failed: {e}")
        return False
    
    par_time = time.time() - par_start
    
    # Analysis
    speedup = seq_time / par_time if par_time > 0 else 0
    time_saved = seq_time - par_time
    
    print(f"\n{'Approach':<20} {'Time (s)':<15} {'Avg/City (s)':<15} {'Speedup'}")
    print("-" * 70)
    print(f"{'Sequential':<20} {seq_time:<15.2f} {seq_time/len(cities):<15.2f} {'1.00x'}")
    print(f"{'Parallel (bulk)':<20} {par_time:<15.2f} {par_time/len(cities):<15.2f} {f'{speedup:.2f}x'}")
    
    print(f"\nTime saved: {time_saved:.2f} seconds ({(time_saved/seq_time)*100:.1f}% faster)")
    
    if speedup >= 1.5:
        print_success(f"\n✓ Parallel bulk search is {speedup:.2f}x faster!")
        return True
    else:
        print_info(f"\n⚠ Speedup is {speedup:.2f}x (expected >1.5x)")
        return False

def main():
    print("\n" + "="*70)
    print("SIGHTSEEING SERVICE - ENHANCED FEATURES TEST SUITE")
    print("="*70)
    print("\nTesting:")
    print("  1. Duration-based attraction recommendations")
    print("  2. Bulk search with parallel processing")
    print("  3. Performance comparison")
    print("="*70)
    
    results = {
        "Duration-Based Recommendations": test_duration_based_single_city(),
        "Bulk Parallel Search": test_bulk_search_parallel(),
        "Performance Comparison": test_bulk_vs_sequential_performance(),
    }
    
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    passed = sum(results.values())
    total = len(results)
    
    for test_name, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status} - {test_name}")
    
    print("="*70)
    
    if passed == total:
        print_success(f"\n✅ ALL {total} TESTS PASSED!")
        print("\nEnhancements working correctly:")
        print("  ✓ Duration-based attraction limits")
        print("  ✓ Parallel bulk search processing")
        print("  ✓ Significant performance improvements")
    else:
        print_error(f"\n❌ {total - passed} of {total} tests failed")
    
    print("="*70 + "\n")
    
    return passed == total

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
