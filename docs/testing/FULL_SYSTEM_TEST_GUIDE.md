# 🧪 Full System Test Guide

**Date**: January 24, 2026  
**Status**: ✅ All Services Deployed & Ready for Testing  
**Environment**: Docker Local Deployment

---

## ✅ Deployment Status

### **Services Running**

| Service | Status | Port | Health Endpoint |
|---------|--------|------|-----------------|
| **API Gateway** | ✅ Running | 8080, 8443 | N/A (nginx) |
| **PostgreSQL** | ✅ Healthy | 5432 (internal) | pg_isready |
| **Redis** | ✅ Healthy | 6379 (internal) | redis-cli ping |
| **Chat Service** | ✅ Healthy | 8000 (internal) | `/chat/health` |
| **Travel Planner** | ✅ Running | 8000 (internal) | `/travel-planner/health` |
| **Transport** | ✅ Healthy | 8000 (internal) | `/transport/health` |
| **Sightseeing** | ✅ Healthy | 8000 (internal) | `/sightseeing/health` |
| **Dining** | ✅ Healthy | 8000 (internal) | `/dining/health` |

---

## 🌐 API Gateway Configuration

### **Base URL**
```
http://localhost:8080
```

### **Authentication**
- ✅ JWT validation **DISABLED** for testing
- Can be re-enabled after testing by uncommenting in `api-gateway/conf.d/default.conf`

### **Service Routing**

All requests go through the API Gateway on port 8080:

| Service | Endpoint Prefix | Backend |
|---------|----------------|---------|
| Chat | `/chat/` | `chat-service:8000` |
| Travel Planner | `/travel-planner/` | `travel-planner-service:8000` |
| Transport | `/transport/` | `transport-service:8000` |
| Sightseeing | `/sightseeing/` | `sightseeing-service:8000` |
| Dining | `/dining/` | `dining-service:8000` |

---

## 🧪 Test Scenarios

### **1. Health Check Tests**

Verify all services are responding:

```bash
# Chat Service
curl http://localhost:8080/chat/health

# Transport Service
curl http://localhost:8080/transport/health

# Sightseeing Service
curl http://localhost:8080/sightseeing/health

# Dining Service
curl http://localhost:8080/dining/health
```

**Expected Response:**
```json
{"status":"ok"}
```

---

### **2. Chat Service - Full Conversation Flow**

This is the main entry point for users. It orchestrates all other services.

#### **Test 1: Start New Conversation**

```bash
curl -X POST http://localhost:8080/chat/chat \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user-123",
    "thread_id": "test-thread-001",
    "message": "I want to plan a trip to Sri Lanka"
  }'
```

**Expected Flow:**
1. Chat service creates/retrieves conversation thread
2. Agent asks clarifying questions (dates, duration, interests, budget)
3. Response includes:
   - Agent's reply
   - Follow-up suggestions
   - Trip context status

#### **Test 2: Provide Trip Details**

```bash
curl -X POST http://localhost:8080/chat/chat \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user-123",
    "thread_id": "test-thread-001",
    "message": "I want to go for 7 days in April 2026. Interested in wildlife and nature. Budget is around $2000"
  }'
```

**Expected Flow:**
1. Agent extracts: destination, dates, duration, interests, budget
2. Agent suggests specific dates based on interests
3. Saves trip context to database

#### **Test 3: Confirm and Generate Itinerary**

```bash
curl -X POST http://localhost:8080/chat/chat \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user-123",
    "thread_id": "test-thread-001",
    "message": "Yes, please create the itinerary"
  }'
```

**Expected Flow:**
1. Chat service calls travel-planner-service
2. Travel planner orchestrates:
   - Transport recommendations (cities, routes)
   - Sightseeing recommendations (attractions)
   - Dining recommendations (restaurants)
3. Returns complete itinerary with:
   - Daily schedule
   - Accommodations
   - Activities
   - Restaurants
   - Transport details
   - Budget breakdown

---

### **3. Context-Aware Follow-up Suggestions Test** ⭐ NEW

This tests the recent enhancement where suggestions don't ask about already-provided information.

#### **Scenario: User Provides Dates and Budget**

```bash
# Step 1: Provide dates
curl -X POST http://localhost:8080/chat/chat \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user-456",
    "thread_id": "test-thread-002",
    "message": "I want to visit Sri Lanka. I am flexible with dates in April"
  }'

# Step 2: Provide budget
curl -X POST http://localhost:8080/chat/chat \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user-456",
    "thread_id": "test-thread-002",
    "message": "My approximate budget is $300"
  }'
```

**Expected Behavior:**
- ✅ Suggestions should NOT ask "When do you want to travel?" (dates already provided)
- ✅ Suggestions should NOT ask "What's your budget?" (budget already provided)
- ✅ Suggestions should ask about:
  - Weather in Sri Lanka in April
  - Festivals in April
  - What activities within $300 budget
  - Specific destinations

---

### **4. Interest-Aware Date Recommendations Test** ⭐ NEW

Tests that the agent recommends dates based on user's stated interests.

```bash
curl -X POST http://localhost:8080/chat/chat \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user-789",
    "thread_id": "test-thread-003",
    "message": "I want to visit Sri Lanka for wildlife safari. When is the best time?"
  }'
```

**Expected Behavior:**
- ✅ Agent should recommend dry season (May-September) for wildlife viewing
- ✅ Agent should mention Yala National Park, Udawalawe
- ✅ Agent should explain why (animal visibility, weather conditions)

---

### **5. Individual Service Tests**

#### **Transport Service**

```bash
curl -X POST http://localhost:8080/transport/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "destination": "Sri Lanka",
    "duration_days": 7,
    "interests": ["nature", "wildlife"],
    "budget": {
      "total": 2000,
      "currency": "USD"
    }
  }'
```

**Expected Response:**
- List of cities to visit
- Route optimization (nearest-neighbor)
- Transport options between cities
- Duration and distance estimates

#### **Sightseeing Service**

```bash
curl -X POST http://localhost:8080/sightseeing/recommendations \
  -H "Content-Type: application/json" \
  -d '{
    "destination": "Colombo, Sri Lanka",
    "duration_days": 2,
    "interests": ["culture", "history"]
  }'
```

**Expected Response:**
- Attractions in Colombo
- Ratings and descriptions
- Visit durations
- Opening hours

#### **Dining Service**

```bash
curl -X POST http://localhost:8080/dining/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "city": "Colombo",
    "duration_days": 2,
    "preferences": ["local cuisine", "vegetarian"]
  }'
```

**Expected Response:**
- Restaurant recommendations
- Cuisine types
- Price ranges
- Ratings

---

## 📊 Testing Checklist

### **Pre-Testing**
- [x] All services deployed
- [x] API Gateway configured correctly
- [x] Health checks passing
- [x] .env files configured with Gemini API keys

### **Functional Tests**
- [ ] Health endpoints responding
- [ ] New conversation creation
- [ ] Entity extraction (dates, destination, budget, interests)
- [ ] Trip context persistence
- [ ] Itinerary generation
- [ ] All services integration

### **New Features** ⭐
- [ ] Context-aware follow-up suggestions (no redundant questions)
- [ ] Interest-aware date recommendations
- [ ] Enhanced interest prompts with descriptions

### **Performance Tests**
- [ ] Response time < 3 seconds (chat)
- [ ] Response time < 5 seconds (itinerary generation)
- [ ] No memory leaks after 10+ conversations
- [ ] Concurrent users (5-10 simultaneous)

---

## 🐛 Common Issues & Solutions

### **Issue 1: Service Returns 502 Bad Gateway**

**Cause:** Service not responding or crashed

**Solution:**
```bash
# Check service logs
docker-compose logs [service-name]

# Restart service
docker-compose restart [service-name]
```

### **Issue 2: "Not Found" Error**

**Cause:** API Gateway routing misconfigured

**Solution:**
```bash
# Verify gateway configuration
docker-compose exec api-gateway cat /etc/nginx/conf.d/default.conf

# Rebuild and restart gateway
docker-compose build api-gateway
docker-compose up -d api-gateway
```

### **Issue 3: Slow Response Times**

**Cause:** Gemini API rate limits or cold start

**Solution:**
- Check Gemini API quota
- Wait for services to warm up
- Verify Redis caching is working

### **Issue 4: Database Connection Errors**

**Cause:** PostgreSQL not ready or connection string wrong

**Solution:**
```bash
# Check database health
docker-compose exec user-db pg_isready -U app

# Check connection from service
docker-compose exec chat-service env | grep DATABASE_URL

# Restart service
docker-compose restart chat-service
```

---

## 📈 Monitoring Commands

### **View All Service Logs**
```bash
docker-compose logs -f
```

### **View Specific Service Logs**
```bash
docker-compose logs -f chat-service
docker-compose logs -f travel-planner-service
```

### **Check Service Status**
```bash
docker-compose ps
```

### **Check Resource Usage**
```bash
docker stats
```

### **Execute Command in Container**
```bash
docker-compose exec chat-service sh
docker-compose exec user-db psql -U app -d travel
```

---

## 🔄 Useful Commands

### **Restart All Services**
```bash
docker-compose restart
```

### **Restart Specific Service**
```bash
docker-compose restart chat-service
```

### **View Real-time Logs**
```bash
docker-compose logs -f --tail=100 chat-service
```

### **Rebuild and Restart**
```bash
docker-compose build [service-name]
docker-compose up -d [service-name]
```

### **Stop All Services**
```bash
docker-compose down
```

### **Stop and Remove Volumes** (⚠️ Data Loss!)
```bash
docker-compose down -v
```

### **Fresh Start**
```bash
docker-compose down -v
docker-compose build
docker-compose up -d
```

---

## 📝 Test Results Template

Use this template to document your test results:

```markdown
## Test Run: [Date/Time]

### Environment
- Docker Compose Version: 
- Services Running: ✅/❌
- API Gateway: ✅/❌

### Test Results

#### Health Checks
- Chat Service: ✅/❌
- Travel Planner: ✅/❌
- Transport: ✅/❌
- Sightseeing: ✅/❌
- Dining: ✅/❌

#### Functional Tests
1. New Conversation: ✅/❌
   - Response Time: ____ ms
   - Notes: _____

2. Entity Extraction: ✅/❌
   - Dates: ✅/❌
   - Destination: ✅/❌
   - Budget: ✅/❌
   - Interests: ✅/❌

3. Itinerary Generation: ✅/❌
   - Response Time: ____ ms
   - Quality: ⭐⭐⭐⭐⭐
   - Notes: _____

4. Context-Aware Suggestions: ✅/❌
   - No redundant questions: ✅/❌
   - Notes: _____

### Issues Found
1. [Issue Description]
   - Severity: High/Medium/Low
   - Service: _____
   - Solution: _____

### Overall Status: ✅ PASS / ❌ FAIL
```

---

## 🚀 Next Steps After Testing

1. **If Tests Pass:**
   - Document any performance metrics
   - Test with real Gemini API keys
   - Test with multiple concurrent users
   - Test edge cases (invalid inputs, timeout scenarios)

2. **If Tests Fail:**
   - Check logs: `docker-compose logs [service-name]`
   - Verify .env configuration
   - Check Gemini API quota
   - Review error messages
   - Restart affected services

3. **Performance Tuning:**
   - Enable Redis caching
   - Optimize database queries
   - Adjust resource limits in docker-compose.yml
   - Enable connection pooling

4. **Production Readiness:**
   - Re-enable JWT authentication
   - Add SSL certificates
   - Configure monitoring (Prometheus/Grafana)
   - Set up logging aggregation
   - Configure backups

---

## ✅ Success Criteria

The system is ready for production when:

- ✅ All health checks pass
- ✅ Conversation flow works end-to-end
- ✅ Context-aware suggestions working
- ✅ Interest-aware recommendations working
- ✅ Itinerary generation successful
- ✅ Response times acceptable (< 3s chat, < 5s itinerary)
- ✅ No errors in logs (except expected validations)
- ✅ Database persistence working
- ✅ Redis caching working
- ✅ All services auto-restart on failure

---

**Status**: ✅ **READY FOR TESTING**  
**Last Updated**: January 24, 2026  
**Deployment**: Docker Local  
**API Gateway**: http://localhost:8080
