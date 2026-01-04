# Unused Files Audit

**Date:** January 4, 2026  
**Purpose:** Identify potentially unused files that can be safely removed or archived

---

## Executive Summary

✅ **Found:** 8 potentially unused files  
📦 **Total Size:** ~150KB (estimated)  
⚠️ **Risk Level:** Low - These are either test files, debugging utilities, or legacy code

---

## 🔴 DEFINITELY UNUSED FILES (Safe to Delete)

### 1. **`chat-service/ids.py`** 
**Status:** ❌ UNUSED  
**Size:** ~12 lines  
**Purpose:** ID generation utility using ULID  
**Evidence:**
- No imports found in entire codebase
- Not referenced in any service
- Likely replaced by built-in UUID functionality

**Recommendation:** ✅ **DELETE** - Move to archive or delete

---

### 2. **`transport-service/restaurant_enrichment.py`**
**Status:** ❌ UNUSED  
**Size:** ~126 lines  
**Purpose:** Restaurant enrichment functionality for transport service  
**Evidence:**
- No imports found in entire codebase
- Only mentioned in documentation (REFACTORING_SUMMARY.md)
- Not used in main.py or any other module

**Recommendation:** ✅ **DELETE** - Move to archive or delete

---

### 3. **`memory-service/_connect_inspect_chrome.py`**
**Status:** ❌ UNUSED  
**Size:** ~29 lines  
**Purpose:** ChromaDB inspection/debugging utility  
**Evidence:**
- No imports found in entire codebase
- Debug/inspection script only
- Hardcoded values (user_id="0745", run_id="car")

**Recommendation:** ✅ **DELETE** - Development debugging tool, not needed in production

---

### 4. **`final_itinerary (1).json`**
**Status:** ❌ UNUSED  
**Size:** ~575 lines (~30KB)  
**Purpose:** Sample itinerary output (test data)  
**Evidence:**
- Not referenced anywhere in code
- Appears to be a saved test output
- Contains sample data for Anuradhapura, Sri Lanka trip

**Recommendation:** 🔄 **MOVE** - Move to `tests/fixtures/` or `docs/examples/` if needed as reference, otherwise delete

---

### 5. **`transport-service/test.json`**
**Status:** ❌ UNUSED  
**Size:** Unknown (appears to be large test data)  
**Purpose:** Test data for transport service  
**Evidence:**
- Not referenced in code
- Contains candidate data for sightseeing/dining
- Debugging/development file

**Recommendation:** 🔄 **MOVE** - Move to `tests/fixtures/transport-service/` or delete

---

## 🟡 POSSIBLY UNUSED FILES (Review Needed)

### 6. **`tests/unit/geminitest.py`**
**Status:** ⚠️ POSSIBLY UNUSED  
**Purpose:** Gemini API testing  
**Evidence:**
- Located in tests/unit/ (properly organized)
- Only mentioned in documentation INDEX files
- Not part of any test suite

**Recommendation:** 🔍 **REVIEW** - Check if it's a standalone test script or should be integrated into test suite

---

### 7. **`check_services_simple.py`**
**Status:** ✅ ACTIVELY USED  
**Purpose:** Simple service health check  
**Evidence:**
- Referenced in multiple documentation files
- Used in testing guides (TESTING_README.md, QUICK_TEST_GUIDE.md, INTEGRATION_TEST_GUIDE.md)
- Part of testing workflow

**Recommendation:** ✅ **KEEP** - This is actively used

---

### 8. **`check_services.py`**
**Status:** ✅ ACTIVELY USED  
**Purpose:** Comprehensive service health check  
**Evidence:**
- Companion to check_services_simple.py
- Part of testing infrastructure

**Recommendation:** ✅ **KEEP** - This is actively used

---

## 🟢 POTENTIALLY UNUSED SCRIPTS (Utility Scripts)

### 9. **`restart_chat_service.ps1`**
**Status:** ⚠️ NO DOCUMENTATION REFERENCES  
**Purpose:** Restart chat service (kill port 8006, clear cache, restart)  
**Evidence:**
- Not mentioned in any documentation
- Useful utility script for development
- 53 lines of PowerShell

**Recommendation:** 📝 **DOCUMENT** - Keep but add to docs/setup/ or docs/guides/

---

### 10. **`setup_redis_postgres.ps1`**
**Status:** ⚠️ NO DOCUMENTATION REFERENCES  
**Purpose:** Quick setup for Redis & PostgreSQL with Docker  
**Evidence:**
- Not mentioned in any documentation
- 131 lines of PowerShell
- Useful for development setup

**Recommendation:** 📝 **DOCUMENT** - Keep but add to docs/setup/ or reference in main README

---

## 📊 Summary by Category

### Definitely Unused (Safe to Delete)
1. ❌ `chat-service/ids.py`
2. ❌ `transport-service/restaurant_enrichment.py`
3. ❌ `memory-service/_connect_inspect_chrome.py`
4. ❌ `final_itinerary (1).json`
5. ❌ `transport-service/test.json`

### Utility Scripts (Document or Keep)
1. 📝 `restart_chat_service.ps1` - Add to documentation
2. 📝 `setup_redis_postgres.ps1` - Add to documentation
3. ✅ `check_services.py` - Keep (actively used)
4. ✅ `check_services_simple.py` - Keep (actively used)

### Test Files (Review)
1. 🔍 `tests/unit/geminitest.py` - Review if needed

---

## 🎯 Recommended Actions

### **Immediate Actions (High Priority)**

```powershell
# 1. Delete unused Python files
Remove-Item "chat-service/ids.py"
Remove-Item "transport-service/restaurant_enrichment.py"
Remove-Item "memory-service/_connect_inspect_chrome.py"

# 2. Move test data to proper locations
New-Item -ItemType Directory -Path "tests/fixtures" -Force
Move-Item "final_itinerary (1).json" "tests/fixtures/sample_itinerary.json"
Move-Item "transport-service/test.json" "tests/fixtures/transport-service-test-data.json"
```

### **Medium Priority**

```powershell
# 3. Document utility scripts
# Add restart_chat_service.ps1 to docs/setup/UTILITY_SCRIPTS.md
# Add setup_redis_postgres.ps1 to docs/setup/QUICK_SETUP.md
```

### **Low Priority**

```powershell
# 4. Review geminitest.py
# Decide if it should be part of test suite or deleted
```

---

## 💾 Estimated Space Savings

After cleanup:
- **~5 files deleted:** ~3-5KB
- **~2 files moved:** ~30KB (better organized)
- **Total cleanup:** ~35KB + improved organization

---

## ⚠️ Safety Notes

1. **Before deletion, create a backup:**
   ```powershell
   # Create backup folder
   New-Item -ItemType Directory -Path "backup_unused_files" -Force
   
   # Copy files to backup
   Copy-Item "chat-service/ids.py" "backup_unused_files/"
   Copy-Item "transport-service/restaurant_enrichment.py" "backup_unused_files/"
   Copy-Item "memory-service/_connect_inspect_chrome.py" "backup_unused_files/"
   Copy-Item "final_itinerary (1).json" "backup_unused_files/"
   Copy-Item "transport-service/test.json" "backup_unused_files/"
   ```

2. **Test after cleanup:**
   ```powershell
   # Run all tests to ensure nothing breaks
   docker-compose up -d
   python check_services_simple.py
   pytest tests/
   ```

3. **Git tracking:**
   ```powershell
   # If files are tracked in git, use git rm
   git rm chat-service/ids.py
   git rm transport-service/restaurant_enrichment.py
   git rm memory-service/_connect_inspect_chrome.py
   git commit -m "Remove unused files identified in audit"
   ```

---

## 📝 Notes for Future

1. **Regular audits:** Run unused file audits quarterly
2. **Import tracking:** Use tools like `vulture` to detect unused code:
   ```powershell
   pip install vulture
   vulture . --min-confidence 80
   ```
3. **Documentation:** Always document utility scripts in proper docs/
4. **Test data:** Always store test data in `tests/fixtures/`

---

## 🔍 How This Audit Was Performed

**Method:**
1. ✅ Listed all files in project root
2. ✅ Searched codebase for imports/references using `grep_search`
3. ✅ Checked documentation references
4. ✅ Analyzed file purposes and contexts
5. ✅ Cross-referenced with active services

**Tools Used:**
- `grep_search` for code references
- `file_search` for file patterns
- `read_file` for file content analysis
- Documentation cross-referencing

---

## ✅ Conclusion

**Total unused files found:** 8 files  
**Safe to delete immediately:** 5 files  
**Needs documentation:** 2 files  
**Review needed:** 1 file

**Impact:** Low-risk cleanup that will improve project organization and reduce clutter.

---

**Last Updated:** January 4, 2026  
**Next Review:** April 2026 (Quarterly)
