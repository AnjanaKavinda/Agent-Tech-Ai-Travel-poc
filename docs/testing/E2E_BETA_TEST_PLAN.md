# 🧪 End-to-End Testing Plan - Beta Release

**Date**: February 6, 2026  
**Version**: Beta v1.0  
**Status**: In Progress  
**Test Environment**: Docker Compose (Local)

---

## 📋 PRE-DEPLOYMENT CHECKLIST

### **Environment Setup**
- [x] Docker installed and running
- [x] docker-compose.yml configured
- [ ] .env file configured with all required variables
- [ ] GOOGLE_API_KEY set and valid
- [ ] Database credentials configured
- [ ] Redis configured
- [ ] JWT secret key set

### **Code Preparation**
- [x] All unwanted files removed (120+ files cleaned)
- [x] Documentation organized
- [x] Test files organized
- [x] No duplicates in codebase
- [x] All services have proper structure

---

## 🚀 DEPLOYMENT STEPS

### **Phase 1: Infrastructure Setup** ⏳
```powershell
# 1. Stop any running containers
docker-compose down

# 2. Build all images (no cache for fresh build)
docker-compose build --no-cache

# 3. Start all services
docker-compose up -d

# 4. Check service health
docker-compose ps
```

### **Phase 2: Service Health Checks**
```powershell
# Check all services are running
docker-compose ps

# Check logs for errors
docker-compose logs --tail=50

# Individual service health
curl http://localhost:8001/health  # Travel Planner
curl http://localhost:8002/health  # Transport
curl http://localhost:8003/health  # Sightseeing
curl http://localhost:8004/health  # Dining
curl http://localhost:8005/health  # Accommodation
curl http://localhost:8006/health  # Chat
curl http://localhost:8007/health  # Memory
curl http://localhost:8008/health  # Auth
```

### **Phase 3: Database Initialization**
```powershell
# Check PostgreSQL is ready
docker-compose exec postgres pg_isready

# Check Redis is ready
docker-compose exec redis redis-cli ping

# Run database migrations (if needed)
docker-compose exec chat-service alembic upgrade head
docker-compose exec travel-planner-service alembic upgrade head
docker-compose exec transport-service alembic upgrade head
```

---

## 🧪 END-TO-END TEST SCENARIOS

### **Test 1: Single City Trip Planning** 🏙️

**Objective**: Verify complete single-city itinerary generation

**Steps**:
1. **User Authentication**
   ```bash
   POST /api/auth/register
   POST /api/auth/login
   ```
   - Create test user
   - Get JWT token
   - Verify token works

2. **Start Chat Session**
   ```bash
   POST /api/chat/conversation
   Body: {
     "message": "I want to plan a trip to Paris for 3 days"
   }
   ```
   - Verify chat responds
   - Check follow-up questions generated
   - Verify context awareness

3. **Provide Trip Details**
   ```bash
   POST /api/chat/conversation/{conversation_id}
   Body: {
     "message": "I want to arrive on March 15, 2026 and stay until March 18, 2026. Budget is moderate."
   }
   ```
   - Verify date parsing (intelligent date recommendations)
   - Check budget understanding
   - Verify preferences captured

4. **Generate Itinerary**
   ```bash
   GET /api/planner/itinerary/{trip_id}
   ```
   - Verify itinerary created
   - Check all services called:
     * Accommodation service (hotels)
     * Sightseeing service (attractions)
     * Dining service (restaurants)
     * Transport service (local transport)
   - Verify data completeness
   - Check optimization applied

5. **Validate Itinerary Structure**
   - Daily schedules present
   - Time slots logical (no overlaps)
   - Travel times included
   - Accommodation details complete
   - Restaurant recommendations with timing
   - Attractions with descriptions and ratings

**Expected Result**: ✅ Complete, optimized 3-day Paris itinerary

---

### **Test 2: Multi-City Trip Planning** 🌍

**Objective**: Verify complex multi-city itinerary generation

**Steps**:
1. **Request Multi-City Trip**
   ```bash
   POST /api/chat/conversation
   Body: {
     "message": "I want to visit London, Paris, and Rome for 10 days starting April 1, 2026"
   }
   ```

2. **Provide Preferences**
   ```bash
   POST /api/chat/conversation/{conversation_id}
   Body: {
     "message": "I prefer cultural sites, good food, and mid-range hotels. Budget is $3000."
   }
   ```

3. **Generate Multi-City Itinerary**
   ```bash
   GET /api/planner/itinerary/{trip_id}
   ```
   - Verify inter-city transport included (flights/trains)
   - Check city-specific recommendations
   - Verify logical day distribution across cities
   - Check accommodation in each city

**Expected Result**: ✅ Complete 10-day multi-city itinerary with inter-city travel

---

### **Test 3: Service Integration** 🔗

**Objective**: Verify all services communicate properly

**Individual Service Tests**:

1. **Accommodation Service**
   ```bash
   POST /api/accommodation/recommend
   Body: {
     "city": "Paris",
     "check_in": "2026-03-15",
     "check_out": "2026-03-18",
     "budget": "moderate"
   }
   ```
   - Expected: List of 3-5 hotels with details

2. **Sightseeing Service**
   ```bash
   POST /api/sightseeing/recommend
   Body: {
     "city": "Paris",
     "interests": ["culture", "history"],
     "duration_days": 3
   }
   ```
   - Expected: List of attractions with timing

3. **Dining Service**
   ```bash
   POST /api/dining/recommend
   Body: {
     "city": "Paris",
     "meal_type": "dinner",
     "cuisine_preference": "french",
     "date": "2026-03-15"
   }
   ```
   - Expected: Restaurant recommendations with details

4. **Transport Service**
   ```bash
   POST /api/transport/recommend
   Body: {
     "city": "Paris",
     "locations": ["Eiffel Tower", "Louvre Museum"]
   }
   ```
   - Expected: Transport options with timing and cost

**Expected Result**: ✅ All services respond correctly with relevant data

---

### **Test 4: Chat Service Intelligence** 🤖

**Objective**: Verify AI agent capabilities

**Conversation Flow Test**:
1. Start vague conversation: "I want a vacation"
2. Verify follow-up questions asked:
   - Where do you want to go?
   - When do you plan to travel?
   - How many days?
   - What's your budget?
   - Any preferences (food, activities)?

3. Test context awareness:
   - Refer back to previous messages
   - Remember stated preferences
   - Adjust recommendations based on feedback

4. Test progressive disclosure:
   - Initial high-level itinerary
   - Detailed day plans on request
   - Specific location details on demand

**Expected Result**: ✅ Natural, intelligent conversation flow

---

### **Test 5: Memory Service** 🧠

**Objective**: Verify user preference persistence

**Steps**:
1. Create trip with specific preferences
2. Save preferences:
   ```bash
   POST /api/memory/preferences
   Body: {
     "user_id": "test_user",
     "preferences": {
       "favorite_cuisines": ["Italian", "Japanese"],
       "hotel_preference": "boutique",
       "activity_preference": "cultural"
     }
   }
   ```

3. Start new conversation
4. Verify preferences auto-applied

**Expected Result**: ✅ User preferences remembered and applied

---

### **Test 6: Error Handling** ⚠️

**Objective**: Verify graceful error handling

**Test Scenarios**:
1. **Invalid API Key**
   - Test with invalid GOOGLE_API_KEY
   - Expected: Graceful error message, fallback behavior

2. **Service Unavailable**
   - Stop one service (e.g., dining-service)
   - Generate itinerary
   - Expected: Partial itinerary with error message

3. **Invalid Input**
   - Invalid dates (e.g., past dates)
   - Invalid city names
   - Negative budget
   - Expected: Clear validation errors

4. **Rate Limiting**
   - Make rapid API calls
   - Expected: Rate limit messages, queue handling

**Expected Result**: ✅ All errors handled gracefully

---

### **Test 7: Performance & Load** ⚡

**Objective**: Verify system performance

**Tests**:
1. **Response Time**
   - Chat response: < 2 seconds
   - Itinerary generation: < 30 seconds
   - Service health checks: < 500ms

2. **Concurrent Users**
   - Simulate 10 concurrent conversations
   - Verify no timeouts or errors

3. **Large Itinerary**
   - Request 30-day multi-city trip
   - Verify completion without timeout

**Expected Result**: ✅ Acceptable performance under load

---

### **Test 8: API Gateway** 🚪

**Objective**: Verify API Gateway routing and CORS

**Tests**:
1. **Routing**
   ```bash
   # All requests through gateway (port 80)
   curl http://localhost/api/planner/health
   curl http://localhost/api/chat/health
   curl http://localhost/api/auth/health
   ```

2. **CORS Headers**
   - Test from browser/frontend
   - Verify CORS headers present
   - Check OPTIONS requests work

3. **Rate Limiting** (if configured)
   - Test rate limits per endpoint
   - Verify rate limit headers

**Expected Result**: ✅ All requests route correctly, CORS works

---

### **Test 9: Database & Cache** 💾

**Objective**: Verify data persistence and caching

**Tests**:
1. **PostgreSQL**
   ```bash
   # Verify data persisted
   docker-compose exec postgres psql -U user -d travel_db -c "SELECT COUNT(*) FROM trips;"
   docker-compose exec postgres psql -U user -d chat_db -c "SELECT COUNT(*) FROM conversations;"
   ```

2. **Redis Cache**
   ```bash
   # Verify caching works
   docker-compose exec redis redis-cli
   > KEYS *
   > GET city:paris:sightseeing
   ```

3. **Data Integrity**
   - Create trip
   - Restart services
   - Verify trip data still exists

**Expected Result**: ✅ Data persisted and cached correctly

---

## 📊 TEST EXECUTION TRACKING

### **Test Results Summary**

| Test # | Test Name | Status | Notes |
|--------|-----------|--------|-------|
| 1 | Single City Trip | ⏳ Pending | |
| 2 | Multi-City Trip | ⏳ Pending | |
| 3 | Service Integration | ⏳ Pending | |
| 4 | Chat Intelligence | ⏳ Pending | |
| 5 | Memory Service | ⏳ Pending | |
| 6 | Error Handling | ⏳ Pending | |
| 7 | Performance & Load | ⏳ Pending | |
| 8 | API Gateway | ⏳ Pending | |
| 9 | Database & Cache | ⏳ Pending | |

---

## 🐛 KNOWN ISSUES LOG

*To be filled during testing*

| Issue # | Description | Severity | Service | Status |
|---------|-------------|----------|---------|--------|
| - | - | - | - | - |

---

## ✅ BETA RELEASE CRITERIA

### **Must Have** (Blocker)
- [ ] All services start successfully
- [ ] Health checks pass for all services
- [ ] Single-city itinerary generation works
- [ ] Chat service responds intelligently
- [ ] No critical errors in logs
- [ ] Database persistence works
- [ ] API Gateway routes correctly

### **Should Have** (High Priority)
- [ ] Multi-city itineraries work
- [ ] Memory service persists preferences
- [ ] Error handling is graceful
- [ ] Performance is acceptable (<30s for itinerary)
- [ ] All service integrations work

### **Nice to Have** (Medium Priority)
- [ ] Rate limiting works
- [ ] Caching improves performance
- [ ] Follow-up questions are intelligent
- [ ] Progressive disclosure works well

---

## 📝 TEST EXECUTION SCRIPT

```powershell
# Complete E2E test script
.\run-e2e-tests.ps1

# Or run individual test suites
pytest tests/integration/test_integration.py -v
pytest tests/integration/test_comprehensive_multi_city.py -v
pytest tests/service-specific/ -v
```

---

## 🚀 DEPLOYMENT VALIDATION

### **Pre-Beta Release Checklist**
- [ ] All E2E tests pass
- [ ] No critical bugs
- [ ] Performance acceptable
- [ ] Documentation complete
- [ ] API documentation available
- [ ] Environment variables documented
- [ ] Deployment guide tested
- [ ] Rollback plan ready

---

**Test Lead**: [Your Name]  
**Test Start**: February 6, 2026  
**Target Completion**: [Date]  
**Beta Release Date**: [Date]
