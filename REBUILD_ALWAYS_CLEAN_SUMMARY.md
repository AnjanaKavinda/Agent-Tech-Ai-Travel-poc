# ✅ Rebuild Scripts Created - Always Clear Cache

## Summary

I've created PowerShell scripts that **automatically clear Docker cache** before rebuilding services. This ensures your code changes always take effect!

---

## 🎯 Main Script (Use This)

### **`rebuild-chat-clean.ps1`**

**Usage**:
```powershell
.\rebuild-chat-clean.ps1
```

**What it does**:
1. ✅ Stops chat service
2. ✅ Removes old container
3. ✅ **Clears ALL Docker cache** (automatic!)
4. ✅ Rebuilds from scratch (no cache flag)
5. ✅ Starts service
6. ✅ Shows logs and status

**Build time**: ~2-3 minutes

---

## Why This Matters

### ❌ Problem (Before)
```powershell
# You had to remember to clear cache manually:
docker system prune -f
docker-compose build --no-cache chat-service
docker-compose up -d chat-service
```

### ✅ Solution (Now)
```powershell
# One command does everything:
.\rebuild-chat-clean.ps1
```

---

## Changes Made Today

### 1. **Updated Festival Integration** (multi_agents.py)
- Now fetches festival dates when user mentions ANY month
- Previously: Only when user said "festival" keyword
- Now: "I'm flexible in June" → Automatically fetches June festivals

### 2. **Updated AI Prompts** (agent_prompts_schemas.py)
- Added instructions to use verified festival data from API
- Clear distinction between "has verified data" vs "no data"
- AI now knows when it can state exact dates confidently

### 3. **Created Rebuild Scripts**
- `rebuild-chat-clean.ps1` - Main script (recommended)
- `rebuild-service.ps1` - For any service
- `REBUILD_SCRIPTS_README.md` - Complete documentation

---

## Files Modified

### Code Changes:
1. ✅ `chat-service/multi_agents.py`
   - Lines 360-380: Enhanced festival detection
   - Triggers on month mentions, not just festival keywords

2. ✅ `chat-service/agent_prompts_schemas.py`
   - Lines 745-835: Updated festival date handling rules
   - New: Instructions to use verified API data when available

### New Scripts:
3. ✅ `rebuild-chat-clean.ps1` - Clean rebuild script
4. ✅ `rebuild-service.ps1` - Generic rebuild script
5. ✅ `REBUILD_SCRIPTS_README.md` - Documentation

---

## Next Steps

### To Apply These Changes:

**Option 1: Wait for current build to finish**
The old rebuild script is currently running. Once it completes:
```powershell
# Next time, use the new script:
.\rebuild-chat-clean.ps1
```

**Option 2: Cancel and use new script**
```powershell
# Press Ctrl+C to cancel current build
# Then run:
.\rebuild-chat-clean.ps1
```

---

## Testing the Fix

After rebuild completes, test with:

**Request**:
```json
{
  "message": "I'm flexible with the dates in June. When would you recommend going?",
  "user_id": "demo_user9",
  "thread_id": "test_009"
}
```

**Expected Behavior**:
✅ AI fetches verified June 2026 festivals from Calendarific API
✅ Sees "Poson Full Moon Poya Day - June 29, 2026"
✅ Recommends dates like:
   - **June 2-5** (before festival)
   - **June 27-30** (experience Poson Poya on June 29)

❌ Should NOT say: "Poson Poya (June 9th)" (wrong date!)
✅ Should SAY: "Poson Poya on June 29" (correct!)

---

## How It Works Now

### Before (Broken):
```
User: "Flexible in June, when should I go?"
↓
AI: No festival data fetched (keyword "festival" not mentioned)
↓
AI guesses: "Poson Poya usually in June" (vague)
or worse: "Poson Poya (June 9th)" (wrong date!)
```

### After (Fixed):
```
User: "Flexible in June, when should I go?"
↓
multi_agents.py detects "june" in message
↓
Fetches verified festivals from Calendarific API
↓
Injects into context: "⚠️ VERIFIED: Poson Poya - June 29, 2026"
↓
AI reads verified data
↓
AI responds: "I recommend June 27-30 to experience Poson Poya on June 29!"
```

---

## Quick Reference

### Daily Workflow:
```powershell
# 1. Make code changes
# 2. Rebuild (clears cache automatically)
.\rebuild-chat-clean.ps1

# 3. Check logs
docker-compose logs chat-service -f

# 4. Test the changes
```

### Common Commands:
```powershell
# Rebuild chat service (clean)
.\rebuild-chat-clean.ps1

# Rebuild any service (clean)
.\rebuild-service.ps1 transport-service

# View logs
docker-compose logs chat-service -f

# Check status
docker-compose ps

# Restart without rebuild
docker-compose restart chat-service
```

---

## Documentation

All scripts are documented in:
- **`REBUILD_SCRIPTS_README.md`** - Complete guide
- **`REBUILD_ALWAYS_CLEAN_SUMMARY.md`** - This file

---

## Status

✅ **Festival integration improved**
✅ **AI prompts updated**
✅ **Rebuild scripts created**
✅ **Documentation written**
⏳ **Rebuild in progress** (wait for completion or use new script)

**Next**: Test with "flexible in June" request after rebuild completes!

---

**Date**: February 7, 2026
**Changes**: Festival API integration + Rebuild automation
**Scripts**: Always clear cache before rebuild
