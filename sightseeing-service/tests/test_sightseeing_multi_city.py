#!/usr/bin/env python3
"""
Multi-city sightseeing test - Sequential vs potential parallel approach
Tests how the service handles multiple city requests
"""

import json
import urllib.request
import time
import asyncio
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor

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

def search_city(city_name, limit=10):
    """Search for attractions in a single city."""
    request_data = {
        "city": city_name,
        "prefs": {"interests": ["tourist_attraction"]},
        "limit": limit
    }
    
    try:
        url = urljoin(BASE_URL, "/search")
        req = urllib.request.Request(
            url,
            data=json.dumps(request_data).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        start_time = time.time()
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode())
        duration = time.time() - start_time
        
        items = data.get("items", [])
        return {
            "city": city_name,
            "count": len(items),
            "duration": duration,
            "success": True
        }
    except Exception as e:
        return {
            "city": city_name,
            "count": 0,
            "duration": 0,
            "success": False,
            "error": str(e)
        }

def test_sequential(cities):
    """Test sequential city searches."""
    print_header("SEQUENTIAL APPROACH (Current Implementation)")
    print_info(f"Searching {len(cities)} cities sequentially...")
    
    results = []
    start_time = time.time()
    
    for city in cities:
        print(f"  Searching {city}...")
        result = search_city(city)
        results.append(result)
        if result["success"]:
            print(f"    → {result['count']} attractions in {result['duration']:.2f}s")
        else:
            print(f"    → Failed: {result.get('error', 'Unknown error')}")
    
    total_duration = time.time() - start_time
    
    print(f"\n  Total time: {total_duration:.2f}s")
    print(f"  Average per city: {total_duration/len(cities):.2f}s")
    
    return results, total_duration

def test_parallel_threads(cities):
    """Test parallel city searches using threads (simulating parallel approach)."""
    print_header("PARALLEL APPROACH (Using Threads)")
    print_info(f"Searching {len(cities)} cities in parallel...")
    
    start_time = time.time()
    
    with ThreadPoolExecutor(max_workers=len(cities)) as executor:
        futures = [executor.submit(search_city, city) for city in cities]
        results = [future.result() for future in futures]
    
    total_duration = time.time() - start_time
    
    for result in results:
        if result["success"]:
            print(f"  {result['city']}: {result['count']} attractions in {result['duration']:.2f}s")
        else:
            print(f"  {result['city']}: Failed - {result.get('error', 'Unknown')}")
    
    print(f"\n  Total time: {total_duration:.2f}s")
    print(f"  Average per city: {total_duration/len(cities):.2f}s")
    
    return results, total_duration

def main():
    print("\n" + "="*70)
    print("SIGHTSEEING SERVICE - MULTI-CITY PERFORMANCE ANALYSIS")
    print("="*70)
    print("\nThis test compares:")
    print("  1. Sequential approach (current)")
    print("  2. Parallel approach (simulated with threads)")
    print("="*70)
    
    # Test cities
    cities = ["Paris", "London", "Rome", "Tokyo", "New York"]
    
    print(f"\nTesting with {len(cities)} cities: {', '.join(cities)}")
    
    # Sequential test
    seq_results, seq_time = test_sequential(cities)
    time.sleep(2)  # Brief pause between tests
    
    # Parallel test (simulated)
    par_results, par_time = test_parallel_threads(cities)
    
    # Analysis
    print("\n" + "="*70)
    print("PERFORMANCE COMPARISON")
    print("="*70)
    
    print(f"\n{'Approach':<20} {'Total Time':<15} {'Avg/City':<15} {'Speedup'}")
    print("-" * 70)
    
    seq_avg = seq_time / len(cities)
    par_avg = par_time / len(cities)
    speedup = seq_time / par_time if par_time > 0 else 0
    
    print(f"{'Sequential':<20} {seq_time:<15.2f} {seq_avg:<15.2f} {'1.00x'}")
    print(f"{'Parallel':<20} {par_time:<15.2f} {par_avg:<15.2f} {f'{speedup:.2f}x'}")
    
    print("=" * 70)
    
    if speedup > 1.5:
        print_success(f"\n🚀 Parallel approach is {speedup:.2f}x faster!")
        print(f"   Time saved: {seq_time - par_time:.2f} seconds")
        
        print("\n📝 RECOMMENDATION:")
        print("   Consider implementing a bulk search endpoint that accepts")
        print("   multiple cities and processes them in parallel, similar to")
        print("   the dining service implementation.")
        
        print("\n   Example endpoint:")
        print("   POST /search_bulk")
        print("   {")
        print('     "cities": ["Paris", "London", "Rome"],')
        print('     "prefs": {...},')
        print('     "limit": 10')
        print("   }")
    elif speedup > 1.1:
        print_success(f"\n✓ Parallel approach shows {speedup:.2f}x speedup")
        print("   Moderate improvement, may be worth implementing for large requests")
    else:
        print_info(f"\n⚠ Parallel speedup is only {speedup:.2f}x")
        print("   Sequential approach is adequate for current use case")
    
    print("\n" + "="*70)
    print("CURRENT STATE:")
    print("  ✓ Sightseeing service handles one city per request")
    print("  ✓ Works well for single-city queries")
    print("  ℹ Multiple cities require multiple API calls")
    
    print("\nPOTENTIAL OPTIMIZATION:")
    print("  → Add /search_bulk endpoint for multi-city requests")
    print("  → Process cities in parallel using asyncio.gather()")
    print("  → Similar to dining service parallel implementation")
    print("="*70 + "\n")
    
    return True

if __name__ == "__main__":
    import sys
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
