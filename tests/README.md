# Project Tests

This directory contains system-wide integration and performance tests.

## Directory Structure

```
tests/
├── integration/          # Integration tests (services working together)
│   ├── README.md
│   ├── test_integration.py
│   ├── test_individual_services.py
│   ├── test_multi_city.py
│   ├── test_comprehensive_multi_city.py
│   ├── test_redis_postgres.py
│   ├── test_pg_quick.py
│   ├── test_pg_detailed.py
│   └── test_gemini_api.py
│
└── performance/          # Performance and optimization tests
    ├── README.md
    ├── test_parallel_performance.py
    ├── test_quick_comparison.py
    └── test_route_optimization.py
```

## Running Tests

### All Tests
```bash
# From project root
pytest tests/ -v

# With coverage
pytest tests/ --cov --cov-report=html
```

### Integration Tests Only
```bash
pytest tests/integration/ -v
```

### Performance Tests Only
```bash
pytest tests/performance/ -v
```

## Test Categories

| Category | Location | Purpose |
|----------|----------|---------|
| **Unit Tests** | `service-name/tests/` | Test individual service components |
| **Integration Tests** | `tests/integration/` | Test services working together |
| **Performance Tests** | `tests/performance/` | Measure and optimize performance |

## Prerequisites

### For Integration Tests
- All services must be running
- Databases accessible (Redis, PostgreSQL)
- Valid API keys configured

### For Performance Tests
- System not under heavy load
- Stable network connection
- Baseline performance established

## Documentation

Test results and documentation are in:
- `../docs/testing/` - Test reports and guides
- `../docs/` - General project documentation
- Service-specific: `service-name/docs/`

## Quick Commands

```bash
# Run all tests
pytest tests/ -v

# Run integration tests only
pytest tests/integration/ -v

# Run performance tests only
pytest tests/performance/ -v

# Run with coverage
pytest tests/ --cov --cov-report=html

# Run specific test file
pytest tests/integration/test_integration.py -v

# Run tests matching pattern
pytest -k "multi_city" -v

# Show test durations
pytest --duration=10
```

## Test Status

| Test Suite | Status | Coverage |
|------------|--------|----------|
| Integration Tests | ✅ Passing | 8 files |
| Performance Tests | ✅ Passing | 3 files |
| Service Unit Tests | ✅ Passing | 9 files |

## Adding New Tests

### Integration Test
```bash
# Create test file
touch tests/integration/test_new_integration.py

# Follow pattern
# - Test multiple services together
# - Use realistic scenarios
# - Include setup and teardown
```

### Performance Test
```bash
# Create test file
touch tests/performance/test_new_performance.py

# Follow pattern
# - Measure timing
# - Compare before/after
# - Document results
```

## CI/CD Integration

These tests are designed to run in CI/CD pipelines:

```yaml
# Example GitHub Actions
- name: Run Integration Tests
  run: pytest tests/integration/ -v
  
- name: Run Performance Tests  
  run: pytest tests/performance/ -v
```

## Troubleshooting

### Tests Failing?
1. Check service status: `docker-compose ps`
2. Verify environment variables
3. Check database connectivity
4. Review service logs

### Tests Slow?
1. Run in parallel: `pytest -n auto`
2. Use faster test subset: `pytest -k "quick"`
3. Check system resources

### Tests Flaky?
1. Add retries for network calls
2. Increase timeouts
3. Add wait conditions
4. Use test fixtures for cleanup

---

**Last Updated**: January 1, 2026  
**Test Count**: 11 integration + 3 performance = 14 files  
**Status**: ✅ All Organized
