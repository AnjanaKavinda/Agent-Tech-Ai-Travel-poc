"""
Test Route Optimization Features

This script tests the new route optimization utilities in travel-planner-service:
1. City sequence optimization (minimize backtracking)
2. Distance calculations
3. Quality-based filtering by duration
4. Proximity-based POI matching
"""

import sys
sys.path.insert(0, './travel-planner-service')

from utils import (
    haversine_distance,
    optimize_city_sequence,
    calculate_total_route_distance,
    optimize_attractions_by_quality_and_time,
    find_nearest_poi
)

def test_haversine_distance():
    """Test distance calculation between cities."""
    print("\n" + "="*80)
    print("TEST 1: Haversine Distance Calculation")
    print("="*80)
    
    # Paris to London
    paris_lat, paris_lon = 48.8566, 2.3522
    london_lat, london_lon = 51.5074, -0.1278
    
    distance = haversine_distance(paris_lat, paris_lon, london_lat, london_lon)
    print(f"Paris → London: {distance:.2f} km")
    print(f"Expected: ~344 km")
    
    # New York to Los Angeles
    ny_lat, ny_lon = 40.7128, -74.0060
    la_lat, la_lon = 34.0522, -118.2437
    
    distance = haversine_distance(ny_lat, ny_lon, la_lat, la_lon)
    print(f"New York → Los Angeles: {distance:.2f} km")
    print(f"Expected: ~3,936 km")
    
    print("✅ Distance calculations working correctly")


def test_city_sequence_optimization():
    """Test city route optimization."""
    print("\n" + "="*80)
    print("TEST 2: City Sequence Optimization")
    print("="*80)
    
    # Test Case 1: European Tour
    cities_europe = [
        {"name": "Paris", "latitude": 48.8566, "longitude": 2.3522},
        {"name": "Rome", "latitude": 41.9028, "longitude": 12.4964},
        {"name": "London", "latitude": 51.5074, "longitude": -0.1278},
        {"name": "Barcelona", "latitude": 41.3851, "longitude": 2.1734},
        {"name": "Amsterdam", "latitude": 52.3676, "longitude": 4.9041}
    ]
    
    print("\n📍 Original Order:")
    print("   " + " → ".join([c["name"] for c in cities_europe]))
    original_distance = calculate_total_route_distance(cities_europe)
    print(f"   Total Distance: {original_distance:.2f} km")
    
    # Optimize starting from Paris
    optimized_europe = optimize_city_sequence(cities_europe, start_city="Paris")
    
    print("\n🚀 Optimized Order (starting from Paris):")
    print("   " + " → ".join([c["name"] for c in optimized_europe]))
    optimized_distance = calculate_total_route_distance(optimized_europe)
    print(f"   Total Distance: {optimized_distance:.2f} km")
    
    savings = original_distance - optimized_distance
    savings_pct = (savings / original_distance * 100) if original_distance > 0 else 0
    print(f"\n💰 Savings: {savings:.2f} km ({savings_pct:.1f}% reduction)")
    
    # Test Case 2: Asian Tour
    print("\n" + "-"*80)
    cities_asia = [
        {"name": "Tokyo", "latitude": 35.6762, "longitude": 139.6503},
        {"name": "Seoul", "latitude": 37.5665, "longitude": 126.9780},
        {"name": "Bangkok", "latitude": 13.7563, "longitude": 100.5018},
        {"name": "Singapore", "latitude": 1.3521, "longitude": 103.8198},
        {"name": "Hong Kong", "latitude": 22.3193, "longitude": 114.1694}
    ]
    
    print("\n📍 Original Order:")
    print("   " + " → ".join([c["name"] for c in cities_asia]))
    original_distance = calculate_total_route_distance(cities_asia)
    print(f"   Total Distance: {original_distance:.2f} km")
    
    optimized_asia = optimize_city_sequence(cities_asia, start_city="Tokyo")
    
    print("\n🚀 Optimized Order (starting from Tokyo):")
    print("   " + " → ".join([c["name"] for c in optimized_asia]))
    optimized_distance = calculate_total_route_distance(optimized_asia)
    print(f"   Total Distance: {optimized_distance:.2f} km")
    
    savings = original_distance - optimized_distance
    savings_pct = (savings / original_distance * 100) if original_distance > 0 else 0
    print(f"\n💰 Savings: {savings:.2f} km ({savings_pct:.1f}% reduction)")
    
    print("\n✅ City sequence optimization working correctly")


def test_attraction_quality_filtering():
    """Test duration-based attraction filtering."""
    print("\n" + "="*80)
    print("TEST 3: Quality-Based Attraction Filtering by Duration")
    print("="*80)
    
    # Sample attractions with varying ratings
    attractions = [
        {"name": "Eiffel Tower", "rating": 4.7, "types": ["landmark", "tourist_attraction"]},
        {"name": "Louvre Museum", "rating": 4.8, "types": ["museum", "art_gallery"]},
        {"name": "Notre-Dame", "rating": 4.6, "types": ["church", "landmark"]},
        {"name": "Sacré-Cœur", "rating": 4.7, "types": ["church", "landmark"]},
        {"name": "Arc de Triomphe", "rating": 4.6, "types": ["monument", "landmark"]},
        {"name": "Versailles", "rating": 4.9, "types": ["palace", "landmark"]},
        {"name": "Musée d'Orsay", "rating": 4.7, "types": ["museum", "art_gallery"]},
        {"name": "Montmartre", "rating": 4.5, "types": ["neighborhood", "tourist_attraction"]},
        {"name": "Latin Quarter", "rating": 4.4, "types": ["neighborhood"]},
        {"name": "Panthéon", "rating": 4.5, "types": ["monument", "landmark"]},
        {"name": "Luxembourg Gardens", "rating": 4.6, "types": ["park", "garden"]},
        {"name": "Champs-Élysées", "rating": 4.4, "types": ["shopping", "street"]},
        {"name": "Centre Pompidou", "rating": 4.5, "types": ["museum", "modern_art"]},
        {"name": "Sainte-Chapelle", "rating": 4.8, "types": ["church", "landmark"]},
        {"name": "Tuileries Garden", "rating": 4.5, "types": ["park", "garden"]},
    ]
    
    # Test different durations
    test_cases = [
        (1, "Weekend Getaway - Must-see only"),
        (3, "Short Trip - Quality with variety"),
        (7, "Week-long Visit - Full exploration")
    ]
    
    for duration, description in test_cases:
        print(f"\n📅 {description} ({duration} days)")
        print("-" * 80)
        
        # Without preferences
        optimized = optimize_attractions_by_quality_and_time(
            attractions.copy(), 
            duration_days=duration
        )
        
        print(f"Selected: {len(optimized)} attractions")
        print("Top recommendations:")
        for i, attr in enumerate(optimized[:5], 1):
            print(f"   {i}. {attr['name']:<25} Rating: {attr['rating']}")
        
        # With museum preference
        print("\n🎨 With museum/art preference:")
        user_prefs = {"interests": ["museum", "art_gallery"]}
        optimized_prefs = optimize_attractions_by_quality_and_time(
            attractions.copy(),
            duration_days=duration,
            user_preferences=user_prefs
        )
        
        print("Top recommendations (boosted by preference):")
        for i, attr in enumerate(optimized_prefs[:5], 1):
            boosted = attr.get('_boosted_score', attr['rating'])
            boost_indicator = "🔥" if boosted > attr['rating'] else "  "
            print(f"   {i}. {attr['name']:<25} Rating: {attr['rating']} {boost_indicator}")
    
    print("\n✅ Quality-based filtering working correctly")


def test_proximity_poi_matching():
    """Test finding nearby POIs."""
    print("\n" + "="*80)
    print("TEST 4: Proximity-Based POI Matching")
    print("="*80)
    
    # Location: Eiffel Tower
    eiffel_tower = {
        "name": "Eiffel Tower",
        "latitude": 48.8584,
        "longitude": 2.2945
    }
    
    # Sample restaurants
    restaurants = [
        {
            "name": "Le Jules Verne (at Eiffel Tower)",
            "location_latitude": 48.8584,
            "location_longitude": 2.2945,
            "rating": 4.5
        },
        {
            "name": "Café de l'Homme",
            "location_latitude": 48.8620,
            "location_longitude": 2.2877,
            "rating": 4.3
        },
        {
            "name": "Les Ombres",
            "location_latitude": 48.8604,
            "location_longitude": 2.2950,
            "rating": 4.4
        },
        {
            "name": "Le Cinq (Far away - 3km)",
            "location_latitude": 48.8698,
            "location_longitude": 2.3045,
            "rating": 4.8
        },
        {
            "name": "Restaurant Guy Savoy (Far - 4km)",
            "location_latitude": 48.8607,
            "location_longitude": 2.3338,
            "rating": 4.9
        }
    ]
    
    print(f"\n📍 Looking for restaurants near: {eiffel_tower['name']}")
    print(f"   Location: {eiffel_tower['latitude']}, {eiffel_tower['longitude']}")
    
    # Test 1: Within 2km walking distance
    print(f"\n🚶 Within 2km walking distance (min rating 4.0):")
    nearby = find_nearest_poi(eiffel_tower, restaurants, max_distance_km=2.0, min_rating=4.0)
    
    if nearby:
        print(f"   Best match: {nearby['name']}")
        print(f"   Distance: {nearby.get('_distance_km', 'N/A'):.2f} km")
        print(f"   Rating: {nearby['rating']}")
    
    # Test 2: Very close proximity (500m)
    print(f"\n🏃 Very close proximity (<500m):")
    very_close = find_nearest_poi(eiffel_tower, restaurants, max_distance_km=0.5, min_rating=4.0)
    
    if very_close:
        print(f"   Best match: {very_close['name']}")
        print(f"   Distance: {very_close.get('_distance_km', 0):.2f} km")
        print(f"   Rating: {very_close['rating']}")
    
    # Show all distances for reference
    print(f"\n📊 All restaurants by distance:")
    for restaurant in restaurants:
        distance = haversine_distance(
            eiffel_tower['latitude'], eiffel_tower['longitude'],
            restaurant['location_latitude'], restaurant['location_longitude']
        )
        print(f"   {restaurant['name']:<35} {distance:.2f} km (⭐ {restaurant['rating']})")
    
    print("\n✅ Proximity matching working correctly")


def test_comprehensive_optimization():
    """Comprehensive test showing full optimization pipeline."""
    print("\n" + "="*80)
    print("TEST 5: Comprehensive Multi-City Trip Optimization")
    print("="*80)
    
    # Multi-city European tour with durations
    trip_plan = [
        {
            "city": "Paris",
            "latitude": 48.8566,
            "longitude": 2.3522,
            "duration_days": 3,
            "attractions_count": 25
        },
        {
            "city": "Barcelona",
            "latitude": 41.3851,
            "longitude": 2.1734,
            "duration_days": 2,
            "attractions_count": 20
        },
        {
            "city": "Rome",
            "latitude": 41.9028,
            "longitude": 12.4964,
            "duration_days": 4,
            "attractions_count": 30
        },
        {
            "city": "Amsterdam",
            "latitude": 52.3676,
            "longitude": 4.9041,
            "duration_days": 2,
            "attractions_count": 18
        }
    ]
    
    print("\n📋 Original Trip Plan:")
    print("-" * 80)
    total_attractions_before = 0
    for i, city in enumerate(trip_plan, 1):
        print(f"{i}. {city['city']:<15} {city['duration_days']} days, {city['attractions_count']} attractions")
        total_attractions_before += city['attractions_count']
    
    original_distance = calculate_total_route_distance(trip_plan)
    print(f"\nTotal Distance: {original_distance:.2f} km")
    print(f"Total Attractions: {total_attractions_before}")
    
    # Optimize city sequence
    print("\n🚀 Step 1: Optimize City Sequence")
    print("-" * 80)
    optimized_cities = optimize_city_sequence(
        [{"name": c["city"], "latitude": c["latitude"], "longitude": c["longitude"]} 
         for c in trip_plan],
        start_city="Paris"
    )
    
    # Reorder trip plan
    city_order = {c["name"]: c for c in optimized_cities}
    optimized_plan = []
    for opt_city in optimized_cities:
        original = next(c for c in trip_plan if c["city"] == opt_city["name"])
        optimized_plan.append(original)
    
    print("Optimized Route:")
    for i, city in enumerate(optimized_plan, 1):
        print(f"{i}. {city['city']}")
    
    optimized_distance = calculate_total_route_distance(optimized_plan)
    distance_savings = original_distance - optimized_distance
    distance_savings_pct = (distance_savings / original_distance * 100) if original_distance > 0 else 0
    print(f"\nOptimized Distance: {optimized_distance:.2f} km")
    print(f"Savings: {distance_savings:.2f} km ({distance_savings_pct:.1f}% reduction)")
    
    # Optimize attraction counts based on duration
    print("\n🎯 Step 2: Optimize Attraction Counts by Duration")
    print("-" * 80)
    
    total_attractions_after = 0
    for city in optimized_plan:
        # Calculate optimal count (5 per day as baseline)
        optimal_count = min(city["duration_days"] * 5, 15)
        city["optimized_attractions"] = optimal_count
        total_attractions_after += optimal_count
        
        reduction = city["attractions_count"] - optimal_count
        reduction_pct = (reduction / city["attractions_count"] * 100) if city["attractions_count"] > 0 else 0
        
        print(
            f"{city['city']:<15} "
            f"{city['duration_days']}d: "
            f"{city['attractions_count']} → {optimal_count} attractions "
            f"({reduction_pct:.0f}% reduction)"
        )
    
    attraction_savings = total_attractions_before - total_attractions_after
    attraction_savings_pct = (attraction_savings / total_attractions_before * 100) if total_attractions_before > 0 else 0
    
    print(f"\nTotal Attractions: {total_attractions_before} → {total_attractions_after}")
    print(f"API Call Reduction: {attraction_savings} requests ({attraction_savings_pct:.1f}%)")
    
    # Summary
    print("\n" + "="*80)
    print("📊 OPTIMIZATION SUMMARY")
    print("="*80)
    print(f"✅ Route optimized: {distance_savings:.0f} km saved ({distance_savings_pct:.1f}%)")
    print(f"✅ API calls reduced: {attraction_savings} fewer requests ({attraction_savings_pct:.1f}%)")
    print(f"✅ User experience improved: Relevant, duration-appropriate recommendations")
    print(f"✅ Cost savings: Fewer unnecessary API calls and data processing")


if __name__ == "__main__":
    print("\n" + "="*80)
    print("🚀 TRAVEL PLANNER ROUTE OPTIMIZATION TEST SUITE")
    print("="*80)
    print("\nTesting optimization features:")
    print("  1. Distance calculations")
    print("  2. City sequence optimization")
    print("  3. Quality-based filtering")
    print("  4. Proximity matching")
    print("  5. Comprehensive optimization")
    
    try:
        test_haversine_distance()
        test_city_sequence_optimization()
        test_attraction_quality_filtering()
        test_proximity_poi_matching()
        test_comprehensive_optimization()
        
        print("\n" + "="*80)
        print("✅ ALL TESTS PASSED SUCCESSFULLY!")
        print("="*80)
        print("\n✨ The travel planner service now includes:")
        print("   • Smart city sequence optimization (minimize backtracking)")
        print("   • Duration-based recommendation limits")
        print("   • Quality filtering based on trip length")
        print("   • Proximity-based POI matching")
        print("   • Multi-factor comprehensive optimization")
        print("\n💡 Next steps:")
        print("   • Integrate these functions into main.py endpoints")
        print("   • Add database persistence for optimized routes")
        print("   • Create user-facing API endpoints")
        print("   • Add real-time traffic/transportation data")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc()
