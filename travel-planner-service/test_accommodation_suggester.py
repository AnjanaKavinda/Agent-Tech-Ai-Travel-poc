# test_accommodation_suggester.py
"""
Unit tests for the AccommodationSuggester module.
Tests all core functionality including city extraction, filtering, ranking, and budget calculations.
"""
import pytest
from datetime import datetime
from accommodation_suggester import AccommodationSuggester


@pytest.fixture
def suggester():
    """Create a fresh AccommodationSuggester instance for each test"""
    return AccommodationSuggester()


@pytest.fixture
def sample_accommodations():
    """Sample accommodation data for testing"""
    return [
        {
            "id": "H001",
            "name": "Luxury Resort",
            "rating": 4.8,
            "price": 200.0,
            "amenities": ["wifi", "pool", "gym", "spa"],
            "address": "123 Beach Road"
        },
        {
            "id": "H002",
            "name": "Comfortable Hotel",
            "rating": 4.2,
            "price": 100.0,
            "amenities": ["wifi", "pool"],
            "address": "456 Main Street"
        },
        {
            "id": "H003",
            "name": "Budget Inn",
            "rating": 3.5,
            "price": 50.0,
            "amenities": ["wifi"],
            "address": "789 Side Street"
        },
        {
            "id": "H004",
            "name": "Low Rating Place",
            "rating": 2.5,
            "price": 30.0,
            "amenities": [],
            "address": "999 Back Alley"
        }
    ]


# ==================== City Extraction Tests ====================

def test_extract_cities_single_city(suggester):
    """Test extraction of a single city from itinerary"""
    itinerary = [
        {"day": 1, "city": "Colombo", "date": "2026-01-01"},
        {"day": 2, "city": "Colombo", "date": "2026-01-02"},
        {"day": 3, "city": "Colombo", "date": "2026-01-03"}
    ]
    
    cities = suggester.extract_cities_from_itinerary(itinerary)
    
    assert len(cities) == 1
    assert cities[0]["city"] == "Colombo"
    assert cities[0]["start_day"] == 1
    assert cities[0]["end_day"] == 3
    assert cities[0]["duration"] == 3
    assert cities[0]["check_in"] == "2026-01-01"
    assert cities[0]["check_out"] == "2026-01-04"  # Day after last day


def test_extract_cities_multi_city(suggester):
    """Test extraction of multiple cities with consecutive days grouped"""
    itinerary = [
        {"day": 1, "city": "Colombo", "date": "2026-01-01"},
        {"day": 2, "city": "Colombo", "date": "2026-01-02"},
        {"day": 3, "city": "Kandy", "date": "2026-01-03"},
        {"day": 4, "city": "Kandy", "date": "2026-01-04"},
        {"day": 5, "city": "Galle", "date": "2026-01-05"}
    ]
    
    cities = suggester.extract_cities_from_itinerary(itinerary)
    
    assert len(cities) == 3
    
    # Colombo: 2 nights
    assert cities[0]["city"] == "Colombo"
    assert cities[0]["duration"] == 2
    assert cities[0]["start_day"] == 1
    assert cities[0]["end_day"] == 2
    
    # Kandy: 2 nights
    assert cities[1]["city"] == "Kandy"
    assert cities[1]["duration"] == 2
    assert cities[1]["start_day"] == 3
    assert cities[1]["end_day"] == 4
    
    # Galle: 1 night
    assert cities[2]["city"] == "Galle"
    assert cities[2]["duration"] == 1
    assert cities[2]["start_day"] == 5
    assert cities[2]["end_day"] == 5


def test_extract_cities_from_location_field(suggester):
    """Test extraction when city is in 'location' field"""
    itinerary = [
        {"day": 1, "location": "Colombo, Sri Lanka", "date": "2026-01-01"},
        {"day": 2, "location": "Colombo, Sri Lanka", "date": "2026-01-02"}
    ]
    
    cities = suggester.extract_cities_from_itinerary(itinerary)
    
    assert len(cities) == 1
    assert cities[0]["city"] == "Colombo"


def test_extract_cities_empty_itinerary(suggester):
    """Test handling of empty itinerary"""
    cities = suggester.extract_cities_from_itinerary([])
    assert cities == []


# ==================== Suggestion Limits Tests ====================

def test_get_max_suggestions_one_day(suggester):
    """Test suggestion limit for 1-day stay"""
    assert suggester.get_max_suggestions_for_duration(1) == suggester.max_suggestions_short_stay


def test_get_max_suggestions_medium_stay(suggester):
    """Test suggestion limit for 2-3 day stays"""
    assert suggester.get_max_suggestions_for_duration(2) == suggester.max_suggestions_medium_stay
    assert suggester.get_max_suggestions_for_duration(3) == suggester.max_suggestions_medium_stay


def test_get_max_suggestions_long_stay(suggester):
    """Test suggestion limit for 4+ day stays"""
    assert suggester.get_max_suggestions_for_duration(4) == suggester.max_suggestions_long_stay
    assert suggester.get_max_suggestions_for_duration(7) == suggester.max_suggestions_long_stay


# ==================== Rating Threshold Tests ====================

def test_get_min_rating_luxury(suggester):
    """Test minimum rating for luxury accommodation preference"""
    pref = {"type": ["luxury", "resort"]}
    assert suggester.get_min_rating(pref) == suggester.rating_thresholds["luxury"]


def test_get_min_rating_comfortable(suggester):
    """Test minimum rating for comfortable accommodation preference"""
    pref = {"type": ["comfortable", "hotel"]}
    assert suggester.get_min_rating(pref) == suggester.rating_thresholds["comfortable"]


def test_get_min_rating_budget(suggester):
    """Test minimum rating for budget accommodation preference"""
    pref = {"type": ["budget", "economy"]}
    assert suggester.get_min_rating(pref) == suggester.rating_thresholds["budget"]


def test_get_min_rating_hostel(suggester):
    """Test minimum rating for hostel accommodation preference"""
    pref = {"type": ["hostel", "dorm"]}
    assert suggester.get_min_rating(pref) == suggester.rating_thresholds["hostel"]


def test_get_min_rating_no_preference(suggester):
    """Test default minimum rating when no preference provided"""
    assert suggester.get_min_rating(None) == suggester.rating_thresholds["comfortable"]


def test_get_min_rating_empty_preference(suggester):
    """Test default minimum rating for empty preference dict"""
    assert suggester.get_min_rating({}) == suggester.rating_thresholds["comfortable"]


# ==================== Filtering and Ranking Tests ====================

def test_filter_by_rating(suggester, sample_accommodations):
    """Test filtering accommodations by minimum rating"""
    result = suggester.filter_and_rank_accommodations(
        accommodations=sample_accommodations,
        min_rating=4.0,
        max_results=10,
        budget_per_night=None
    )
    
    # Should filter out 3.5 and 2.5 rated places
    assert len(result) == 2
    assert all(acc["rating"] >= 4.0 for acc in result)


def test_filter_by_budget(suggester, sample_accommodations):
    """Test filtering accommodations by budget"""
    budget_per_night = 100.0
    
    result = suggester.filter_and_rank_accommodations(
        accommodations=sample_accommodations,
        min_rating=3.0,
        max_results=10,
        budget_per_night=budget_per_night
    )
    
    # With 20% flexibility: max = $120
    max_price = budget_per_night * suggester.budget_flexibility
    assert all(acc["price"] <= max_price for acc in result)


def test_rank_by_rating(suggester, sample_accommodations):
    """Test that accommodations are ranked by rating (descending)"""
    result = suggester.filter_and_rank_accommodations(
        accommodations=sample_accommodations,
        min_rating=3.0,
        max_results=10,
        budget_per_night=None
    )
    
    # Should be sorted by rating descending
    ratings = [acc["rating"] for acc in result]
    assert ratings == sorted(ratings, reverse=True)


def test_max_results_limit(suggester, sample_accommodations):
    """Test that max_results limit is respected"""
    result = suggester.filter_and_rank_accommodations(
        accommodations=sample_accommodations,
        min_rating=3.0,
        max_results=2,
        budget_per_night=None
    )
    
    assert len(result) <= 2


def test_filter_empty_list(suggester):
    """Test filtering with empty accommodation list"""
    result = suggester.filter_and_rank_accommodations(
        accommodations=[],
        min_rating=3.0,
        max_results=10,
        budget_per_night=None
    )
    
    assert result == []


def test_filter_all_filtered_out(suggester, sample_accommodations):
    """Test when all accommodations are filtered out by criteria"""
    result = suggester.filter_and_rank_accommodations(
        accommodations=sample_accommodations,
        min_rating=5.0,  # Impossible threshold
        max_results=10,
        budget_per_night=None
    )
    
    assert result == []


# ==================== Budget Calculation Tests ====================

def test_calculate_budget_per_night(suggester):
    """Test budget calculation with normal values"""
    budget_per_night = suggester.calculate_budget_per_night(
        total_budget=1000.0,
        duration_days=5,
        budget_breakdown={"accommodation": 40}
    )
    
    # $1000 * 40% / 5 days = $80/night
    assert budget_per_night == 80.0


def test_calculate_budget_per_night_no_breakdown(suggester):
    """Test budget calculation using default percentage"""
    budget_per_night = suggester.calculate_budget_per_night(
        total_budget=1000.0,
        duration_days=5,
        budget_breakdown=None
    )
    
    # Uses default ACCOMMODATION_BUDGET_PCT (40%)
    expected = (1000.0 * suggester.accommodation_budget_pct / 100) / 5
    assert budget_per_night == expected


def test_calculate_budget_per_night_zero_budget(suggester):
    """Test budget calculation with zero budget"""
    budget_per_night = suggester.calculate_budget_per_night(
        total_budget=0,
        duration_days=5,
        budget_breakdown=None
    )
    
    assert budget_per_night is None


def test_calculate_budget_per_night_negative_budget(suggester):
    """Test budget calculation with negative budget"""
    budget_per_night = suggester.calculate_budget_per_night(
        total_budget=-100,
        duration_days=5,
        budget_breakdown=None
    )
    
    assert budget_per_night is None


def test_calculate_budget_per_night_zero_duration(suggester):
    """Test budget calculation with zero duration"""
    budget_per_night = suggester.calculate_budget_per_night(
        total_budget=1000.0,
        duration_days=0,
        budget_breakdown=None
    )
    
    assert budget_per_night is None


# ==================== Integration Tests ====================

def test_full_workflow_single_city(suggester):
    """Test complete workflow for single-city itinerary"""
    itinerary = [
        {"day": 1, "city": "Colombo", "date": "2026-01-01"},
        {"day": 2, "city": "Colombo", "date": "2026-01-02"},
        {"day": 3, "city": "Colombo", "date": "2026-01-03"}
    ]
    
    # Extract cities
    cities = suggester.extract_cities_from_itinerary(itinerary)
    assert len(cities) == 1
    
    # Check duration determines suggestion limit
    city = cities[0]
    max_suggestions = suggester.get_max_suggestions_for_duration(city["duration"])
    assert max_suggestions == suggester.max_suggestions_long_stay  # 3 days


def test_full_workflow_multi_city(suggester):
    """Test complete workflow for multi-city itinerary"""
    itinerary = [
        {"day": 1, "city": "Colombo", "date": "2026-01-01"},
        {"day": 2, "city": "Kandy", "date": "2026-01-02"},
        {"day": 3, "city": "Kandy", "date": "2026-01-03"},
        {"day": 4, "city": "Galle", "date": "2026-01-04"}
    ]
    
    # Extract cities
    cities = suggester.extract_cities_from_itinerary(itinerary)
    assert len(cities) == 3
    
    # Colombo: 1 day → 1 suggestion
    assert suggester.get_max_suggestions_for_duration(cities[0]["duration"]) == 1
    
    # Kandy: 2 days → 2 suggestions
    assert suggester.get_max_suggestions_for_duration(cities[1]["duration"]) == 2
    
    # Galle: 1 day → 1 suggestion
    assert suggester.get_max_suggestions_for_duration(cities[2]["duration"]) == 1


# ==================== Edge Cases ====================

def test_itinerary_with_missing_city(suggester):
    """Test handling of itinerary with missing city information"""
    itinerary = [
        {"day": 1, "date": "2026-01-01"},  # No city
        {"day": 2, "city": "Colombo", "date": "2026-01-02"}
    ]
    
    cities = suggester.extract_cities_from_itinerary(itinerary)
    
    # Should still extract Colombo
    assert len(cities) >= 1
    assert any(c["city"] == "Colombo" for c in cities)


def test_accommodation_preference_as_string(suggester):
    """Test handling when accommodation type is a string instead of list"""
    pref = {"type": "luxury"}  # String instead of list
    min_rating = suggester.get_min_rating(pref)
    
    assert min_rating == suggester.rating_thresholds["luxury"]


def test_very_long_stay(suggester):
    """Test suggestion limit for very long stays (30+ days)"""
    max_suggestions = suggester.get_max_suggestions_for_duration(30)
    
    # Should use long stay limit
    assert max_suggestions == suggester.max_suggestions_long_stay


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
