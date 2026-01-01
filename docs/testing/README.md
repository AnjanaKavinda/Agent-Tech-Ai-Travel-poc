# Testing Documentation

This directory contains all testing-related documentation for the project.

## Test Results & Reports

### Latest Test Results
- **[TEST_RESULTS.md](./TEST_RESULTS.md)** - Latest comprehensive test results
- **[MULTI_CITY_TEST_RESULTS.md](./MULTI_CITY_TEST_RESULTS.md)** - Multi-city test results
- **[MULTI_CITY_SUCCESS_REPORT.md](./MULTI_CITY_SUCCESS_REPORT.md)** - Multi-city success metrics
- **[SIGHTSEEING_TEST_RESULTS.md](./SIGHTSEEING_TEST_RESULTS.md)** - Sightseeing service results
- **[ROUTE_OPTIMIZATION_RESULTS.md](./ROUTE_OPTIMIZATION_RESULTS.md)** - Route optimization benchmarks

## Testing Guides

### Main Guides
- **[TESTING_README.md](./TESTING_README.md)** - Main testing documentation
- **[INTEGRATION_TEST_GUIDE.md](./INTEGRATION_TEST_GUIDE.md)** - Integration testing guide
- **[QUICK_TEST_GUIDE.md](./QUICK_TEST_GUIDE.md)** - Quick testing procedures
- **[INDIVIDUAL_SERVICE_TESTING.md](./INDIVIDUAL_SERVICE_TESTING.md)** - Service-specific testing

## Test Categories

### 🧪 Unit Tests
**Location**: `service-name/tests/`
- Test individual components
- Fast execution
- High coverage

**Run**: `cd service-name/tests && pytest -v`

### 🔗 Integration Tests
**Location**: `../../tests/integration/`
- Test multiple services together
- End-to-end scenarios
- Database integration

**Run**: `pytest tests/integration/ -v`

### ⚡ Performance Tests
**Location**: `../../tests/performance/`
- Measure response times
- Benchmark optimizations
- Load testing

**Run**: `pytest tests/performance/ -v`

## Quick Commands

```bash
# Run all tests
pytest -v

# Run integration tests
pytest tests/integration/ -v

# Run with coverage
pytest --cov --cov-report=html

# Run specific test file
pytest tests/integration/test_integration.py -v

# Show test durations
pytest --duration=10
```

## Test Results Summary

### Overall Status
- ✅ **Chat Service**: 31/31 tests passing (100%)
- ✅ **Travel Planner**: All integration tests passing
- ✅ **Transport Service**: LLM fallback system working
- ✅ **Multi-City**: Comprehensive scenarios validated

### Performance Metrics
- Simple queries: < 1 second ✅
- Complex queries: < 3 seconds ✅
- Multi-city planning: < 5 seconds ✅
- Route optimization: 75% faster ✅

### Coverage
- Chat Service: High coverage
- Travel Planner: Integration tested
- Transport Service: All models tested
- Performance: Benchmarked

## Test Documentation by Service

| Service | Test Results | Test Guide |
|---------|--------------|------------|
| Chat | [Follow-up Generator Complete](../../chat-service/docs/FOLLOW_UP_GENERATOR_COMPLETE.md) | [Chat Tests README](../../chat-service/tests/README.md) |
| Planner | [Testing Summary](../../travel-planner-service/docs/TESTING_SUMMARY.md) | [Planner Tests README](../../travel-planner-service/tests/README.md) |
| Transport | [LLM Debug Complete](../../transport-service/docs/LLM_DEBUG_COMPLETE.md) | [Transport Tests README](../../transport-service/tests/README.md) |
| Sightseeing | [Results](./SIGHTSEEING_TEST_RESULTS.md) | [Sightseeing Tests README](../../sightseeing-service/tests/README.md) |

## Test Environments

### Development
- Local services
- Mock data
- Fast execution

### Integration
- All services running
- Real databases
- Full workflow

### Performance
- Production-like environment
- Realistic load
- Monitoring enabled

## Prerequisites

### Services Running
```bash
# Start all services
docker-compose up -d

# Or start individually
python chat-service/main.py
python travel-planner-service/main.py
# etc...
```

### Dependencies
```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov httpx

# Or from requirements
pip install -r requirements.txt
```

### Configuration
- ✅ Redis running (port 6379)
- ✅ PostgreSQL running (port 5432)
- ✅ API keys configured in `.env`
- ✅ Services on correct ports

## Continuous Integration

### GitHub Actions
```yaml
- name: Run Tests
  run: |
    pytest tests/integration/ -v
    pytest tests/performance/ -v
```

### Test Pipeline
1. Unit tests (per service)
2. Integration tests (all services)
3. Performance tests (benchmarks)
4. Coverage report generation

## Troubleshooting

### Tests Failing?
1. Check service status: `docker-compose ps`
2. Verify API keys in `.env` files
3. Check database connectivity
4. Review error logs

### Tests Slow?
1. Run in parallel: `pytest -n auto`
2. Use test markers: `pytest -m "not slow"`
3. Optimize test data

### Flaky Tests?
1. Add retries for network calls
2. Increase timeouts
3. Use proper fixtures
4. Check test isolation

## Contributing

### Adding Test Documentation
1. Create markdown file in this directory
2. Follow naming convention: `FEATURE_TEST_RESULTS.md`
3. Update this README
4. Link from relevant test files

### Reporting Test Results
Include in reports:
- Test environment
- Pass/fail counts
- Performance metrics
- Known issues
- Recommendations

## Best Practices

### Writing Tests
- ✅ Descriptive test names
- ✅ Clear assertions
- ✅ Proper setup/teardown
- ✅ Test isolation
- ✅ Meaningful error messages

### Documenting Tests
- ✅ Explain what is tested
- ✅ Include prerequisites
- ✅ Show example runs
- ✅ Document known issues
- ✅ Update regularly

---

**Last Updated**: January 1, 2026  
**Test Files**: 20+ across all services  
**Coverage**: High across critical paths  
**Status**: ✅ All Organized
