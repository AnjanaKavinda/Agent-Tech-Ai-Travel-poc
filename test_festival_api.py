"""
Test the festival API integration to verify the keys work
"""
import sys
sys.path.append('chat-service')

from festival_api_integration import (
    FestivalCalendarService,
    get_festivals_in_month_from_api,
    get_holidays_from_abstract_api
)

print("="*80)
print("🧪 TESTING FESTIVAL API INTEGRATION")
print("="*80)

# Test 1: Calendarific API for Sri Lanka June 2026
print("\n📅 Test 1: Calendarific API - Sri Lanka June 2026")
print("-" * 80)
try:
    june_festivals = get_festivals_in_month_from_api('LK', 2026, 6)
    if june_festivals:
        print(f"✅ SUCCESS! Found {len(june_festivals)} festivals/holidays in June 2026:")
        for festival in june_festivals:
            print(f"   - {festival['name']}: {festival['date'].strftime('%B %d, %Y')}")
            if 'Poson' in festival['name']:
                print(f"      ⭐ POSON POYA DATE: {festival['date'].strftime('%B %d, %Y')}")
    else:
        print("❌ No festivals found (API might have failed)")
except Exception as e:
    print(f"❌ ERROR: {e}")

# Test 2: Calendarific API for Sri Lanka May 2026
print("\n📅 Test 2: Calendarific API - Sri Lanka May 2026")
print("-" * 80)
try:
    may_festivals = get_festivals_in_month_from_api('LK', 2026, 5)
    if may_festivals:
        print(f"✅ SUCCESS! Found {len(may_festivals)} festivals/holidays in May 2026:")
        for festival in may_festivals:
            print(f"   - {festival['name']}: {festival['date'].strftime('%B %d, %Y')}")
            if 'Vesak' in festival['name']:
                print(f"      ⭐ VESAK POYA DATE: {festival['date'].strftime('%B %d, %Y')}")
    else:
        print("❌ No festivals found")
except Exception as e:
    print(f"❌ ERROR: {e}")

# Test 3: Abstract API for Sri Lanka June 2026
print("\n📅 Test 3: Abstract API - Sri Lanka June 2026")
print("-" * 80)
try:
    abstract_june = get_holidays_from_abstract_api('LK', 2026, 6)
    if abstract_june:
        print(f"✅ SUCCESS! Found {len(abstract_june)} holidays in June 2026:")
        for holiday in abstract_june:
            print(f"   - {holiday['name']}: {holiday['date'].strftime('%B %d, %Y')}")
    else:
        print("⚠️ No holidays found (might be API limitation)")
except Exception as e:
    print(f"❌ ERROR: {e}")

# Test 4: FestivalCalendarService with Calendarific
print("\n📅 Test 4: FestivalCalendarService (Unified Interface)")
print("-" * 80)
try:
    service = FestivalCalendarService(api_provider='calendarific')
    festivals = service.get_festivals_in_month('LK', 2026, 6)
    
    if festivals:
        print(f"✅ SUCCESS! Service returned {len(festivals)} festivals")
        
        # Format for AI prompt
        formatted = service.format_for_ai_prompt(festivals)
        print("\n📝 Formatted for AI Prompt:")
        print(formatted)
    else:
        print("❌ Service returned no festivals")
except Exception as e:
    print(f"❌ ERROR: {e}")

print("\n" + "="*80)
print("🎯 VERIFICATION SUMMARY")
print("="*80)

# Check if we got the correct Poson Poya date
print("\n🔍 Checking Poson Poya date accuracy:")
print("   Expected: June 29, 2026 (according to user)")
print("   API Result: Check above ⬆️")
print("\nIf the API shows June 9 for Poson, we may need lunar calendar calculation.")
print("If it shows June 29, the API is accurate! ✅")

print("\n" + "="*80)
