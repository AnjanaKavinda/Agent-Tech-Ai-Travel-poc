# Quick Reference: New Project Structure

## 📁 Where to Find Things

### Tests
```bash
# All tests are now in service-specific tests/ folders
chat-service/tests/
travel-planner-service/tests/
transport-service/tests/
sightseeing-service/tests/
# etc...
```

### Documentation
```bash
# All docs are now in service-specific docs/ folders
chat-service/docs/
travel-planner-service/docs/
transport-service/docs/
sightseeing-service/docs/
# etc...
```

## 🚀 Common Commands

### Running Tests

```bash
# Run tests for a specific service
cd chat-service/tests
pytest -v

# Run all tests in project
pytest */tests/ -v

# Run with coverage
pytest */tests/ --cov --cov-report=html
```

### Finding Files

```bash
# Find all test files
find . -name "test_*.py" -path "*/tests/*"

# Find all documentation
find . -name "*.md" -path "*/docs/*"

# Find specific doc
grep -r "logging" */docs/*.md
```

### Adding New Content

```bash
# Add new test
touch service-name/tests/test_new_feature.py

# Add new documentation
touch service-name/docs/NEW_FEATURE_DOC.md

# Don't forget to update the README!
nano service-name/tests/README.md
```

## 📋 What Changed

### Before ❌
```
service/
├── main.py
├── test_something.py        ← Mixed with source
├── README.md                ← Hard to find docs
└── FEATURE_DOC.md          ← Scattered
```

### After ✅
```
service/
├── main.py                  ← Clean source
├── tests/                  ← All tests here
│   ├── README.md
│   └── test_something.py
└── docs/                   ← All docs here
    ├── README.md
    └── FEATURE_DOC.md
```

## 📊 Files Moved

| Service | Tests | Docs |
|---------|-------|------|
| Chat Service | 2 | 6 |
| Travel Planner | 3 | 6 |
| Transport | 4 | 10 |
| Sightseeing | 0 | 3 |

## ✅ No Breaking Changes

- Import paths still work ✅
- Tests still run ✅
- Documentation still accessible ✅
- CI/CD may need path updates ⚠️

## 📚 Full Documentation

See `PROJECT_REORGANIZATION_COMPLETE.md` for complete details.

---

**Quick Tip**: Each `tests/` and `docs/` folder has its own README.md explaining what's inside!
