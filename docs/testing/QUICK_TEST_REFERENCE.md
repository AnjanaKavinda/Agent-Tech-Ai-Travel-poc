# 🧪 Quick Test Reference Card

## Current Deployment Status
**All services running and healthy!** ✅

## 🔍 Quick Health Check

### Test API Gateway
```powershell
curl http://localhost:8080
```

### Test Service Health (Through Gateway)
```powershell
# Chat Service
curl http://localhost:8080/api/chat/health

# Travel Planner
curl http://localhost:8080/api/planner/health

# Transport
curl http://localhost:8080/api/transport/health

# Sightseeing
curl http://localhost:8080/api/sightseeing/health

# Dining
curl http://localhost:8080/api/dining/health
```

### Check Container Status
```powershell
docker-compose ps
```

## 🚀 Start a Test Conversation

### Create a Chat Session
```powershell
$headers = @{"Content-Type"="application/json"}
$body = @{
    user_id = "test-user-001"
    message = "I want to plan a 3-day trip to Paris"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8080/api/chat/chat" -Method POST -Headers $headers -Body $body
```

## 📊 Monitor Services

### View Logs
```powershell
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f chat-service
docker-compose logs -f travel-planner-service

# Last 100 lines
docker-compose logs --tail=100
```

### Check Resource Usage
```powershell
docker-compose stats
```

## 🔧 Common Commands

### Restart a Service
```powershell
docker-compose restart chat-service
```

### Restart All Services
```powershell
docker-compose restart
```

### Stop All Services
```powershell
docker-compose down
```

### Start Services Again
```powershell
docker-compose up -d
```

## 🐛 Troubleshooting

### Service Not Responding?
```powershell
# Check logs for errors
docker-compose logs chat-service --tail=50

# Restart the service
docker-compose restart chat-service
```

### Database Issues?
```powershell
# Check PostgreSQL
docker-compose exec user-db pg_isready

# Check Redis
docker-compose exec redis redis-cli ping

# Restart databases
docker-compose restart user-db redis
```

### API Gateway Issues?
```powershell
# Check nginx config
docker-compose exec api-gateway nginx -t

# Restart gateway
docker-compose restart api-gateway
```

## 📋 Test Scenarios

### Simple Test: Plan a Trip
```powershell
# 1. Create session and ask for trip
$body = @{
    user_id = "test-001"
    message = "Plan a 3-day trip to Paris"
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8080/api/chat/chat" -Method POST -Headers @{"Content-Type"="application/json"} -Body $body

# 2. View the response
$response | ConvertTo-Json -Depth 10
```

### Check Travel Planner Directly
```powershell
# Through API Gateway
curl "http://localhost:8080/api/planner/itinerary?destination=Paris&days=3"
```

## 🎯 Success Indicators

✅ **All Good If:**
- `docker-compose ps` shows all services as "healthy"
- API Gateway responds on port 8080
- No errors in logs: `docker-compose logs --tail=50`
- Health endpoints return 200 OK

❌ **Issues If:**
- Services show "unhealthy" or "exited"
- API Gateway not accessible on port 8080
- Errors in logs
- Health checks fail

## 📞 Quick Help

### Need to See All Service Endpoints?
```powershell
cat docker-compose.yml | Select-String -Pattern "ports:"
```

### Need Environment Variables?
```powershell
cat .env
```

### Need to Clear Everything and Restart?
```powershell
# WARNING: This removes all data!
docker-compose down -v
docker-compose build --no-cache
docker-compose up -d
```

## 📚 Full Documentation
- **Deployment Guide:** `docs/BETA_DEPLOYMENT_GUIDE.md`
- **Test Plan:** `docs/testing/E2E_BETA_TEST_PLAN.md`
- **Status Report:** `BETA_DEPLOYMENT_STATUS.md`

---

**Current Status:** ✅ **SYSTEM DEPLOYED & READY**

**Next Step:** Run validation tests or start manual testing
