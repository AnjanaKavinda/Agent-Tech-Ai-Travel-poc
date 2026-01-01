# Travel Planner Service Tests

This directory contains all test files for the travel planner service.

## Test Files

### `test_planner_health.py`
**Purpose**: Health check and basic service availability tests
- Tests service startup
- Tests endpoint availability
- Tests basic connectivity

**Run**:
```bash
pytest test_planner_health.py -v
```

### `test_planner_single_city.py`
**Purpose**: Single city trip planning tests
- Tests basic trip planning for one city
- Tests experience recommendations
- Tests itinerary generation
- Tests budget calculations

**Run**:
```bash
pytest test_planner_single_city.py -v
```

### `test_planner_multi_city.py`
**Purpose**: Multi-city trip planning tests
- Tests planning across multiple cities
- Tests route optimization
- Tests cross-city itinerary coordination
- Tests complex preference handling

**Run**:
```bash
pytest test_planner_multi_city.py -v
```

## Running All Tests

```bash
# Run all tests
pytest -v

# Run with detailed output
pytest -v -s

# Run specific test category
pytest -k "single_city" -v
```

## Test Requirements

Ensure the service is running:
```bash
python main.py
```

Install test dependencies:
```bash
pip install pytest pytest-asyncio httpx
```

## Test Results

See `../docs/TESTING_SUMMARY.md` and `../docs/PLANNER_TEST_REPORT.md` for detailed test results and performance metrics.

## Success Criteria

- ✅ All health checks pass
- ✅ Single city planning works end-to-end
- ✅ Multi-city planning handles complex scenarios
- ✅ Response times within acceptable limits
- ✅ Budget calculations are accurate
