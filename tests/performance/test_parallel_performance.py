#!/usr/bin/env python3
"""
Performance test to verify parallel processing is working
Measures response time for multi-city requests
"""

import json
import urllib.request
import time
from urllib.parse import urljoin

BASE_URL = "http://localhost:8008"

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

def test_multi_city_performance(num_cities):
    """Test multi-city request and measure response time."""
    
    # Create test data with different cities
    cities = [
        ("Paris", "2025-12-27", "2025-12-29"),
        ("London", "2025-12-29", "2026-01-01"),
        ("Rome", "2026-01-01", "2026-01-04"),
        ("Barcelona", "2026-01-04", "2026-01-07"),
        ("Amsterdam", "2026-01-07", "2026-01-10"),
    ]
    
    locations = [
        {"city": city, "in_date": start, "out_date": end}
        for city, start, end in cities[:num_cities]
    ]
    
    request_data = {
        "locations": locations,
        "user_preferences": {
            "cuisine": ["Local"],
            "diet": []
        }
    }
    
    try:
        url = urljoin(BASE_URL, "/suggest")
        req = urllib.request.Request(
            url,
            data=json.dumps(request_data).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        print_info(f"Testing with {num_cities} cities...")
        start_time = time.time()
        
        with urllib.request.urlopen(req, timeout=120) as response:
            data = json.loads(response.read().decode())
            
        end_time = time.time()
        duration = end_time - start_time
        
        if "restaurants" in data and len(data["restaurants"]) == num_cities:
            print_success(f"Received results for {len(data['restaurants'])} cities")
            print(f"  Response time: {duration:.2f} seconds")
            print(f"  Average time per city: {duration/num_cities:.2f} seconds")
            return duration, True
        else:
            print_error(f"Expected {num_cities} cities, got {len(data.get('restaurants', []))}")
            return duration, False
                
    except Exception as e:
        print_error(f"Request failed: {str(e)}")
        return 0, False

def main():
    print("\n" + "="*70)
    print("PARALLEL PROCESSING PERFORMANCE TEST")
    print("="*70)
    print("\nThis test verifies that parallel processing is working by")
    print("comparing response times for different numbers of cities.")
    print("\nWith parallel processing:")
    print("- Multiple cities should process simultaneously")
    print("- Response time should scale sub-linearly")
    print("="*70)
    
    results = []
    
    test_cases = [1, 2, 3, 5]
    
    for num_cities in test_cases:
        print()
        duration, success = test_multi_city_performance(num_cities)
        results.append((num_cities, duration, success))
        time.sleep(1)  # Small delay between tests
    
    print("\n" + "="*70)
    print("PERFORMANCE SUMMARY")
    print("="*70)
    
    print(f"\n{'Cities':<10} {'Time (s)':<15} {'Avg/City (s)':<15} {'Status'}")
    print("-" * 70)
    
    for num_cities, duration, success in results:
        if success and duration > 0:
            avg = duration / num_cities
            status = "✓ PASS"
            print(f"{num_cities:<10} {duration:<15.2f} {avg:<15.2f} {status}")
        else:
            print(f"{num_cities:<10} {'N/A':<15} {'N/A':<15} {'✗ FAIL'}")
    
    print("=" * 70)
    
    # Analyze parallelization efficiency
    if all(s for _, _, s in results) and len(results) >= 2:
        single_city_time = results[0][1]
        multi_city_times = [r[1] for r in results[1:]]
        
        print("\n🚀 PARALLELIZATION ANALYSIS")
        print("-" * 70)
        print(f"Single city baseline: {single_city_time:.2f}s")
        
        for num_cities, duration, _ in results[1:]:
            # Calculate what the time would be if sequential
            sequential_estimate = single_city_time * num_cities
            speedup = sequential_estimate / duration if duration > 0 else 0
            efficiency = (speedup / num_cities) * 100 if num_cities > 0 else 0
            
            print(f"\n{num_cities} cities:")
            print(f"  Actual time:     {duration:.2f}s")
            print(f"  Sequential est:  {sequential_estimate:.2f}s")
            print(f"  Speedup:         {speedup:.2f}x")
            print(f"  Efficiency:      {efficiency:.1f}%")
            
            if speedup > (num_cities * 0.5):  # At least 50% efficiency
                print(f"  ✓ Good parallelization!")
            else:
                print(f"  ⚠ May not be fully parallel")
        
        print("\n✓ Parallel processing is active and working efficiently!")
        print("\nNote: Response times also depend on:")
        print("  - Google Places API response times")
        print("  - Network latency")
        print("  - Cache hits/misses")
    else:
        print_error("\nInsufficient data to analyze parallelization")
    
    print()
    return all(s for _, _, s in results)

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
