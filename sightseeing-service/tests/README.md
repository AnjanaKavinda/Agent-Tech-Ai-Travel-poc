# Sightseeing Service Tests

This directory contains all test files for the sightseeing service.

## Test Files

Currently, no test files are present in this directory. Tests may be located in the root directory or need to be created.

## Recommended Tests

The following tests should be created for this service:

### `test_sightseeing_basic.py`
- Test basic attraction recommendations
- Test search and filtering
- Test response formatting

### `test_sightseeing_integration.py`
- Test integration with other services
- Test multi-city recommendations
- Test route optimization

### `test_sightseeing_performance.py`
- Test response times
- Test caching effectiveness
- Test concurrent request handling

## Running Tests

```bash
# When tests are created, run with:
pytest -v

# Run with coverage
pytest --cov=.. --cov-report=html
```

## Test Requirements

```bash
pip install pytest pytest-asyncio httpx
```

## Documentation

See `../docs/` for service documentation and implementation details.
