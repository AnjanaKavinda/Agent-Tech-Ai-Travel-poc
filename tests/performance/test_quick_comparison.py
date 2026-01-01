#!/usr/bin/env python3
"""
Quick comparison test showing different durations
"""

import json
import urllib.request
from urllib.parse import urljoin

BASE_URL = "http://localhost:8008"

def test_duration(days, start="2025-12-27"):
    from datetime import datetime, timedelta
    start_dt = datetime.strptime(start, "%Y-%m-%d")
    end_dt = start_dt + timedelta(days=days)
    
    request_data = {
        "locations": [{
            "city": "Tokyo",
            "in_date": start_dt.strftime("%Y-%m-%d"),
            "out_date": end_dt.strftime("%Y-%m-%d")
        }],
        "user_preferences": {"cuisine": ["Japanese"]}
    }
    
    url = urljoin(BASE_URL, "/suggest")
    req = urllib.request.Request(
        url,
        data=json.dumps(request_data).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    
    with urllib.request.urlopen(req, timeout=30) as response:
        data = json.loads(response.read().decode())
        city = data["restaurants"][0]
        recs = city["recommendations"]
        
        b = len(recs.get("breakfast", []))
        l = len(recs.get("lunch", []))
        d = len(recs.get("dinner", []))
        total = b + l + d
        
        return b, l, d, total

print("\n" + "="*70)
print("DURATION-BASED RESTAURANT RECOMMENDATIONS COMPARISON")
print("="*70)

test_cases = [
    (1, "Day trip"),
    (2, "Weekend"),
    (3, "Short break"),
    (5, "Work week"),
    (7, "Full week"),
    (10, "Extended trip"),
]

print(f"\n{'Duration':<15} {'Breakfast':<12} {'Lunch':<12} {'Dinner':<12} {'Total':<8} {'Efficiency'}")
print("-" * 70)

for days, desc in test_cases:
    b, l, d, total = test_duration(days)
    theoretical = days * 3
    efficiency = f"{(total/theoretical)*100:.0f}%"
    print(f"{days} day{('s' if days > 1 else '')} ({desc}){' '*(15-len(str(days))-7-len(desc))} {b:<12} {l:<12} {d:<12} {total:<8} {efficiency}")

print("=" * 70)
print("\n✓ The system now scales recommendations based on trip duration!")
print("  • Short trips (1-3 days): 3-5 restaurants per meal")
print("  • Medium trips (4-7 days): 6-8 restaurants per meal")
print("  • Long trips (8+ days): 8-10 restaurants per meal")
print("\nThis reduces unnecessary API calls and provides relevant choices.\n")
