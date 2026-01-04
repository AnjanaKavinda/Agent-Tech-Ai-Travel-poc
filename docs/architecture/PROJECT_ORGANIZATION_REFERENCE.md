# Project Organization - Quick Reference 📚

**Last Updated**: January 1, 2026  
**Status**: ✅ Fully Organized

---

## 🗂️ Directory Structure

```
Agent-Tech-Ai-Travel-poc/
│
├── 📁 tests/                                    # Root-level tests
│   ├── 📄 README.md                            # Test guide
│   ├── 📁 integration/                          # Integration tests (8 files)
│   │   ├── 📄 README.md
│   │   ├── test_integration.py
│   │   ├── test_individual_services.py
│   │   ├── test_multi_city.py
│   │   ├── test_comprehensive_multi_city.py
│   │   ├── test_redis_postgres.py
│   │   ├── test_pg_quick.py
│   │   ├── test_pg_detailed.py
│   │   └── test_gemini_api.py
│   └── 📁 performance/                          # Performance tests (3 files)
│       ├── 📄 README.md
│       ├── test_parallel_performance.py
│       ├── test_quick_comparison.py
│       └── test_route_optimization.py
│
├── 📁 docs/                                     # Project documentation
│   ├── 📄 README.md                            # Main docs index
│   ├── 📄 ROOT_REORGANIZATION_COMPLETE.md      # Reorg details
│   ├── 📁 testing/                              # Testing docs (10 files)
│   │   ├── 📄 README.md
│   │   ├── TEST_RESULTS.md
│   │   ├── TESTING_README.md
│   │   ├── INTEGRATION_TEST_GUIDE.md
│   │   ├── QUICK_TEST_GUIDE.md
│   │   ├── INDIVIDUAL_SERVICE_TESTING.md
│   │   ├── MULTI_CITY_TEST_RESULTS.md
│   │   ├── MULTI_CITY_SUCCESS_REPORT.md
│   │   ├── SIGHTSEEING_TEST_RESULTS.md
│   │   └── ROUTE_OPTIMIZATION_RESULTS.md
│   ├── 📁 services/                             # Service docs (cross-cutting)
│   ├── Infrastructure Docs (5 files)
│   │   ├── REDIS_POSTGRES_SETUP.md
│   │   ├── REDIS_POSTGRES_STATUS.md
│   │   ├── DATABASE_FIX.md
│   │   ├── CORRECTED_SERVICE_PORTS.md
│   │   └── SERVICE_STARTUP_GUIDE.md
│   ├── Development Docs (1 file)
│   │   └── IMPLEMENTATION_GUIDE.md
│   ├── Optimization Docs (6 files)
│   │   ├── OPTIMIZATION_STRATEGY.md
│   │   ├── OPTIMIZATION_VISUAL_SUMMARY.md
│   │   ├── PARALLEL_PROCESSING.md
│   │   ├── PROJECT_OPTIMIZATION_SUMMARY.md
│   │   ├── SUMMARY_OPTIMIZATION.md
│   │   └── DURATION_BASED_RECOMMENDATIONS.md
│   └── Bug Fixes (1 file)
│       └── BUG_FIX_NONETYPE_AND_QUOTA.md
│
├── 🤖 chat-service/
│   ├── 📁 docs/                                 # Chat service docs (19 files)
│   │   ├── 📄 README.md
│   │   ├── Chat Service Docs (7 files)
│   │   ├── API/Auth Docs (5 files)
│   │   └── Other Docs (6 files)
│   ├── 📁 tests/                                # Chat service tests (2 files)
│   │   ├── 📄 README.md
│   │   ├── test_multi_agents.py
│   │   └── test_utility_funcs.py
│   └── [source files]
│
├── 🗺️ travel-planner-service/
│   ├── 📁 docs/                                 # Planner docs (6 files)
│   │   └── 📄 README.md
│   ├── 📁 tests/                                # Planner tests (3 files)
│   │   └── 📄 README.md
│   └── [source files]
│
├── 🚗 transport-service/
│   ├── 📁 docs/                                 # Transport docs (16 files)
│   │   ├── 📄 README.md
│   │   ├── Transport Service Docs (6 files)
│   │   └── Other Docs (9 files)
│   ├── 📁 tests/                                # Transport tests (4 files)
│   │   └── 📄 README.md
│   └── [source files]
│
├── 🏛️ sightseeing-service/
│   ├── 📁 docs/                                 # Sightseeing docs (3 files)
│   │   └── 📄 README.md
│   ├── 📁 tests/                                # Ready for tests
│   │   └── 📄 README.md
│   └── [source files]
│
├── 🏨 accommodation-service/
│   ├── 📁 docs/
│   ├── 📁 tests/
│   └── [source files]
│
├── 🍽️ dining-service/
│   ├── 📁 docs/
│   ├── 📁 tests/
│   └── [source files]
│
├── ✈️ flight-service/
│   ├── 📁 docs/
│   ├── 📁 tests/
│   └── [source files]
│
├── 💾 memory-service/
│   ├── 📁 docs/
│   ├── 📁 tests/
│   └── [source files]
│
├── 👤 user-service/
│   ├── 📁 docs/
│   ├── 📁 tests/
│   └── [source files]
│
├── 🔐 auth-service/
│   ├── 📁 docs/
│   ├── 📁 tests/
│   └── [source files]
│
├── 🔧 shared/                                   # Shared utilities
│   └── [shared code]
│
├── 📄 README.md                                 # Main project README
├── 📄 docker-compose.yml                        # Docker setup
├── 📄 check_services.py                         # Service health check
├── 📄 run_integration_test.py                   # Test runner
└── [other root files]
```

---

## 🚀 Quick Commands

### Running Tests

```bash
# All tests
pytest -v

# Integration tests only
pytest tests/integration/ -v

# Performance tests only
pytest tests/performance/ -v

# Specific test file
pytest tests/integration/test_integration.py -v

# With coverage
pytest --cov --cov-report=html

# Run tests in parallel
pytest -n auto
```

### Finding Documentation

```bash
# Main documentation index
cat docs/README.md

# Test documentation
cat tests/README.md

# Testing guides
cat docs/testing/README.md

# Service documentation
ls chat-service/docs/
ls transport-service/docs/
```

### Navigating Structure

```bash
# View tests
tree tests/

# View docs
tree docs/

# View service structure
tree chat-service/

# Find specific docs
find . -name "*OPTIMIZATION*.md"

# Search in docs
grep -r "performance" docs/
```

---

## 📊 File Statistics

| Category | Count | Location |
|----------|-------|----------|
| **Root-Level Tests** | | |
| Integration Tests | 8 | `tests/integration/` |
| Performance Tests | 3 | `tests/performance/` |
| **Root-Level Docs** | | |
| Testing Documentation | 10 | `docs/testing/` |
| Project Documentation | 15 | `docs/` |
| **Service-Specific** | | |
| Chat Service Docs | 19 | `chat-service/docs/` |
| Chat Service Tests | 2 | `chat-service/tests/` |
| Transport Service Docs | 16 | `transport-service/docs/` |
| Transport Service Tests | 4 | `transport-service/tests/` |
| Planner Service Docs | 6 | `travel-planner-service/docs/` |
| Planner Service Tests | 3 | `travel-planner-service/tests/` |
| Other Service Docs | 3 | `sightseeing-service/docs/` |
| **TOTAL** | **89+** | **Organized** |

---

## 🎯 Finding What You Need

### I need to...

#### 🧪 Run Tests
→ See: `tests/README.md`  
→ Quick: `pytest tests/integration/ -v`

#### 📖 Read Documentation
→ Main index: `docs/README.md`  
→ Testing: `docs/testing/README.md`  
→ Service-specific: `service-name/docs/README.md`

#### 🔧 Set Up the Project
→ Guide: `docs/SERVICE_STARTUP_GUIDE.md`  
→ Database: `docs/REDIS_POSTGRES_SETUP.md`

#### ⚡ Optimize Performance
→ Strategy: `docs/OPTIMIZATION_STRATEGY.md`  
→ Results: `docs/PROJECT_OPTIMIZATION_SUMMARY.md`

#### 🐛 Fix Bugs
→ Common fixes: `docs/BUG_FIX_NONETYPE_AND_QUOTA.md`  
→ Database: `docs/DATABASE_FIX.md`

#### 🤖 Understand a Service
→ Chat: `chat-service/docs/README.md`  
→ Transport: `transport-service/docs/README.md`  
→ Planner: `travel-planner-service/docs/README.md`

---

## 📝 Key Documentation Files

### Essential Reading
| Document | Purpose |
|----------|---------|
| `README.md` | Main project overview |
| `tests/README.md` | Testing guide |
| `docs/README.md` | Documentation index |
| `docs/ROOT_REORGANIZATION_COMPLETE.md` | Reorganization details |

### Getting Started
| Document | Purpose |
|----------|---------|
| `docs/SERVICE_STARTUP_GUIDE.md` | How to start services |
| `docs/REDIS_POSTGRES_SETUP.md` | Database setup |
| `docs/IMPLEMENTATION_GUIDE.md` | Development guidelines |

### Testing
| Document | Purpose |
|----------|---------|
| `tests/README.md` | Main test guide |
| `tests/integration/README.md` | Integration testing |
| `tests/performance/README.md` | Performance testing |
| `docs/testing/TESTING_README.md` | Comprehensive testing guide |

### Performance
| Document | Purpose |
|----------|---------|
| `docs/OPTIMIZATION_STRATEGY.md` | Optimization approach |
| `docs/PARALLEL_PROCESSING.md` | Concurrent processing |
| `docs/PROJECT_OPTIMIZATION_SUMMARY.md` | Results summary |

---

## 🏗️ Architecture Overview

### Service Organization
Each service follows this pattern:
```
service-name/
├── docs/              # Service documentation
│   └── README.md     # Service overview
├── tests/            # Service tests
│   └── README.md     # Test guide
├── db/               # Database models (if applicable)
├── main.py           # Service entry point
└── requirements.txt  # Dependencies
```

### Test Organization
Tests are organized by type:
```
tests/
├── integration/      # Cross-service tests
├── performance/      # Benchmarks
└── [unit tests in services]
```

### Documentation Organization
Docs are organized by scope:
```
docs/
├── testing/          # Testing documentation
├── services/         # Cross-service docs
├── [infrastructure]  # Setup & config
├── [optimization]    # Performance docs
└── [development]     # Dev guides
```

---

## 🔄 Recent Changes

### January 1, 2026 - Root Reorganization
- ✅ Created `tests/` structure
- ✅ Created `docs/` structure
- ✅ Moved 52 files to proper locations
- ✅ Created 5 comprehensive README files
- ✅ Established clear organization patterns

### Previous - Service Reorganization
- ✅ Created `docs/` in all 10 services
- ✅ Created `tests/` in all 10 services
- ✅ Moved 25+ service-specific docs
- ✅ Moved 9+ service-specific tests
- ✅ Created service-level README files

---

## 💡 Best Practices

### Adding New Tests
1. **Integration tests** → `tests/integration/`
2. **Performance tests** → `tests/performance/`
3. **Service tests** → `service-name/tests/`
4. Update relevant README

### Adding New Documentation
1. **Project-wide** → `docs/`
2. **Testing-related** → `docs/testing/`
3. **Service-specific** → `service-name/docs/`
4. Update relevant README

### Naming Conventions
- **Tests**: `test_feature_name.py`
- **Docs**: `FEATURE_NAME.md` or `FEATURE_DESCRIPTION.md`
- **Services**: `service-name-service/`

---

## 🎓 For New Team Members

### Start Here
1. Read `README.md` (project overview)
2. Read `docs/SERVICE_STARTUP_GUIDE.md` (setup)
3. Read `tests/README.md` (testing)
4. Explore `docs/README.md` (all documentation)

### Essential Commands
```bash
# Clone and setup
git clone <repo>
cd Agent-Tech-Ai-Travel-poc

# Install dependencies
pip install -r requirements.txt

# Start services
docker-compose up -d

# Run tests
pytest -v

# View structure
tree -L 2
```

---

## 🔍 Search Tips

```bash
# Find all test files
find . -name "test_*.py"

# Find all documentation
find . -name "*.md"

# Search in documentation
grep -r "keyword" docs/

# Search in tests
grep -r "test_function" tests/

# Find service docs
ls */docs/
```

---

## ✅ Verification Checklist

- ✅ All tests in `tests/` directories
- ✅ All docs in `docs/` directories
- ✅ Every service has `docs/` and `tests/`
- ✅ README files in all directories
- ✅ Clean root directory
- ✅ Logical organization
- ✅ Easy navigation

---

## 📞 Quick Help

**Problem**: Can't find a file  
**Solution**: Check this document or relevant README

**Problem**: Tests not running  
**Solution**: See `tests/README.md`

**Problem**: Need documentation  
**Solution**: See `docs/README.md`

**Problem**: Service not starting  
**Solution**: See `docs/SERVICE_STARTUP_GUIDE.md`

---

**Status**: ✅ Fully Organized  
**Last Updated**: January 1, 2026  
**Maintainer**: Your Team  

🎉 **Enjoy your professionally organized project!**
