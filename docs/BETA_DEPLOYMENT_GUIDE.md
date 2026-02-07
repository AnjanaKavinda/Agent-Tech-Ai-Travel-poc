# 🚀 Beta Release Deployment Guide

**Project**: Agent-Tech AI Travel POC  
**Version**: Beta v1.0  
**Date**: February 6, 2026  
**Status**: Ready for Deployment & Testing

---

## 📋 DEPLOYMENT OVERVIEW

This guide covers the complete end-to-end deployment and testing process for the beta release.

---

## ✅ PRE-DEPLOYMENT CHECKLIST

### **System Requirements**
- [x] Docker Desktop installed (latest version)
- [x] docker-compose installed
- [x] Minimum 8GB RAM available
- [x] Minimum 20GB disk space
- [x] Ports 80, 5432, 6379, 8001-8008 available

### **Code Preparation**
- [x] All documentation cleaned (104 files removed)
- [x] All test files organized (16 files moved)
- [x] No duplicate files
- [x] Clean project structure
- [x] All services have proper structure

### **Configuration**
- [ ] `.env` file configured
- [ ] `GOOGLE_API_KEY` set (required for AI features)
- [ ] Database credentials set
- [ ] JWT secret key configured
- [ ] Redis configuration set

---

## 🚀 QUICK START (One Command)

```powershell
# Run complete deployment & test
.\run-beta-tests.ps1
```

This script will:
1. Check prerequisites
2. Stop existing containers
3. Build all Docker images
4. Start all services
5. Run health checks
6. Display service endpoints
7. Run basic tests

---

## 📦 MANUAL DEPLOYMENT STEPS

### **Step 1: Environment Setup**

```powershell
# Create .env file from template
Copy-Item .env.production.template .env

# Edit .env and configure:
# - GOOGLE_API_KEY=your_key_here
# - JWT_SECRET_KEY=your_secret_here
# - Database credentials
```

### **Step 2: Build Services**

```powershell
# Build all services (takes 5-10 minutes)
docker-compose build --no-cache
```

### **Step 3: Start Services**

```powershell
# Start all services in detached mode
docker-compose up -d

# Wait 30 seconds for initialization
Start-Sleep -Seconds 30
```

### **Step 4: Verify Deployment**

```powershell
# Check container status
docker-compose ps

# Check logs
docker-compose logs --tail=50

# Test health endpoints
curl http://localhost:8001/health  # Travel Planner
curl http://localhost:8006/health  # Chat Service
```

---

## 🧪 TESTING PROCEDURES

### **Quick Validation Test** (2-3 minutes)

```powershell
.\quick-e2e-test.ps1
```

This runs basic tests:
- ✅ Health checks for all services
- ✅ Database connectivity
- ✅ API Gateway routing
- ✅ Basic service integration
- ✅ Container status

**Expected**: All tests pass (100% pass rate)

### **Comprehensive E2E Tests** (10-15 minutes)

```powershell
# Run all integration tests
pytest tests/integration/ -v --tb=short

# Run service-specific tests
pytest tests/service-specific/ -v --tb=short

# Run performance tests
pytest tests/performance/ -v --tb=short
```

### **Manual Testing Scenarios**

Follow the comprehensive test plan:
```
docs/testing/E2E_BETA_TEST_PLAN.md
```

Key scenarios:
1. Single-city trip planning (Paris, 3 days)
2. Multi-city trip planning (London-Paris-Rome, 10 days)
3. Chat conversation flow
4. User preference persistence
5. Error handling

---

## 🌐 SERVICE ENDPOINTS

### **API Gateway** (All requests through here)
```
http://localhost        → API Gateway (nginx)
```

### **Individual Services** (Direct access for testing)
```
http://localhost:8001   → Travel Planner Service
http://localhost:8002   → Transport Service
http://localhost:8003   → Sightseeing Service
http://localhost:8004   → Dining Service
http://localhost:8005   → Accommodation Service
http://localhost:8006   → Chat Service
http://localhost:8007   → Memory Service
http://localhost:8008   → Auth Service
```

### **Databases**
```
localhost:5432          → PostgreSQL (user: travel_user)
localhost:6379          → Redis (cache & sessions)
```

---

## 📊 HEALTH CHECK ENDPOINTS

All services expose `/health` endpoint:

```bash
# Check individual service
curl http://localhost:8001/health

# Expected response
{"status": "healthy", "service": "travel-planner", "version": "1.0.0"}
```

---

## 🔍 MONITORING & DEBUGGING

### **View Logs**

```powershell
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f chat-service

# Last 100 lines
docker-compose logs --tail=100

# Follow specific service
docker-compose logs -f travel-planner-service
```

### **Container Status**

```powershell
# List all containers with status
docker-compose ps

# View resource usage
docker stats

# Inspect specific container
docker inspect agent-tech-ai-travel-poc-chat-service-1
```

### **Database Access**

```powershell
# PostgreSQL
docker-compose exec postgres psql -U travel_user -d travel_db

# Redis CLI
docker-compose exec redis redis-cli

# Check Redis keys
docker-compose exec redis redis-cli KEYS *
```

---

## ⚡ COMMON OPERATIONS

### **Restart Services**

```powershell
# Restart all services
docker-compose restart

# Restart specific service
docker-compose restart chat-service

# Restart and view logs
docker-compose restart chat-service && docker-compose logs -f chat-service
```

### **Stop & Start**

```powershell
# Stop all services
docker-compose down

# Stop and remove volumes (clean slate)
docker-compose down -v

# Start services
docker-compose up -d
```

### **Rebuild Service**

```powershell
# Rebuild specific service
docker-compose build chat-service

# Rebuild and restart
docker-compose up -d --build chat-service
```

---

## 🐛 TROUBLESHOOTING

### **Issue: Service Won't Start**

1. Check logs:
   ```powershell
   docker-compose logs [service-name]
   ```

2. Check for port conflicts:
   ```powershell
   netstat -ano | findstr "8001"
   ```

3. Restart the service:
   ```powershell
   docker-compose restart [service-name]
   ```

### **Issue: Health Check Fails**

1. Wait 60 seconds (services need time to initialize)
2. Check if dependencies are running (PostgreSQL, Redis)
3. Check environment variables in `.env`
4. Review service logs for errors

### **Issue: Database Connection Errors**

1. Check PostgreSQL is running:
   ```powershell
   docker-compose exec postgres pg_isready
   ```

2. Check database exists:
   ```powershell
   docker-compose exec postgres psql -U travel_user -l
   ```

3. Restart database and dependent services:
   ```powershell
   docker-compose restart postgres
   docker-compose restart travel-planner-service chat-service
   ```

### **Issue: API Key Errors**

1. Verify `GOOGLE_API_KEY` is set in `.env`
2. Check API key is valid and has quota
3. Restart services after updating `.env`:
   ```powershell
   docker-compose down
   docker-compose up -d
   ```

---

## 📈 PERFORMANCE METRICS

### **Expected Response Times**
- Health checks: < 500ms
- Chat response: < 2 seconds
- Service recommendations: < 3 seconds
- Complete itinerary generation: < 30 seconds

### **Resource Usage** (Per Service)
- Memory: ~200-500 MB per service
- CPU: < 20% under normal load
- Total system: ~4GB RAM, 2-4 CPU cores

---

## ✅ BETA RELEASE CRITERIA

### **Must Pass Before Beta** (Blockers)
- [x] All services build successfully
- [ ] All services start and stay running
- [ ] All health checks pass
- [ ] Database connections work
- [ ] Single-city itinerary generation works
- [ ] Chat service responds intelligently
- [ ] No critical errors in logs
- [ ] API Gateway routes correctly

### **Should Work** (High Priority)
- [ ] Multi-city itineraries generate correctly
- [ ] All service integrations work
- [ ] Error handling is graceful
- [ ] Performance meets targets
- [ ] Memory service persists data

### **Nice to Have** (Medium Priority)
- [ ] Caching improves performance
- [ ] Rate limiting works
- [ ] Follow-up questions are intelligent
- [ ] Progressive disclosure works

---

## 📚 ADDITIONAL RESOURCES

### **Documentation**
- Complete E2E Test Plan: `docs/testing/E2E_BETA_TEST_PLAN.md`
- Deployment Guide: `docs/guides/DEPLOYMENT_GUIDE.md`
- Architecture Overview: `docs/architecture/DOCKER_COMPOSE_VALIDATION.md`
- Service Documentation: `{service}/docs/README.md`

### **Scripts**
- `run-beta-tests.ps1` - Complete deployment & testing
- `quick-e2e-test.ps1` - Quick validation tests
- `check-root-docs.ps1` - Documentation validation

### **Test Suites**
- Integration tests: `tests/integration/`
- Service tests: `tests/service-specific/`
- Unit tests: `tests/unit/`
- Performance tests: `tests/performance/`

---

## 🎯 NEXT STEPS AFTER DEPLOYMENT

1. **Run Quick Tests**
   ```powershell
   .\quick-e2e-test.ps1
   ```

2. **If All Pass**: Run comprehensive tests
   ```powershell
   pytest tests/integration/ -v
   ```

3. **If Tests Pass**: Start manual testing
   - Follow E2E test plan
   - Test each user scenario
   - Document any issues

4. **Monitor & Fix**
   - Monitor logs for errors
   - Fix any issues found
   - Re-test after fixes

5. **Ready for Beta**
   - All criteria met
   - No critical issues
   - Performance acceptable
   - Documentation complete

---

## 📞 SUPPORT

### **Issue Reporting**
- Document issues in: `docs/testing/BETA_ISSUES.md`
- Include: Service name, steps to reproduce, logs
- Priority: Critical, High, Medium, Low

### **Debug Commands**
```powershell
# Quick status check
docker-compose ps

# View all logs
docker-compose logs --tail=100

# Test specific endpoint
curl http://localhost:8001/health

# Database status
docker-compose exec postgres pg_isready
docker-compose exec redis redis-cli ping
```

---

**Deployment Status**: ⏳ In Progress  
**Last Updated**: February 6, 2026  
**Next Milestone**: Complete E2E Testing  
**Target Beta Date**: TBD
