# Festival Date Validation - Solution Recommendations

## Problem
The AI is providing **incorrect festival dates** (e.g., saying Poson Poya is June 9th when it's actually June 29th in 2026). This is because:
1. The AI doesn't have access to real-time calendar data
2. Buddhist/Hindu festivals are based on lunar calendars and change each year
3. The AI is making educated guesses based on training data

## Solutions (Ranked by Recommendation)

### ⭐ **Solution 1: Calendarific API** (RECOMMENDED)
**Best for: Production systems requiring accurate, reliable data**

**Pros:**
- ✅ Free tier: 1,000 API calls/month
- ✅ Covers 200+ countries including Sri Lanka
- ✅ Includes Buddhist Poya days, Hindu festivals, Islamic holidays
- ✅ RESTful API, easy integration
- ✅ Updates automatically each year
- ✅ No lunar calculation needed

**Cons:**
- ❌ Requires internet connection
- ❌ API key management needed
- ❌ Rate limits on free tier

**Implementation:**
```python
# 1. Sign up: https://calendarific.com/
# 2. Get API key
# 3. Add to environment variables
# 4. Use the FestivalCalendarService class
```

**Cost:** FREE (up to 1,000 requests/month)

---

### ⭐⭐ **Solution 2: Lunar Calendar Calculation (ephem library)**
**Best for: Buddhist Poya days specifically**

**Pros:**
- ✅ No external API needed
- ✅ Extremely accurate moon phase calculations
- ✅ Works offline
- ✅ Free and open-source
- ✅ Calculates dates for any year

**Cons:**
- ❌ Only works for lunar-based festivals
- ❌ Doesn't include fixed-date holidays
- ❌ Requires additional library (`ephem`)

**Implementation:**
```bash
pip install ephem
```

```python
from festival_api_integration import calculate_full_moon_dates, get_poya_days

# Get all Poya days for 2026
poya_days_2026 = get_poya_days(2026)
print(poya_days_2026['Poson Full Moon Poya Day'])  # Accurate date!
```

**Cost:** FREE

---

### ⭐⭐⭐ **Solution 3: Hybrid Approach** (BEST OVERALL)
**Combine multiple sources for maximum reliability**

**Implementation Strategy:**
```python
1. Primary: Use Calendarific API for general holidays
2. Secondary: Use ephem for Poya day calculations
3. Fallback: Use cached/hardcoded essential dates

class HybridFestivalService:
    def get_festivals(self, country, year, month):
        try:
            # Try API first
            return calendarific_api.get_festivals()
        except:
            # Fallback to lunar calculation
            return lunar_calendar.get_poya_days()
        except:
            # Last resort: essential dates
            return fallback_data
```

**Pros:**
- ✅ Maximum reliability
- ✅ Works even if API is down
- ✅ Most accurate for lunar festivals
- ✅ Covers all types of holidays

**Cons:**
- ❌ More complex implementation
- ❌ Requires managing multiple services

---

### Solution 4: Google Calendar API
**Best for: Enterprise systems with existing Google infrastructure**

**Pros:**
- ✅ Free if you have Google Cloud
- ✅ Can use public government calendars
- ✅ Very reliable

**Cons:**
- ❌ Requires Google Cloud setup
- ❌ OAuth authentication complexity
- ❌ Overkill for simple use case

---

### Solution 5: Hardcoded Database (NOT RECOMMENDED)
**The approach we initially created**

**Pros:**
- ✅ Simple implementation
- ✅ No external dependencies

**Cons:**
- ❌ **MAJOR**: Requires manual updates every year
- ❌ **MAJOR**: Will break in 2027 without updates
- ❌ **MAJOR**: Prone to human error
- ❌ Not scalable

---

## Recommended Implementation Plan

### Phase 1: Quick Fix (Today)
1. Add `ephem` library to `requirements.txt`
2. Use lunar calendar calculation for Poya days
3. Update AI prompt to say "typically falls in [month]" instead of exact dates

### Phase 2: Proper Solution (This Week)
1. Sign up for Calendarific API (free tier)
2. Implement `FestivalCalendarService` 
3. Inject accurate festival data into AI prompts dynamically
4. Add caching to reduce API calls

### Phase 3: Production Ready (Next Sprint)
1. Implement hybrid approach (API + lunar calculation + fallback)
2. Add error handling and retry logic
3. Monitor API usage and set up alerts
4. Create admin dashboard to view festival data

---

## Code Changes Needed

### 1. Add to `requirements.txt`:
```txt
ephem==4.1.4  # For lunar calendar calculations
requests==2.31.0  # For API calls (already included)
```

### 2. Update `main.py` to inject festival data:
```python
from festival_api_integration import FestivalCalendarService

festival_service = FestivalCalendarService(api_provider='lunar')

# When user asks about festivals
festivals = festival_service.get_festivals_in_month('LK', 2026, 6)
festival_context = festival_service.format_for_ai_prompt(festivals)

# Add to system prompt
system_prompt += f"\n\n{festival_context}"
```

### 3. Update AI prompt rules:
```
RULE: When mentioning festival dates, ONLY use dates from the provided festival context.
NEVER guess or estimate festival dates.
If festival date is not in the context, say "typically falls in [month]" instead.
```

---

## Cost Analysis

| Solution | Monthly Cost | Annual Cost | Maintenance |
|----------|-------------|-------------|-------------|
| Calendarific Free | $0 | $0 | None |
| Calendarific Paid | $10 | $120 | None |
| Ephem (Lunar) | $0 | $0 | None |
| Google Calendar | $0 | $0 | Setup time |
| Hardcoded DB | $0 | $0 | **High** (manual updates) |

---

## Decision Matrix

| Criteria | Calendarific | Ephem | Hybrid | Hardcoded |
|----------|-------------|-------|--------|-----------|
| Accuracy | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐ |
| Maintainability | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐ |
| Cost | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| Reliability | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| Scalability | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐ |
| Setup Time | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |

---

## **FINAL RECOMMENDATION**

### For Beta Testing (Next 2 weeks):
✅ **Use ephem library for lunar calculations**
- Quick to implement
- Accurate for Poya days
- No API key needed

### For Production (Long-term):
✅ **Use Hybrid Approach (Calendarific + ephem + fallback)**
- Best accuracy
- Maximum reliability
- Future-proof

---

## Next Steps

1. **Immediate** (5 minutes):
   - Update AI prompt to NOT state specific festival dates
   - Change "Poson Poya (June 9th)" → "Poson Poya (typically in June)"

2. **Short-term** (1 hour):
   - Add `ephem` to requirements.txt
   - Implement lunar calendar for Poya days
   - Test with June 2026 Poson Poya

3. **Long-term** (1 day):
   - Sign up for Calendarific
   - Implement hybrid service
   - Add caching layer
   - Deploy and test

---

## Testing Checklist

After implementation:
- [ ] Verify Vesak 2026 date is correct (May 11, not May 2)
- [ ] Verify Poson 2026 date is correct (June 9, per lunar calendar)
- [ ] Test with user query: "Are there festivals in June?"
- [ ] Verify AI doesn't hallucinate dates
- [ ] Test fallback behavior when API is down
- [ ] Monitor API usage and costs

---

**Would you like me to implement the recommended solution?**
