# 🚀 Complete Deployment Guide

**Last Updated**: February 6, 2026  
**Version**: 2.0 (Updated for 8-service architecture)  
**Status**: ✅ Production-Ready

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Prerequisites](#prerequisites)
3. [Architecture](#architecture)
4. [Local Development Setup](#local-development-setup)
5. [Docker Deployment](#docker-deployment)
6. [Testing & Verification](#testing--verification)
7. [Production Deployment](#production-deployment)
8. [Troubleshooting](#troubleshooting)
9. [Maintenance](#maintenance)

---

## 🎯 Overview

This guide covers complete deployment of the AI Travel Agent system, from local development to production deployment.

### **System Architecture**

- **8 Microservices** (infrastructure + application services)
- **Docker Compose** orchestration
- **PostgreSQL** database with health checks
- **Redis** cache with AOF persistence
- **NGINX** API Gateway (only public-facing component)

### **What's New in v2.0**

- ✅ Removed unnecessary migration services (chat-migrations, planner-migrations, transport-migrations)
- ✅ Simplified dependency chains (services depend directly on user-db)
- ✅ Faster startup (~5 seconds improvement)
- ✅ Cleaner architecture (8 services instead of 11)

---

## ✅ Prerequisites

### **Required Software**

| Software | Version | Purpose |
|----------|---------|---------|
| **Docker** | 20.10+ | Container runtime |
| **Docker Compose** | 2.x | Service orchestration |
| **Git** | Latest | Source control |
| **PowerShell** | 5.1+ (Windows) | Scripting |

### **System Requirements**

- **RAM**: Minimum 8GB, Recommended 16GB
- **CPU**: Minimum 4 cores
- **Disk**: 10GB free space
- **OS**: Windows 10/11, Linux, macOS

### **API Keys Required**

Create `.env` files with these keys:

```bash
# Gemini API Key (Required)
GEMINI_API_KEY=your_gemini_api_key_here

# Database Configuration
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_secure_password
POSTGRES_DB=travel_agent_db

# Redis Configuration (optional, has defaults)
REDIS_HOST=redis
REDIS_PORT=6379
```

---

## 🏗️ Architecture

### **Service Topology**

```
┌─────────────────────────────────────────────────────────────────┐
│                    CLIENT (Browser/App)                          │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│  API GATEWAY (NGINX)                                             │
│  Ports: 8080 (HTTP), 8443 (HTTPS)                              │
│  Routes: /chat/, /transport/, /planner/, etc.                   │
└─────┬───────────────────────────────────────────────────────────┘
      │
      ├──────► chat-service:8000
      │        ├─ Conversational interface
      │        ├─ Multi-agent orchestration
      │        └─ Context management
      │
      ├──────► travel-planner-service:8000
      │        ├─ Trip planning orchestration
      │        ├─ Day-wise itinerary generation
      │        └─ Parallel city processing
      │
      ├──────► transport-service:8000
      │        ├─ City recommendations
      │        └─ Route suggestions
      │
      ├──────► dining-service:8000
      │        └─ Restaurant recommendations
      │
      └──────► sightseeing-service:8000
               └─ Attraction recommendations
 
┌─────────────────────────────────────────────────────────────────┐
│  INFRASTRUCTURE SERVICES (Internal Only)                         │
├─────────────────────────────────────────────────────────────────┤
│  PostgreSQL (user-db:5432)                                      │
│  ├─ Persistent storage                                          │
│  ├─ Health checks                                               │
│  └─ Volume: dbdata                                              │
├─────────────────────────────────────────────────────────────────┤
│  Redis (redis:6379)                                             │
│  ├─ Caching layer                                               │
│  ├─ AOF persistence                                             │
│  └─ Volume: redis-data                                          │
└─────────────────────────────────────────────────────────────────┘
```

### **Service Dependencies**

```mermaid
graph TD
    A[user-db] --> B[chat-service]
    A --> C[travel-planner-service]
    A --> D[transport-service]
    E[redis] --> B
    E --> C
    E --> D
    E --> F[dining-service]
    E --> G[sightseeing-service]
    D --> C
    C --> B
    B --> H[api-gateway]
    C --> H
    D --> H
    F --> H
    G --> H
```

### **Startup Order**

1. **Infrastructure** (parallel):
   - `user-db` (PostgreSQL) - Health check via `pg_isready`
   - `redis` (Redis) - Health check via `redis-cli ping`

2. **Backend Services** (parallel after dependencies):
   - `transport-service` (depends on: user-db, redis)
   - `dining-service` (depends on: redis)
   - `sightseeing-service` (minimal dependencies)

3. **Orchestration**:
   - `travel-planner-service` (depends on: user-db, redis, transport-service)

4. **User-Facing**:
   - `chat-service` (depends on: user-db, redis, travel-planner-service)

5. **Gateway**:
   - `api-gateway` (depends on: all application services)

**Total Startup Time**: ~20-25 seconds

---

## 💻 Local Development Setup

### **Step 1: Clone Repository**

```powershell
# Clone the repository
git clone https://github.com/Braievo-Technology/Agent-Tech-Ai-Travel-poc.git
cd Agent-Tech-Ai-Travel-poc
```

### **Step 2: Configure Environment**

Each service needs a `.env` file:

```powershell
# Copy example environment files
Get-ChildItem -Recurse -Filter ".env.example" | ForEach-Object {
    $envFile = $_.FullName.Replace(".example", "")
    if (!(Test-Path $envFile)) {
        Copy-Item $_.FullName $envFile
        Write-Host "Created: $envFile"
    }
}
```

### **Step 3: Update API Keys**

Edit `.env` files in each service directory:

```bash
# chat-service/.env
GEMINI_API_KEY=your_actual_gemini_api_key
DATABASE_URL=postgresql://postgres:password@user-db:5432/travel_agent_db
REDIS_URL=redis://redis:6379

# travel-planner-service/.env
GEMINI_API_KEY=your_actual_gemini_api_key
DATABASE_URL=postgresql://postgres:password@user-db:5432/travel_agent_db
REDIS_URL=redis://redis:6379
TRANSPORT_SERVICE_URL=http://transport-service:8000

# transport-service/.env
GEMINI_API_KEY=your_actual_gemini_api_key
DATABASE_URL=postgresql://postgres:password@user-db:5432/travel_agent_db
REDIS_URL=redis://redis:6379

# Similar for other services...
```

### **Step 4: Verify Configuration**

```powershell
# Check all .env files exist
$services = @("chat-service", "travel-planner-service", "transport-service", "dining-service", "sightseeing-service")
$services | ForEach-Object {
    if (Test-Path "$_/.env") {
        Write-Host "✅ $_/.env exists"
    } else {
        Write-Host "❌ $_/.env missing" -ForegroundColor Red
    }
}
```

---

## 🐳 Docker Deployment

### **Quick Start** (Recommended)

```powershell
# 1. Build all services
docker-compose build

# 2. Start all services
docker-compose up -d

# 3. Check status
docker-compose ps
```

### **Detailed Steps**

#### **1. Clean Previous Deployment** (if needed)

```powershell
# Stop and remove all containers
docker-compose down

# Remove orphaned containers (if any)
docker-compose down --remove-orphans

# Remove volumes (⚠️ This deletes data!)
docker-compose down -v
```

#### **2. Build Services**

```powershell
# Build all services (uses cache when possible)
docker-compose build

# Force rebuild without cache (if needed)
docker-compose build --no-cache

# Build specific service only
docker-compose build chat-service
```

**Expected Output**:
```
[+] Building 24.9s (47/47) FINISHED
 ✔ chat-service 5.2s
 ✔ travel-planner-service 4.8s
 ✔ transport-service 4.3s
 ✔ dining-service 3.9s
 ✔ sightseeing-service 4.1s
 ✔ api-gateway 2.6s
```

#### **3. Start Services**

```powershell
# Start all services in detached mode
docker-compose up -d

# Start with logs visible (useful for debugging)
docker-compose up

# Start specific service
docker-compose up -d chat-service
```

**Expected Output**:
```
[+] Running 9/9
 ✔ Network agent-tech-ai-travel-poc_app-net                     Created
 ✔ Container agent-tech-ai-travel-poc-user-db-1                 Healthy (12.8s)
 ✔ Container agent-tech-ai-travel-poc-redis-1                   Healthy (12.8s)
 ✔ Container agent-tech-ai-travel-poc-sightseeing-service-1     Started
 ✔ Container dining-service                                     Healthy (18.4s)
 ✔ Container agent-tech-ai-travel-poc-transport-service-1       Healthy (18.3s)
 ✔ Container agent-tech-ai-travel-poc-travel-planner-service-1  Healthy (18.2s)
 ✔ Container agent-tech-ai-travel-poc-chat-service-1            Healthy (23.2s)
 ✔ Container agent-tech-ai-travel-poc-api-gateway-1             Started (23.3s)
```

#### **4. Verify Services**

```powershell
# Check service status
docker-compose ps

# Expected output: All services "healthy" or "running"
```

| NAME | STATUS | PORTS |
|------|--------|-------|
| agent-tech-ai-travel-poc-api-gateway-1 | Up | 0.0.0.0:8080->80/tcp, 0.0.0.0:8443->443/tcp |
| agent-tech-ai-travel-poc-chat-service-1 | Up (healthy) | 8000/tcp |
| agent-tech-ai-travel-poc-dining-service-1 | Up (healthy) | 8000/tcp |
| agent-tech-ai-travel-poc-redis-1 | Up (healthy) | 6379/tcp |
| agent-tech-ai-travel-poc-sightseeing-service-1 | Up (healthy) | 8000/tcp |
| agent-tech-ai-travel-poc-transport-service-1 | Up (healthy) | 8000/tcp |
| agent-tech-ai-travel-poc-travel-planner-service-1 | Up (healthy) | 8000/tcp |
| agent-tech-ai-travel-poc-user-db-1 | Up (healthy) | 5432/tcp |

---

## 🧪 Testing & Verification

### **1. Health Checks**

```powershell
# Test API Gateway
Invoke-RestMethod -Uri "http://localhost:8080/health"
# Expected: {"status":"ok"}

# Test Chat Service (through gateway)
Invoke-RestMethod -Uri "http://localhost:8080/chat/health"
# Expected: {"status":"ok"}

# Test all services
$services = @("chat", "planner", "transport", "dining", "sightseeing")
$services | ForEach-Object {
    Write-Host "Testing /$_/health..." -NoNewline
    try {
        $response = Invoke-RestMethod -Uri "http://localhost:8080/$_/health"
        if ($response.status -eq "ok") {
            Write-Host " ✅" -ForegroundColor Green
        } else {
            Write-Host " ❌" -ForegroundColor Red
        }
    } catch {
        Write-Host " ❌ Error: $($_.Exception.Message)" -ForegroundColor Red
    }
}
```

### **2. Functional Test**

```powershell
# Test chat endpoint with a simple message
$body = @{
    user_id = "test-user-1"
    thread_id = "test-thread-1"
    message = "I want to plan a trip to Sri Lanka"
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8080/chat/message" `
    -Method POST `
    -Body $body `
    -ContentType "application/json"

# Check response
$response | ConvertTo-Json
```

**Expected Response**:
```json
{
  "response": "Great! I'd be happy to help you plan a trip to Sri Lanka...",
  "thread_id": "test-thread-1",
  "suggestions": [
    "What dates are you planning to travel?",
    "What's your budget range?",
    "What are your interests?"
  ]
}
```

### **3. Automated Test Script**

Use the provided test script:

```powershell
# Run comprehensive tests
.\test-system.ps1
```

See [`docs/testing/FULL_SYSTEM_TEST_GUIDE.md`](../testing/FULL_SYSTEM_TEST_GUIDE.md) for detailed testing scenarios.

---

## 🏭 Production Deployment

### **Pre-Production Checklist**

- [ ] All `.env` files configured with production values
- [ ] JWT authentication re-enabled in API Gateway
- [ ] HTTPS certificates configured
- [ ] Database backups configured
- [ ] Monitoring and logging set up
- [ ] Load testing completed
- [ ] Security audit completed

### **Enable JWT Authentication**

Edit `api-gateway/conf.d/default.conf`:

```nginx
# Uncomment JWT validation block
location /chat/ {
    # JWT Validation (ENABLE FOR PRODUCTION)
    auth_request /auth/validate;
    auth_request_set $auth_status $upstream_status;
    
    proxy_pass http://chat_service/;
    # ... rest of config
}
```

### **Configure HTTPS**

1. **Place SSL Certificates**:
```powershell
# Copy certificates to api-gateway
Copy-Item cert.pem api-gateway/ssl/
Copy-Item key.pem api-gateway/ssl/
```

2. **Update NGINX Config**:
```nginx
server {
    listen 443 ssl;
    server_name yourdomain.com;
    
    ssl_certificate /etc/nginx/ssl/cert.pem;
    ssl_certificate_key /etc/nginx/ssl/key.pem;
    
    # ... rest of config
}
```

### **Production Docker Compose**

Create `docker-compose.prod.yml`:

```yaml
version: '3.8'

services:
  chat-service:
    deploy:
      replicas: 2  # Multiple instances
      resources:
        limits:
          cpus: '2'
          memory: 4G
        reservations:
          cpus: '1'
          memory: 2G
    restart: always
    
  # ... similar for other services
```

**Start Production**:
```powershell
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### **Monitoring**

Set up monitoring with:
- **Prometheus** for metrics
- **Grafana** for dashboards
- **ELK Stack** for logging

---

## 🔧 Troubleshooting

### **Issue: Services Not Starting**

**Symptom**: `docker-compose ps` shows services as "Restarting" or "Exited"

**Solution**:
```powershell
# Check logs for specific service
docker-compose logs chat-service

# Check last 50 lines
docker-compose logs --tail=50 chat-service

# Follow logs in real-time
docker-compose logs -f chat-service
```

**Common Causes**:
- Missing `.env` files → Create them
- Invalid API keys → Check `.env` values
- Port conflicts → Change ports in docker-compose.yml
- Out of memory → Reduce service resource limits

### **Issue: Database Connection Failed**

**Symptom**: Logs show "could not connect to server"

**Solution**:
```powershell
# Check database health
docker-compose exec user-db pg_isready

# Check database logs
docker-compose logs user-db

# Restart database
docker-compose restart user-db
```

### **Issue: Redis Connection Failed**

**Symptom**: Logs show "Error connecting to Redis"

**Solution**:
```powershell
# Check Redis health
docker-compose exec redis redis-cli ping
# Expected: PONG

# Check Redis logs
docker-compose logs redis

# Restart Redis
docker-compose restart redis
```

### **Issue: API Gateway Returns 502**

**Symptom**: Gateway returns "502 Bad Gateway"

**Solution**:
```powershell
# Check which service is down
docker-compose ps

# Check API Gateway logs
docker-compose logs api-gateway

# Check upstream service
docker-compose logs chat-service

# Restart services
docker-compose restart chat-service api-gateway
```

### **Issue: Slow Response Times**

**Symptom**: Requests taking >30 seconds

**Solutions**:
1. **Check Resource Usage**:
```powershell
docker stats
```

2. **Check Service Logs for Errors**:
```powershell
docker-compose logs --tail=100 travel-planner-service
```

3. **Check Redis Cache**:
```powershell
docker-compose exec redis redis-cli
> INFO stats
> DBSIZE
```

4. **Restart Services**:
```powershell
docker-compose restart
```

### **Issue: Out of Disk Space**

**Solution**:
```powershell
# Check disk usage
docker system df

# Clean up unused images
docker image prune -a

# Clean up unused volumes
docker volume prune

# Clean up everything (⚠️ careful!)
docker system prune -a --volumes
```

---

## 🔄 Maintenance

### **Regular Maintenance Tasks**

#### **Daily**
- Check service health via `/health` endpoints
- Monitor Docker container status
- Review error logs for anomalies

#### **Weekly**
- Backup database:
```powershell
docker-compose exec user-db pg_dump -U postgres travel_agent_db > backup_$(Get-Date -Format "yyyyMMdd").sql
```

- Clean up old Docker images:
```powershell
docker image prune
```

- Review and rotate logs

#### **Monthly**
- Update base Docker images
- Review and optimize Redis cache
- Update API keys if needed
- Review security patches

### **Updating Services**

```powershell
# Pull latest code
git pull origin main

# Rebuild specific service
docker-compose build chat-service

# Restart service (rolling update)
docker-compose up -d --no-deps chat-service
```

### **Database Migrations**

Services handle their own schema bootstrap on first run. If manual migration needed:

```powershell
# Access database
docker-compose exec user-db psql -U postgres -d travel_agent_db

# Run SQL commands
# \dt - List tables
# \d table_name - Describe table
```

### **Scaling Services**

```powershell
# Scale specific service to multiple instances
docker-compose up -d --scale chat-service=3

# Check scaled services
docker-compose ps
```

---

## 📚 Additional Resources

### **Documentation**
- [Full System Test Guide](../testing/FULL_SYSTEM_TEST_GUIDE.md)
- [Docker Compose Cleanup](../architecture/DOCKER_COMPOSE_CLEANUP.md)
- [Docker Compose Validation](../architecture/DOCKER_COMPOSE_VALIDATION.md)
- [Project Documentation Rules](../PROJECT_DOCUMENTATION_RULES.md)

### **Service-Specific Docs**
- [Chat Service](../../chat-service/README.md)
- [Travel Planner Service](../../travel-planner-service/docs/README.md)
- [Transport Service](../../transport-service/docs/README.md)
- [Sightseeing Service](../../sightseeing-service/docs/README.md)
- [Dining Service](../../dining-service/README.md)

### **Tools**
- `check-root-docs.ps1` - Verify documentation organization
- `test-system.ps1` - Automated system testing

---

## 🎯 Quick Reference

### **Common Commands**

```powershell
# Start services
docker-compose up -d

# Stop services
docker-compose down

# View logs
docker-compose logs -f

# Check status
docker-compose ps

# Restart service
docker-compose restart chat-service

# Rebuild service
docker-compose build chat-service

# Clean restart
docker-compose down && docker-compose up -d

# Full clean (⚠️ deletes data)
docker-compose down -v && docker-compose build --no-cache && docker-compose up -d
```

### **Service Endpoints**

| Service | Health Check | Main Endpoint |
|---------|--------------|---------------|
| **API Gateway** | http://localhost:8080/health | http://localhost:8080 |
| **Chat** | http://localhost:8080/chat/health | http://localhost:8080/chat/message |
| **Planner** | http://localhost:8080/planner/health | http://localhost:8080/planner/plan_experience |
| **Transport** | http://localhost:8080/transport/health | http://localhost:8080/transport/recommend_cities |
| **Dining** | http://localhost:8080/dining/health | http://localhost:8080/dining/recommend |
| **Sightseeing** | http://localhost:8080/sightseeing/health | http://localhost:8080/sightseeing/recommend |

---

## ✅ Success Criteria

Your deployment is successful when:

1. ✅ All 8 services show "healthy" status
2. ✅ API Gateway accessible at http://localhost:8080
3. ✅ Health checks return `{"status":"ok"}`
4. ✅ Chat endpoint responds to test messages
5. ✅ Database and Redis are operational
6. ✅ No error logs in service outputs
7. ✅ System completes test trip planning request

---

**Status**: ✅ **READY FOR DEPLOYMENT**  
**Last Validated**: February 6, 2026  
**Next Review**: Monthly or after major changes

**Need Help?** Check [troubleshooting](#troubleshooting) or create an issue on GitHub.
