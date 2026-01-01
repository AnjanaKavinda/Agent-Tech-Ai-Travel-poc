# Project Documentation

This directory contains system-wide documentation for the Agent-Tech-AI-Travel project.

## Directory Structure

```
docs/
├── README.md                              # This file
├── testing/                              # Testing documentation
│   ├── TEST_RESULTS.md
│   ├── TESTING_README.md
│   ├── INTEGRATION_TEST_GUIDE.md
│   ├── QUICK_TEST_GUIDE.md
│   ├── INDIVIDUAL_SERVICE_TESTING.md
│   ├── MULTI_CITY_TEST_RESULTS.md
│   ├── MULTI_CITY_SUCCESS_REPORT.md
│   ├── SIGHTSEEING_TEST_RESULTS.md
│   └── ROUTE_OPTIMIZATION_RESULTS.md
│
├── Infrastructure & Setup
│   ├── REDIS_POSTGRES_SETUP.md
│   ├── REDIS_POSTGRES_STATUS.md
│   ├── DATABASE_FIX.md
│   ├── CORRECTED_SERVICE_PORTS.md
│   └── SERVICE_STARTUP_GUIDE.md
│
├── Development Guides
│   └── IMPLEMENTATION_GUIDE.md
│
├── Optimization & Performance
│   ├── OPTIMIZATION_STRATEGY.md
│   ├── OPTIMIZATION_VISUAL_SUMMARY.md
│   ├── PARALLEL_PROCESSING.md
│   ├── PROJECT_OPTIMIZATION_SUMMARY.md
│   ├── SUMMARY_OPTIMIZATION.md
│   └── DURATION_BASED_RECOMMENDATIONS.md
│
└── Bug Fixes & Issues
    └── BUG_FIX_NONETYPE_AND_QUOTA.md
```

## Quick Navigation

### 🚀 Getting Started
- [Service Startup Guide](./SERVICE_STARTUP_GUIDE.md) - How to start all services
- [Implementation Guide](./IMPLEMENTATION_GUIDE.md) - Development guidelines
- [Redis/PostgreSQL Setup](./REDIS_POSTGRES_SETUP.md) - Database setup

### 🧪 Testing
- [Testing README](./testing/TESTING_README.md) - Main testing guide
- [Integration Test Guide](./testing/INTEGRATION_TEST_GUIDE.md) - Integration testing
- [Quick Test Guide](./testing/QUICK_TEST_GUIDE.md) - Quick testing guide
- [Test Results](./testing/TEST_RESULTS.md) - Latest test results

### ⚡ Performance & Optimization
- [Optimization Strategy](./OPTIMIZATION_STRATEGY.md) - Overall strategy
- [Parallel Processing](./PARALLEL_PROCESSING.md) - Concurrent processing
- [Optimization Summary](./PROJECT_OPTIMIZATION_SUMMARY.md) - Results summary

### 🔧 Infrastructure
- [Database Fix](./DATABASE_FIX.md) - Database issues and fixes
- [Service Ports](./CORRECTED_SERVICE_PORTS.md) - Port configuration
- [Redis/Postgres Status](./REDIS_POSTGRES_STATUS.md) - Infrastructure status

### 🐛 Bug Fixes
- [NoneType & Quota Fix](./BUG_FIX_NONETYPE_AND_QUOTA.md) - Common bug fixes

## Service-Specific Documentation

Each service has its own `docs/` folder:

| Service | Documentation |
|---------|--------------|
| **Chat Service** | `chat-service/docs/` |
| **Travel Planner** | `travel-planner-service/docs/` |
| **Transport** | `transport-service/docs/` |
| **Sightseeing** | `sightseeing-service/docs/` |
| **Other Services** | `service-name/docs/` |

## Document Categories

### 📋 Testing Documentation
Location: `docs/testing/`
- Test results and reports
- Testing guides and procedures
- Performance benchmarks

### 🏗️ Infrastructure
Location: `docs/` (root level)
- Database setup and configuration
- Service deployment
- Port configuration
- Startup procedures

### 🎯 Optimization
Location: `docs/` (root level)
- Performance optimization strategies
- Parallel processing implementation
- Route optimization results
- Duration-based recommendations

### 🔧 Development
Location: `docs/` (root level)
- Implementation guides
- Architecture decisions
- Best practices

## Recently Added Documentation

### Reorganization (Jan 1, 2026)
- [Project Structure](../PROJECT_STRUCTURE.md)
- [Reorganization Summary](../REORGANIZATION_SUMMARY.md)
- [Reorganization Quick Reference](../REORGANIZATION_QUICK_REFERENCE.md)
- [Reorg Index](../REORG_INDEX.md)

### Main Project Docs (Root)
- [README.md](../README.md) - Main project README
- [QUICK_REFERENCE.md](../QUICK_REFERENCE.md) - Quick reference
- [DOCUMENTATION_INDEX.md](../DOCUMENTATION_INDEX.md) - Doc index

## Finding What You Need

### I need to...

#### Set up the project
→ [Service Startup Guide](./SERVICE_STARTUP_GUIDE.md)
→ [Redis/PostgreSQL Setup](./REDIS_POSTGRES_SETUP.md)

#### Run tests
→ [Testing README](./testing/TESTING_README.md)
→ [Quick Test Guide](./testing/QUICK_TEST_GUIDE.md)

#### Optimize performance
→ [Optimization Strategy](./OPTIMIZATION_STRATEGY.md)
→ [Parallel Processing](./PARALLEL_PROCESSING.md)

#### Fix a bug
→ [Bug Fix Guide](./BUG_FIX_NONETYPE_AND_QUOTA.md)
→ [Database Fix](./DATABASE_FIX.md)

#### Understand the architecture
→ [Implementation Guide](./IMPLEMENTATION_GUIDE.md)
→ [Project Structure](../PROJECT_STRUCTURE.md)

## Search Tips

```bash
# Find documentation by keyword
grep -r "keyword" docs/

# List all documentation
find docs/ -name "*.md"

# Search in testing docs
grep -r "test" docs/testing/

# Search service-specific docs
find */docs/ -name "*.md"
```

## Contributing Documentation

When adding new documentation:

1. **Choose the right location**
   - System-wide: `docs/`
   - Testing-related: `docs/testing/`
   - Service-specific: `service-name/docs/`

2. **Follow naming conventions**
   - Use UPPERCASE_WITH_UNDERSCORES.md
   - Be descriptive: `FEATURE_IMPLEMENTATION_GUIDE.md`

3. **Update this README**
   - Add link to new document
   - Update relevant section

4. **Cross-reference**
   - Link related documents
   - Reference service docs when relevant

## Maintenance

### Outdated Documentation?
- Check "Last Updated" dates in documents
- Review and update quarterly
- Archive obsolete docs

### Missing Documentation?
- Identify gaps in coverage
- Create issues for missing docs
- Contribute new documentation

---

**Last Updated**: January 1, 2026  
**Total Documents**: 30+ files organized  
**Status**: ✅ Fully Organized
