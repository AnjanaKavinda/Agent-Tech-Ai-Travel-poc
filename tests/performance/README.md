# Performance Tests

This directory contains performance and optimization tests for the travel planning system.

## Test Files

### Performance Benchmarks
- `test_parallel_performance.py` - Parallel processing performance tests
- `test_quick_comparison.py` - Quick performance comparisons
- `test_route_optimization.py` - Route optimization performance tests

## Running Performance Tests

```bash
# Run all performance tests
cd tests/performance
pytest -v

# Run with timing information
pytest -v --duration=10

# Run specific test
pytest test_parallel_performance.py -v
```

## What These Tests Measure

### ⚡ Parallel Processing
- Concurrent request handling
- Multi-threading performance
- Async operation efficiency

### 🚀 Optimization
- Route calculation speed
- Query response times
- Cache hit rates

### 📊 Comparisons
- Before/after optimization
- Different algorithm approaches
- Service response times

## Performance Targets

### Response Times
- Simple queries: < 1 second
- Complex queries: < 3 seconds
- Multi-city planning: < 5 seconds

### Throughput
- Concurrent users: 100+
- Requests per second: 50+
- Cache hit rate: > 80%

## Optimization Strategies

Tests validate these optimizations:
- ✅ Parallel API calls
- ✅ Redis caching
- ✅ Database query optimization
- ✅ Route calculation improvements
- ✅ Connection pooling

## Results

Performance test results are documented in:
- `../../docs/testing/ROUTE_OPTIMIZATION_RESULTS.md`
- `../../docs/PARALLEL_PROCESSING.md`
- `../../docs/OPTIMIZATION_VISUAL_SUMMARY.md`

## Benchmarking

To establish baseline performance:

```bash
# Run and save results
pytest --benchmark-save=baseline

# Compare with previous run
pytest --benchmark-compare=baseline
```

## Troubleshooting

### Inconsistent Results?
- Run tests multiple times for average
- Ensure system is not under heavy load
- Check for background processes affecting performance

### Tests Taking Too Long?
- Consider running a subset: `pytest -k "quick"`
- Use parallel execution: `pytest -n auto`
- Reduce test data size

## Best Practices

1. **Run in isolation** - No other heavy processes
2. **Multiple runs** - Average results over 3-5 runs
3. **Document changes** - Note any code changes affecting performance
4. **Monitor resources** - CPU, memory, network usage
5. **Use realistic data** - Test with production-like datasets
