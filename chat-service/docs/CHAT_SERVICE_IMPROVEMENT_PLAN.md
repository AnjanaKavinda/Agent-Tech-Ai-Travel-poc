# 🤖 Chat Service - Comprehensive Improvement Plan

## 📊 Current State Analysis

### Architecture
The chat service is a **multi-agent LangGraph system** with:
- **Chat Agent** (Supervisor): Routes requests to specialized agents
- **Experience Agent**: Handles destination/activity suggestions
- **Itinerary Agent**: Manages day-wise trip planning
- **4 Gemini Models**: chat, exp (experience), itin (itinerary), sum (summarization)

### Integration Points
- **Travel Planner Service** (8005): `/plan_experience` endpoint
- **Dining Service** (8003): Called via planner
- **Sightseeing Service** (8007): Called via planner  
- **Transport Service** (8010): Called via planner
- **Memory Service**: Semantic search for conversation context

### Current Issues

#### 1. 🚨 API Quota Management
**Problem**: Uses 4 separate Gemini API keys with **5 RPM limit each**
```python
chat_key = os.getenv('chat')      # 5 RPM
exp_key = os.getenv('exp')        # 5 RPM
itin_key = os.getenv('itin')      # 5 RPM
sum_key = os.getenv('sum')        # 5 RPM
```

**Issues**:
- All 4 keys likely point to same API key (same quota!)
- No rate limiting or fallback handling
- Will exhaust quota quickly in multi-turn conversations
- No error recovery when quota exceeded

#### 2. ❌ Missing Follow-up Question Logic
**Problem**: No system to detect missing trip information

**Current Flow**:
```
User: "Plan a trip to Paris"
Agent: [Tries to call planner without required fields]
Result: Fails or uses defaults
```

**Missing Detection**:
- No check for: dates, budget, number of travelers, preferences
- No intelligent prompt for missing info
- No contextual follow-up generation

#### 3. ⚠️ Service Integration Issues
**Problems**:
- Basic error handling in `ServiceClient` (only 2 retries)
- No specific handling for 502/500 errors from downstream services
- No fallback when planner/dining/sightseeing/transport fail
- Limited timeout handling (8s default)

#### 4. 📝 Conversation Flow Issues
**Problems**:
- State management in memory (lost on restart)
- No validation before calling expensive planner service
- No cost estimation or user confirmation for complex trips
- Follow-up suggestions are basic (`agent_result.get("suggestions")`)

---

## 🎯 Improvement Plan

### Phase 1: API Quota Management (High Priority) ⚡

#### A. Multi-Key Support
**File**: `chat-service/multi_agents.py`

**Add after line 24**:
```python
# Support multiple API keys for quota management
def _get_api_key(key_name: str, index: int = 1) -> str:
    """
    Get API key with fallback support.
    Supports KEY, KEY_2, KEY_3, etc.
    """
    primary = os.getenv(key_name)
    if index == 1:
        return primary
    
    alt_key = os.getenv(f"{key_name}_{index}")
    return alt_key if alt_key else primary

# Load multiple keys for rotation
CHAT_KEYS = [_get_api_key('chat', i) for i in range(1, 4)]  # chat, chat_2, chat_3
EXP_KEYS = [_get_api_key('exp', i) for i in range(1, 4)]
ITIN_KEYS = [_get_api_key('itin', i) for i in range(1, 4)]
SUM_KEYS = [_get_api_key('sum', i) for i in range(1, 4)]

print(f"DEBUG: Loaded {len(set(CHAT_KEYS))} unique chat keys")
print(f"DEBUG: Loaded {len(set(EXP_KEYS))} unique exp keys")
print(f"DEBUG: Loaded {len(set(ITIN_KEYS))} unique itin keys")
print(f"DEBUG: Loaded {len(set(SUM_KEYS))} unique sum keys")
```

#### B. Rate-Limited Model Factory
**Add new file**: `chat-service/model_factory.py`

```python
import asyncio
import time
from typing import List
from langchain_google_genai import ChatGoogleGenerativeAI

class RateLimitedModelFactory:
    """Factory for creating rate-limited Gemini models with fallback"""
    
    def __init__(self, api_keys: List[str], rpm_limit: int = 5):
        self.api_keys = [k for k in api_keys if k]  # Remove None/empty
        self.rpm_limit = rpm_limit
        self.request_times = {key: [] for key in self.api_keys}
        self.current_key_index = 0
    
    def _get_next_key(self) -> str:
        """Round-robin key selection"""
        key = self.api_keys[self.current_key_index]
        self.current_key_index = (self.current_key_index + 1) % len(self.api_keys)
        return key
    
    async def _wait_if_needed(self, api_key: str):
        """Enforce RPM limit per key"""
        now = time.time()
        
        # Remove requests older than 60 seconds
        self.request_times[api_key] = [
            t for t in self.request_times[api_key] 
            if now - t < 60
        ]
        
        # If at limit, wait
        if len(self.request_times[api_key]) >= self.rpm_limit:
            oldest = self.request_times[api_key][0]
            wait_time = 60 - (now - oldest) + 1
            print(f"⏳ Rate limit: waiting {wait_time:.1f}s for key ...{api_key[-8:]}")
            await asyncio.sleep(wait_time)
            self.request_times[api_key] = []
        
        # Record this request
        self.request_times[api_key].append(time.time())
    
    def create_model(self, model_name: str, temperature: float = 0.7) -> ChatGoogleGenerativeAI:
        """Create model with next available API key"""
        api_key = self._get_next_key()
        
        return ChatGoogleGenerativeAI(
            cache=False,
            model=f"models/{model_name}",
            temperature=temperature,
            google_api_key=api_key,
            max_retries=3,
            timeout=30.0,
        )

# Global factories
chat_factory = RateLimitedModelFactory(CHAT_KEYS, rpm_limit=5)
exp_factory = RateLimitedModelFactory(EXP_KEYS, rpm_limit=5)
itin_factory = RateLimitedModelFactory(ITIN_KEYS, rpm_limit=5)
sum_factory = RateLimitedModelFactory(SUM_KEYS, rpm_limit=5)
```

### Phase 2: Intelligent Follow-up Questions 🧠

#### A. Missing Information Detector
**Add new file**: `chat-service/follow_up_generator.py`

```python
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta

class TripPlanningContext:
    """Tracks what information is needed for trip planning"""
    
    REQUIRED_FIELDS = {
        "destination": {"type": "list", "min": 1, "prompt": "Where would you like to go?"},
        "depart_date": {"type": "date", "prompt": "When do you plan to depart?"},
        "return_date": {"type": "date", "prompt": "When will you return?"},
        "pax": {"type": "int", "min": 1, "prompt": "How many people are traveling?"},
    }
    
    OPTIONAL_FIELDS = {
        "budget": {"type": "int", "prompt": "Do you have a budget in mind?"},
        "interests": {"type": "list", "prompt": "What are your main interests? (e.g., culture, food, adventure)"},
        "diet": {"type": "list", "prompt": "Any dietary preferences?"},
        "cuisine": {"type": "list", "prompt": "Preferred cuisine types?"},
    }
    
    @classmethod
    def analyze_context(cls, parsed_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze what information is missing from the conversation.
        
        Returns:
            {
                "is_complete": bool,
                "missing_required": List[str],
                "missing_optional": List[str],
                "completeness_score": float (0-1),
                "next_question": str or None
            }
        """
        missing_required = []
        missing_optional = []
        
        # Check required fields
        for field, config in cls.REQUIRED_FIELDS.items():
            value = parsed_data.get(field)
            
            if not value:
                missing_required.append(field)
            elif config["type"] == "list" and len(value) < config.get("min", 1):
                missing_required.append(field)
        
        # Check optional fields (for better recommendations)
        for field, config in cls.OPTIONAL_FIELDS.items():
            if not parsed_data.get(field):
                missing_optional.append(field)
        
        # Calculate completeness
        total_fields = len(cls.REQUIRED_FIELDS) + len(cls.OPTIONAL_FIELDS)
        filled_fields = total_fields - len(missing_required) - len(missing_optional)
        completeness_score = filled_fields / total_fields
        
        # Generate next question
        next_question = None
        if missing_required:
            field = missing_required[0]
            next_question = cls.REQUIRED_FIELDS[field]["prompt"]
        elif missing_optional and len(missing_optional) > 2:  # Ask if missing many optional
            field = missing_optional[0]
            next_question = cls.OPTIONAL_FIELDS[field]["prompt"]
        
        return {
            "is_complete": len(missing_required) == 0,
            "missing_required": missing_required,
            "missing_optional": missing_optional,
            "completeness_score": completeness_score,
            "next_question": next_question,
            "can_proceed": len(missing_required) == 0,
        }
    
    @classmethod
    def generate_follow_up_questions(cls, context: Dict[str, Any], conversation_stage: str = "initial") -> List[str]:
        """
        Generate contextual follow-up questions based on what's known.
        
        Args:
            context: Current parsed trip data
            conversation_stage: "initial", "refining", "confirming"
        
        Returns:
            List of suggested follow-up questions
        """
        questions = []
        
        if conversation_stage == "initial":
            # Core trip planning questions
            if not context.get("destination"):
                questions.extend([
                    "Which destinations are you interested in?",
                    "Any specific cities or countries you'd like to visit?",
                    "Are you thinking of a single destination or multi-city trip?"
                ])
            
            if not context.get("depart_date"):
                questions.extend([
                    "When would you like to start your trip?",
                    "Do you have specific travel dates in mind?",
                    "What month are you planning to travel?"
                ])
            
            if not context.get("pax"):
                questions.extend([
                    "How many people will be traveling?",
                    "Is this a solo trip, couple, or group travel?"
                ])
        
        elif conversation_stage == "refining":
            # Preference and detail questions
            if not context.get("interests"):
                questions.extend([
                    "What type of experiences interest you? (culture, food, adventure, relaxation)",
                    "Are you more interested in historical sites, nature, or city exploration?",
                    "Any must-see attractions or activities?"
                ])
            
            if not context.get("budget"):
                questions.extend([
                    "Do you have a budget range for this trip?",
                    "Are you looking for budget-friendly, mid-range, or luxury options?"
                ])
            
            if context.get("destination") and len(context["destination"]) > 1:
                questions.extend([
                    "Do you have a preferred order for visiting these cities?",
                    "How many days would you like to spend in each location?"
                ])
        
        elif conversation_stage == "confirming":
            # Confirmation and finalization
            dest = context.get("destination", ["your destinations"])
            dest_str = ", ".join(dest) if isinstance(dest, list) else str(dest)
            
            questions.extend([
                f"Would you like me to create a detailed itinerary for {dest_str}?",
                "Should I include dining and sightseeing recommendations?",
                "Any specific preferences for accommodation or transportation?"
            ])
        
        return questions[:3]  # Return top 3 most relevant
    
    @classmethod
    def create_confirmation_summary(cls, context: Dict[str, Any]) -> str:
        """Generate a summary of parsed trip details for user confirmation"""
        parts = []
        
        if dest := context.get("destination"):
            dest_str = ", ".join(dest) if isinstance(dest, list) else str(dest)
            parts.append(f"📍 **Destination**: {dest_str}")
        
        if dep := context.get("depart_date"):
            ret = context.get("return_date", "")
            parts.append(f"📅 **Dates**: {dep} to {ret}")
        
        if pax := context.get("pax"):
            parts.append(f"👥 **Travelers**: {pax} {'person' if pax == 1 else 'people'}")
        
        if budget := context.get("budget"):
            parts.append(f"💰 **Budget**: ${budget:,}")
        
        if interests := context.get("interests"):
            int_str = ", ".join(interests) if isinstance(interests, list) else str(interests)
            parts.append(f"🎯 **Interests**: {int_str}")
        
        if not parts:
            return ""
        
        summary = "Let me confirm your trip details:\n\n" + "\n".join(parts)
        summary += "\n\nShall I create a detailed itinerary based on these preferences?"
        
        return summary
```

### Phase 3: Enhanced Service Integration 🔄

#### A. Robust Service Client
**Update**: `chat-service/main.py` - Improve ServiceClient class

```python
class EnhancedServiceClient:
    """Enhanced client with better error handling and fallbacks"""
    
    def __init__(self, base_url: str, service_name: str, default_headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url.rstrip("/")
        self.service_name = service_name
        self.default_headers = default_headers or {}
        self.circuit_breaker_failures = 0
        self.circuit_breaker_threshold = 5
        self.circuit_breaker_reset_time = None
    
    def _is_circuit_open(self) -> bool:
        """Check if circuit breaker is open (too many failures)"""
        if self.circuit_breaker_failures < self.circuit_breaker_threshold:
            return False
        
        if self.circuit_breaker_reset_time:
            if asyncio.get_event_loop().time() > self.circuit_breaker_reset_time:
                # Reset circuit breaker
                self.circuit_breaker_failures = 0
                self.circuit_breaker_reset_time = None
                return False
        else:
            # Set reset time (30 seconds from now)
            self.circuit_breaker_reset_time = asyncio.get_event_loop().time() + 30
        
        return True
    
    async def post_json(
        self,
        path: str,
        json: Dict[str, Any],
        extra_headers: Optional[Dict[str, str]] = None,
        timeout: Optional[httpx.Timeout] = None,
        retries: int = 3,
        backoff: float = 1.0,
    ) -> Dict[str, Any]:
        """
        POST JSON with enhanced error handling.
        
        Handles:
        - Circuit breaker for repeated failures
        - Exponential backoff
        - Specific error handling for 429 (quota), 502/503 (gateway), 500 (internal)
        - Graceful degradation
        """
        if self._is_circuit_open():
            raise HTTPException(
                503, 
                f"{self.service_name} temporarily unavailable (circuit breaker open). "
                f"Retry in {int(self.circuit_breaker_reset_time - asyncio.get_event_loop().time())}s"
            )
        
        url = f"{self.base_url}{path}"
        headers = {**self.default_headers, **(extra_headers or {})}
        timeout = timeout or httpx.Timeout(30.0, connect=5.0)
        
        last_error: Optional[Exception] = None
        last_status: Optional[int] = None
        
        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(retries + 1):
                try:
                    print(f"🔄 [{self.service_name}] Attempt {attempt + 1}/{retries + 1}")
                    
                    response = await client.post(url, json=json, headers=headers)
                    last_status = response.status_code
                    
                    # Success
                    if response.status_code == 200:
                        self.circuit_breaker_failures = max(0, self.circuit_breaker_failures - 1)
                        return response.json()
                    
                    # Handle specific errors
                    if response.status_code == 429:
                        # Rate limit - wait longer
                        wait_time = backoff * (3 ** attempt)
                        print(f"⏳ [{self.service_name}] Rate limited, waiting {wait_time}s")
                        await asyncio.sleep(wait_time)
                        continue
                    
                    elif response.status_code in [502, 503]:
                        # Gateway/Service unavailable - retry with backoff
                        print(f"⚠️  [{self.service_name}] Gateway error {response.status_code}")
                        await asyncio.sleep(backoff * (2 ** attempt))
                        continue
                    
                    elif response.status_code == 500:
                        # Internal error - may be transient
                        print(f"❌ [{self.service_name}] Internal server error")
                        await asyncio.sleep(backoff * (2 ** attempt))
                        continue
                    
                    else:
                        # Other error - raise immediately
                        response.raise_for_status()
                
                except httpx.TimeoutException as e:
                    last_error = e
                    print(f"⏱️  [{self.service_name}] Timeout on attempt {attempt + 1}")
                    await asyncio.sleep(backoff * (2 ** attempt))
                
                except httpx.HTTPStatusError as e:
                    last_error = e
                    last_status = e.response.status_code
                    print(f"❌ [{self.service_name}] HTTP {last_status}")
                    await asyncio.sleep(backoff * (2 ** attempt))
                
                except Exception as e:
                    last_error = e
                    print(f"❌ [{self.service_name}] Unexpected error: {type(e).__name__}")
                    await asyncio.sleep(backoff * (2 ** attempt))
        
        # All retries exhausted
        self.circuit_breaker_failures += 1
        
        error_msg = f"{self.service_name} failed after {retries + 1} attempts"
        if last_status:
            error_msg += f" (HTTP {last_status})"
        if last_error:
            error_msg += f": {str(last_error)[:200]}"
        
        raise HTTPException(502, error_msg)
```

### Phase 4: Conversation Flow Improvements 💬

#### A. Pre-Flight Validation
**Add to**: `chat-service/main.py`

```python
async def validate_and_prepare_planner_request(
    parsed_data: Dict[str, Any],
    user_id: str
) -> tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """
    Validate parsed data and prepare planner request.
    
    Returns:
        (is_valid, error_message, planner_payload)
    """
    from follow_up_generator import TripPlanningContext
    
    # Analyze completeness
    analysis = TripPlanningContext.analyze_context(parsed_data)
    
    # Not ready to plan
    if not analysis["can_proceed"]:
        missing = ", ".join(analysis["missing_required"])
        follow_up = analysis["next_question"]
        
        error_msg = f"I need a bit more information to create your itinerary. {follow_up}"
        return False, error_msg, None
    
    # Generate confirmation summary if mostly complete
    if analysis["completeness_score"] > 0.7:
        summary = TripPlanningContext.create_confirmation_summary(parsed_data)
        if summary:
            # Return for user confirmation
            return False, summary, None
    
    # Build planner payload
    planner_payload = {
        "user_id": user_id,
        "destination": parsed_data.get("destination", []),
        "depart_date": parsed_data.get("depart_date"),
        "return_date": parsed_data.get("return_date"),
        "pax": parsed_data.get("pax", 1),
        "budget": parsed_data.get("budget"),
        "prefs": {
            "interests": parsed_data.get("interests", []),
            "diet": parsed_data.get("diet", []),
            "cuisine": parsed_data.get("cuisine", []),
        },
    }
    
    return True, None, planner_payload
```

---

## 🧪 Testing Plan

### Test Categories

#### 1. Unit Tests
- Follow-up question generation
- Missing information detection
- Context analysis
- Service client error handling

#### 2. Integration Tests
- Full conversation flow
- Service integration (planner/dining/sightseeing/transport)
- Multi-turn conversations
- Error recovery

#### 3. Load Tests
- API quota management under load
- Rate limiting effectiveness
- Circuit breaker functionality

### Test File Structure
```
chat-service/
├── tests/
│   ├── __init__.py
│   ├── test_follow_up_generator.py
│   ├── test_service_integration.py
│   ├── test_conversation_flow.py
│   ├── test_api_quota.py
│   └── fixtures/
│       ├── sample_conversations.json
│       └── mock_responses.json
```

---

## 📝 Implementation Checklist

### Phase 1: API Quota (Day 1)
- [ ] Add multi-key support to multi_agents.py
- [ ] Create model_factory.py with rate limiting
- [ ] Update all model instantiations
- [ ] Test with 2-3 API keys
- [ ] Monitor RPM limits

### Phase 2: Follow-up Questions (Day 2)
- [ ] Create follow_up_generator.py
- [ ] Implement TripPlanningContext class
- [ ] Add missing info detection
- [ ] Generate contextual follow-ups
- [ ] Test with various conversation states

### Phase 3: Service Integration (Day 3)
- [ ] Create EnhancedServiceClient
- [ ] Add circuit breaker logic
- [ ] Improve error handling
- [ ] Add fallback responses
- [ ] Test with service failures

### Phase 4: Testing (Day 4-5)
- [ ] Write unit tests
- [ ] Write integration tests
- [ ] Create test fixtures
- [ ] Run load tests
- [ ] Document results

---

## 🎯 Success Metrics

- ✅ **API Quota**: No 429 errors under normal load (10 req/min)
- ✅ **Follow-ups**: 90%+ relevant questions generated
- ✅ **Service Integration**: 95%+ success rate with retries
- ✅ **Conversation Flow**: <3s response time for chat, <60s for planning
- ✅ **Error Recovery**: Graceful degradation, no crashes

---

## 📚 Next Steps

After implementation:
1. Deploy to staging
2. Run integration tests with real services
3. Monitor API usage and quota
4. Collect user feedback on follow-up questions
5. Optimize based on metrics

Want me to start implementing any specific phase?
