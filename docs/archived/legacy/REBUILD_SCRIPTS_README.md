# Build & Rebuild Scripts

This folder contains PowerShell scripts to rebuild services with automatic cache clearing.

## Quick Start

### Rebuild Chat Service (Recommended)
```powershell
.\rebuild-chat-clean.ps1
```

This script will:
1. ✅ Stop the chat service
2. ✅ Remove old containers
3. ✅ Clear ALL Docker cache (frees disk space)
4. ✅ Rebuild from scratch (no cache)
5. ✅ Start the service
6. ✅ Show logs and status

**Build time**: ~2-3 minutes

---

## Why Clear Cache?

When you modify:
- Environment variables (.env files)
- Python code (multi_agents.py, agent_prompts_schemas.py, etc.)
- Dependencies (requirements.txt)
- Docker configuration

**You MUST clear cache** to ensure changes take effect!

### ❌ Problem (Without Cache Clear)
```powershell
docker-compose build chat-service    # May use cached layers
docker-compose up -d chat-service    # Old code still running!
```

### ✅ Solution (With Cache Clear)
```powershell
.\rebuild-chat-clean.ps1             # Clears cache automatically
                                     # Fresh build guaranteed!
```

---

##Available Scripts

### 1. `rebuild-chat-clean.ps1`
**Purpose**: Rebuild chat service with cache clearing  
**Usage**: `.\rebuild-chat-clean.ps1`  
**Best For**: After code changes, env updates, bug fixes

### 2. `rebuild-service.ps1`
**Purpose**: Rebuild ANY service with cache clearing  
**Usage**: `.\rebuild-service.ps1 <service-name>`  
**Examples**:
```powershell
.\rebuild-service.ps1 chat-service
.\rebuild-service.ps1 transport-service
.\rebuild-service.ps1 travel-planner-service
```

### 3. `rebuild-chat-service.ps1`
**Purpose**: Original rebuild script (may have emoji issues)  
**Status**: Use `rebuild-chat-clean.ps1` instead

---

## Common Tasks

### After Modifying Chat Service Code
```powershell
.\rebuild-chat-clean.ps1
```

### After Adding New Environment Variables
```powershell
# 1. Update chat-service/.env
# 2. Rebuild
.\rebuild-chat-clean.ps1
```

### After Changing Festival API Integration
```powershell
# The festival API code is in chat-service
.\rebuild-chat-clean.ps1
```

### Check If Service Is Running
```powershell
docker-compose ps chat-service
```

### View Live Logs
```powershell
docker-compose logs chat-service -f
# Press Ctrl+C to exit
```

### Restart Without Rebuild
```powershell
docker-compose restart chat-service
```

---

## Manual Cache Clearing

If you prefer to clear cache manually:

```powershell
# Stop service
docker-compose stop chat-service

# Remove container
docker-compose rm -f chat-service

# Clear ALL Docker cache
docker system prune -f --volumes

# Rebuild (no cache)
docker-compose build --no-cache chat-service

# Start service
docker-compose up -d chat-service
```

---

## Troubleshooting

### Script Won't Run
**Error**: "Execution of scripts is disabled"

**Solution**: Enable script execution (once per machine)
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Build Takes Too Long
**Normal**: First build takes 2-3 minutes (installing dependencies)  
**Subsequent**: Builds should be similar (no cache)

### Service Won't Start
**Check logs**:
```powershell
docker-compose logs chat-service --tail=50
```

**Common issues**:
- Missing environment variables → Check `.env` files
- Port conflicts → Check if port 8000 is in use
- Database not ready → Wait a few seconds and retry

### Out of Disk Space
**Clear unused Docker resources**:
```powershell
docker system prune -a --volumes
# Warning: This removes ALL unused images and volumes!
```

---

## Best Practices

### ✅ DO:
- Run `rebuild-chat-clean.ps1` after code changes
- Check logs after rebuild
- Test the service after deployment
- Clear cache when environment variables change

### ❌ DON'T:
- Use `docker-compose build` without `--no-cache` flag
- Skip cache clearing after major changes
- Forget to check logs for errors
- Deploy without testing

---

## Quick Reference

| Command | Purpose |
|---------|---------|
| `.\rebuild-chat-clean.ps1` | Rebuild chat service (clean) |
| `.\rebuild-service.ps1 <name>` | Rebuild any service (clean) |
| `docker-compose restart chat-service` | Restart without rebuild |
| `docker-compose logs chat-service -f` | View live logs |
| `docker-compose ps` | Check all services status |
| `docker system prune -f` | Clear Docker cache |

---

## Files in This Folder

- `rebuild-chat-clean.ps1` - **Main script** (recommended)
- `rebuild-service.ps1` - Generic rebuild script for any service
- `rebuild-chat-service.ps1` - Original version (deprecated)
- `REBUILD_SCRIPTS_README.md` - This file

---

## Support

If you encounter issues:
1. Check the logs: `docker-compose logs chat-service --tail=50`
2. Verify .env files exist in correct locations
3. Ensure Docker Desktop is running
4. Check available disk space

**Last Updated**: February 7, 2026
