# 🧪 Test Suite Index

**Last Updated**: January 4, 2026

---

## 📂 Test Structure

```
tests/
├── integration/        # Integration tests (5 files)
├── unit/              # Unit tests (8 files)
├── performance/       # Performance tests (3 files)
└── service-specific/  # Service tests (6 files)
```

---

## 🧪 Tests by Category

### **Integration Tests** (`integration/`)
- `run_integration_test.py` - Main test runner
- `test_accommodation_integration.py`
- `test_comprehensive_multi_city.py`
- `test_multi_city.py`
- `test_redis_postgres.py`

### **Unit Tests** (`unit/`)
- `geminitest.py`
- `test_gemini_api.py`
- `test_imports.py`
- `test_duration_restaurants.py`
- `test_enhanced_options.py`
- `test_enhanced_simple.py`
- `test_pg_detailed.py`
- `test_pg_quick.py`

### **Performance Tests** (`performance/`)
- `test_parallel_performance.py`
- `test_route_optimization.py`
- `test_quick_comparison.py`

### **Service-Specific Tests** (`service-specific/`)
- `test_dining_service.py`
- `test_sightseeing_service.py`
- `test_sightseeing_enhanced.py`
- `test_sightseeing_multi_city.py`
- `test_transport_service.py`
- `test_transport_minimal.py`

---

## 🚀 Quick Commands

```bash
# Run integration tests
python tests/integration/run_integration_test.py

# Test specific service
python tests/service-specific/test_transport_service.py

# Performance test
python tests/performance/test_parallel_performance.py
```

---

**Total**: 22 test files organized
