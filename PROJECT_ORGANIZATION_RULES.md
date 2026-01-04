# ⚠️ IMPORTANT: Project Organization Rules

**Date**: January 4, 2026  
**Status**: Mandatory for all future work

---

## 🚨 CRITICAL RULES

### **Rule #1: Documentation Files**

✅ **DO**: Create all `.md` files in `docs/<category>/`

❌ **DON'T**: Create `.md` files in root directory

**Categories:**
- `docs/setup/` - Installation, deployment, configuration
- `docs/guides/` - How-to guides, references
- `docs/optimization/` - Performance improvements
- `docs/testing/` - Test plans, results
- `docs/architecture/` - System design
- `docs/features/` - New feature docs
- `docs/fixes/` - Bug fix documentation
- `docs/legacy/` - Old docs (reference only)

---

### **Rule #2: Test Files**

✅ **DO**: Create all test files in `tests/<category>/`

❌ **DON'T**: Create test files in root directory

**Categories:**
- `tests/integration/` - Integration tests
- `tests/unit/` - Unit tests
- `tests/performance/` - Performance tests
- `tests/service-specific/` - Service-specific tests

---

### **Rule #3: Root Directory**

**Only these files should be in root:**
- `README.md` - Main project readme
- `docker-compose.yml` - Docker configuration
- `DOCUMENTATION_ORGANIZED.md` - Organization summary
- `.env` files (if needed)
- `.gitignore`, `.dockerignore`, etc.

**Everything else goes in:**
- `docs/` - Documentation
- `tests/` - Tests
- `<service-name>/` - Service code

---

## 📁 Current Organization

```
Project Root
├── README.md ✅ (main readme only)
├── DOCUMENTATION_ORGANIZED.md ✅ (this file)
├── docker-compose.yml ✅
│
├── docs/ ✅ (ALL documentation)
│   ├── INDEX.md
│   ├── setup/
│   ├── guides/
│   ├── optimization/
│   ├── testing/
│   ├── architecture/
│   ├── features/
│   ├── fixes/
│   └── legacy/
│
├── tests/ ✅ (ALL tests)
│   ├── INDEX.md
│   ├── integration/
│   ├── unit/
│   ├── performance/
│   └── service-specific/
│
└── <service-folders>/ ✅ (service code)
```

---

## ✅ Examples: Correct File Placement

### **Creating Setup Documentation:**
```bash
# ❌ WRONG
touch SETUP_GUIDE.md

# ✅ CORRECT
touch docs/setup/SETUP_GUIDE.md
```

### **Creating Test File:**
```bash
# ❌ WRONG
touch test_new_feature.py

# ✅ CORRECT
touch tests/unit/test_new_feature.py
```

### **Creating Optimization Doc:**
```bash
# ❌ WRONG
touch NEW_OPTIMIZATION.md

# ✅ CORRECT
touch docs/optimization/NEW_OPTIMIZATION.md
```

---

## 📊 Benefits of This Organization

✅ **Clean Root** - Easy to navigate, professional  
✅ **Easy to Find** - Docs organized by purpose  
✅ **Scalable** - Can add hundreds of docs  
✅ **Maintainable** - Clear structure  
✅ **Professional** - Industry standard  

---

## 🔍 Finding Files

**Looking for documentation?**
→ Check `docs/INDEX.md`

**Looking for tests?**
→ Check `tests/INDEX.md`

**Not sure where something is?**
→ Search: `Get-ChildItem -Recurse -Filter "filename.md"`

---

## 📝 Checklist for New Files

Before creating any file, ask:

- [ ] Is it documentation? → `docs/<category>/`
- [ ] Is it a test? → `tests/<category>/`
- [ ] Is it service code? → `<service-name>/`
- [ ] Is it configuration? → `docs/setup/` or service folder
- [ ] Is it a guide? → `docs/guides/`

**Never default to root directory!**

---

## ⚠️ What Happens If You Violate These Rules?

- ❌ Root directory gets cluttered again
- ❌ Hard to find documentation
- ❌ Looks unprofessional
- ❌ Difficult to maintain
- ❌ Need to reorganize again

---

## ✅ Summary

**Remember:**
1. **Documentation** → `docs/<category>/`
2. **Tests** → `tests/<category>/`
3. **Root directory** → Only essential files

**Always check `docs/INDEX.md` and `tests/INDEX.md` for navigation.**

---

**Status**: ✅ Mandatory Rules  
**Organized**: January 4, 2026  
**Files Organized**: 86 total (64 docs + 22 tests)
