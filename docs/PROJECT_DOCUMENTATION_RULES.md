# Documentation Organization Rules

**Last Updated**: February 6, 2026  
**Status**: ✅ Active Policy  

---

## 🎯 Purpose

This document defines **strict rules** for where documentation should be placed in the project. Following these rules ensures:
- ✅ Clean, navigable project structure
- ✅ Easy to find documentation
- ✅ Consistent organization across the project

---

## 📂 Directory Structure

```
Agent-Tech-Ai-Travel-poc/
│
├── README.md                          ← ONLY .md file allowed in root!
├── docker-compose.yml
├── *.py (root-level scripts)
│
├── docs/                              ← ALL project documentation goes here
│   ├── architecture/                  ← System architecture & design
│   ├── features/                      ← Feature implementations
│   ├── fixes/                         ← Bug fixes & resolutions
│   ├── guides/                        ← User guides & how-tos
│   ├── setup/                         ← Setup & configuration
│   ├── optimization/                  ← Performance improvements
│   ├── testing/                       ← Testing guides & reports
│   ├── services/                      ← Service-specific docs
│   ├── legacy/                        ← Historical documentation
│   ├── INDEX.md                       ← Navigation index
│   └── DOCUMENTATION_NAVIGATION.md    ← Quick navigation
│
├── tests/                             ← Testing code & documentation
│   ├── INDEX.md                       ← Test index
│   ├── README.md                      ← Test overview
│   ├── integration/
│   │   └── README.md                  ← Integration test docs
│   └── performance/
│       └── README.md                  ← Performance test docs
│
└── {service-name}/                    ← Individual services
    ├── README.md                      ← Service-specific README (allowed)
    ├── main.py
    ├── docs/                          ← Service-specific documentation
    │   ├── README.md
    │   ├── REFACTORING_SUMMARY.md
    │   └── QUICK_REFERENCE.md
    └── tests/
        └── README.md                  ← Service test documentation
```

---

## 🚫 ROOT DIRECTORY RULES

### **ALLOWED in Root** ✅

Only these file types are allowed in the project root:

1. **`README.md`** - Main project documentation (ONLY .md file allowed!)
2. **Configuration Files**:
   - `docker-compose.yml`
   - `.env`, `.env.example`
   - `.gitignore`, `.dockerignore`
   - `pyproject.toml`, `setup.py`
3. **Scripts** (Python/PowerShell):
   - `*.py` (e.g., `geminitest.py`, `test_integration.py`)
   - `*.ps1` (e.g., `check-root-docs.ps1`, `start_services_for_test.ps1`)
4. **CI/CD Files**:
   - `.github/`, `.gitlab-ci.yml`

### **NOT ALLOWED in Root** ❌

These must be in appropriate subdirectories:

- ❌ **Any `.md` files** except `README.md` → Move to `docs/`
- ❌ **Feature documentation** → `docs/features/`
- ❌ **Fix documentation** → `docs/fixes/`
- ❌ **Guides** → `docs/guides/`
- ❌ **Architecture docs** → `docs/architecture/`
- ❌ **Test documentation** → `docs/testing/` or `tests/`
- ❌ **Service-specific docs** → `{service}/docs/`

---

## 📁 Documentation Categories

### **1. docs/architecture/** 
System architecture, design decisions, deployment architecture

**Examples**:
- `DOCKER_COMPOSE_VALIDATION.md` - Docker compose validation
- `DOCKER_COMPOSE_CLEANUP.md` - Docker compose cleanup
- `ARCHITECTURE_COMPARISON.md` - Architecture comparisons
- `DEPLOYMENT_ARCHITECTURE.md` - Deployment design

### **2. docs/features/**
Feature implementations, enhancements, new capabilities

**Examples**:
- `CONTEXT_AWARENESS_STATUS.md` - Context-aware suggestions
- `INTELLIGENT_DATE_RECOMMENDATIONS.md` - Date recommendations
- `ACCOMMODATION_FEATURE_SUMMARY.md` - Accommodation features
- `ENHANCEMENT_SUMMARY.md` - General enhancements

### **3. docs/fixes/**
Bug fixes, issue resolutions, problem diagnoses

**Examples**:
- `THREAD_ISOLATION_BUG_FIX.md` - Thread isolation fix
- `RESPONSE_DUPLICATION_FIX.md` - Response duplication fix
- `FLEXIBLE_DATE_FIX.md` - Date handling fix
- `FIX_SUMMARY.md` - Fix summaries

### **4. docs/guides/**
User guides, how-to documents, checklists

**Examples**:
- `DEPLOYMENT_GUIDE.md` - Deployment instructions
- `QUICK_START_GUIDE.md` - Quick start guide
- `STARTING_SERVICES_GUIDE.md` - Service startup guide
- `PRODUCTION_QUICK_START.md` - Production guide

### **5. docs/setup/**
Setup instructions, configuration guides, environment setup

**Examples**:
- `ENV_CONFIGURATION_GUIDE.md` - Environment configuration
- `DOCKER_DEPLOYMENT_SUCCESS.md` - Docker setup
- `QUICK_SETUP_ENV.md` - Quick environment setup
- `API_RESPONSE_FIELDS.md` - API configuration

### **6. docs/optimization/**
Performance optimizations, code improvements, efficiency enhancements

**Examples**:
- `GEMINI_OPTIMIZATION_REPORT.md` - Gemini optimizations
- `LANGGRAPH_OPTIMIZATION_COMPLETE.md` - LangGraph improvements
- `OPTIMIZATION_SUMMARY.md` - Optimization summaries
- `README_OPTIMIZATIONS.md` - README improvements

### **7. docs/testing/**
Test guides, test reports, testing strategies

**Examples**:
- `FULL_SYSTEM_TEST_GUIDE.md` - System testing guide
- `INTEGRATION_TEST_GUIDE.md` - Integration testing
- `QUICK_TEST_GUIDE.md` - Quick testing
- `INDIVIDUAL_SERVICE_TESTING.md` - Service testing

### **8. docs/services/**
Service-specific documentation (when it applies to multiple services or overall architecture)

**Examples**:
- Service integration documents
- Cross-service communication guides
- Service architecture overviews

### **9. docs/legacy/**
Historical documentation, old summaries, deprecated guides

**Examples**:
- `PROJECT_REORGANIZATION_COMPLETE.md` - Old reorganization docs
- `ROOT_DIRECTORY_CLEANUP_SUCCESS.md` - Old cleanup records
- `DOCUMENTATION_ORGANIZED.md` - Historical records
- `REORG_INDEX.md` - Old indexes

---

## 🔍 Service-Specific Documentation

Each service can have its own `docs/` folder:

```
{service-name}/
├── README.md                          ← Service overview (required)
├── main.py
├── requirements.txt
│
├── docs/                              ← Service-specific docs
│   ├── README.md                      ← Detailed service docs
│   ├── REFACTORING_SUMMARY.md         ← Service refactoring
│   ├── QUICK_REFERENCE.md             ← Quick API reference
│   └── {service}_ANALYSIS.md          ← Service analysis
│
└── tests/
    └── README.md                      ← Service test docs
```

**Examples**:
- `chat-service/docs/` - Chat service documentation
- `transport-service/docs/` - Transport service documentation
- `travel-planner-service/docs/` - Planner service documentation

---

## 🧪 Test Documentation

### **Project-Level Tests**
Located in `tests/` directory:

```
tests/
├── INDEX.md                           ← Test navigation
├── README.md                          ← Test overview
│
├── integration/
│   ├── README.md                      ← Integration test docs
│   └── test_*.py                      ← Integration tests
│
└── performance/
    ├── README.md                      ← Performance test docs
    └── test_*.py                      ← Performance tests
```

### **Service-Level Tests**
Located in `{service}/tests/` directory:

```
{service-name}/tests/
├── README.md                          ← Service test docs
├── test_*.py                          ← Service unit tests
└── conftest.py                        ← Test configuration
```

---

## 📝 When Creating New Documentation

### **Step 1: Determine Category**

Ask yourself:
1. Is this about **system architecture**? → `docs/architecture/`
2. Is this a **new feature**? → `docs/features/`
3. Is this a **bug fix**? → `docs/fixes/`
4. Is this a **user guide**? → `docs/guides/`
5. Is this about **setup/configuration**? → `docs/setup/`
6. Is this about **optimization**? → `docs/optimization/`
7. Is this about **testing**? → `docs/testing/` or `tests/`
8. Is this **service-specific**? → `{service}/docs/`
9. Is this **historical/deprecated**? → `docs/legacy/`

### **Step 2: Create in Correct Location**

```powershell
# ✅ CORRECT
New-Item "docs/features/NEW_FEATURE.md"

# ❌ WRONG - DO NOT CREATE IN ROOT!
New-Item "NEW_FEATURE.md"
```

### **Step 3: Update Index**

After creating documentation, update the relevant index:
- `docs/INDEX.md` - For project-level docs
- `tests/INDEX.md` - For test docs
- `{service}/docs/README.md` - For service docs

---

## 🛡️ Enforcement

### **Automated Check**

Run before committing:
```powershell
.\check-root-docs.ps1
```

This script will:
- ✅ Check for `.md` files in root (except README.md)
- ❌ Fail if any found
- 📁 Suggest appropriate directories

### **Pre-Commit Hook** (Optional)

Create `.git/hooks/pre-commit`:
```bash
#!/bin/bash
# Check for .md files in root (except README.md)
md_files=$(find . -maxdepth 1 -name "*.md" ! -name "README.md" -type f)
if [ -n "$md_files" ]; then
    echo "❌ ERROR: .md files found in root directory"
    echo "$md_files"
    echo "Please move them to appropriate docs/ subdirectory"
    exit 1
fi
```

### **Manual Check**

```powershell
# List all .md files in root (should only be README.md)
Get-ChildItem -Path . -Filter "*.md" -File | Select-Object Name
```

---

## 📊 Current Statistics

**As of February 6, 2026**:

| Location | File Count | Status |
|----------|------------|--------|
| Root | 1 file (README.md) | ✅ Clean |
| docs/ | 172 files | ✅ Organized |
| tests/ | 4 files | ✅ Organized |
| Service docs/ | ~20 files | ✅ Organized |
| **TOTAL** | **~197 files** | **✅ All Organized** |

---

## ✅ Benefits

Following this structure provides:

1. **Easy Navigation** - Clear categories make finding docs easy
2. **Clean Root** - Only essential files in root directory
3. **Scalability** - Easy to add new documentation
4. **Maintainability** - Clear ownership and organization
5. **Professional** - Industry-standard project structure

---

## 🎓 Summary

### **Golden Rule** 🌟

> **ONLY `README.md` should be in the project root.**  
> **ALL other documentation goes in `docs/` or service-specific `docs/` folders.**

### **Quick Decision Tree**

```
Creating new .md file?
│
├─ Is it the main README? → Root (README.md)
├─ Is it service-specific? → {service}/docs/
├─ Is it test documentation? → tests/ or {service}/tests/
└─ Is it project documentation? → docs/{category}/
```

### **Remember**

- 📝 Create docs in the **right place from the start**
- 🔍 Use `check-root-docs.ps1` before committing
- 📚 Update relevant INDEX.md files
- 🚫 **Never** create .md files in root (except README.md)

---

**Last Cleanup**: February 6, 2026 (58 files moved)  
**Status**: ✅ **ALL DOCUMENTATION ORGANIZED**  
**Enforcement**: `check-root-docs.ps1` available
