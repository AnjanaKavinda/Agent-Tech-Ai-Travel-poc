# Integration Tests

This directory contains integration tests that test multiple services working together.

## Test Files

### Infrastructure Tests
- `test_redis_postgres.py` - Redis and PostgreSQL integration tests
- `test_pg_quick.py` - Quick PostgreSQL tests
- `test_pg_detailed.py` - Detailed PostgreSQL tests
- `test_gemini_api.py` - Gemini API integration tests

### Service Integration Tests
- `test_integration.py` - Full system integration tests
- `test_individual_services.py` - Individual service integration tests
- `test_multi_city.py` - Multi-city trip integration tests
- `test_comprehensive_multi_city.py` - Comprehensive multi-city scenarios

## Running Integration Tests

```bash
# Run all integration tests
cd tests/integration
pytest -v

# Run specific test file
pytest test_integration.py -v

# Run with detailed output
pytest -v -s
```

## Prerequisites

### Services Must Be Running
```bash
# Start all services
docker-compose up -d

# Or start individually
python chat-service/main.py
python travel-planner-service/main.py
python transport-service/main.py
# etc...
```

### Environment Setup
- Redis running on port 6379
- PostgreSQL running on port 5432
- All API keys configured in `.env` files
- All services accessible on their respective ports

## Test Categories

### 🔗 Infrastructure Integration
- Database connectivity
- Cache functionality
- API availability

### 🌐 Service-to-Service Integration
- Chat to Planner communication
- Planner to other services
- End-to-end workflows

### 🗺️ Multi-City Integration
- Complex itinerary planning
- Cross-city coordination
- Route optimization

## Expected Results

All integration tests should pass when:
- ✅ All services are running
- ✅ Databases are accessible
- ✅ API keys are valid
- ✅ Network connectivity is good

## Troubleshooting

### Tests Failing?
1. Check all services are running: `docker-compose ps`
2. Verify database connections
3. Check API keys in `.env` files
4. Review service logs for errors

### Slow Tests?
- Integration tests may take longer than unit tests
- Consider running in parallel with `pytest -n auto`
- Use `-k` flag to run specific tests

## Documentation

See `../../docs/testing/` for:
- Test results and reports
- Testing guides
- Performance benchmarks
