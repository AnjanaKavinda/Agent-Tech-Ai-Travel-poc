"""
Festival Calendar Database for Sri Lanka
Provides accurate dates for festivals and public holidays
"""
from datetime import date
from typing import List, Dict, Optional

# Sri Lanka Public Holidays and Festivals for 2026
SRI_LANKA_FESTIVALS_2026 = {
    # Fixed date holidays
    "New Year's Day": date(2026, 1, 1),
    "Tamil Thai Pongal Day": date(2026, 1, 14),
    "Independence Day": date(2026, 2, 4),
    "Sinhala and Tamil New Year": [date(2026, 4, 13), date(2026, 4, 14)],
    "May Day": date(2026, 5, 1),
    "Christmas Day": date(2026, 12, 25),
    
    # Poya Days (Full Moon Days) - Buddhist Holidays
    # These are based on lunar calendar - 2026 dates
    "Duruthu Full Moon Poya Day": date(2026, 1, 12),
    "Navam Full Moon Poya Day": date(2026, 2, 10),
    "Madin Full Moon Poya Day": date(2026, 3, 12),
    "Bak Full Moon Poya Day": date(2026, 4, 11),
    "Vesak Full Moon Poya Day": date(2026, 5, 11),  # Most important Buddhist festival
    "Poson Full Moon Poya Day": date(2026, 6, 9),   # Celebrates arrival of Buddhism
    "Esala Full Moon Poya Day": date(2026, 7, 8),
    "Nikini Full Moon Poya Day": date(2026, 8, 7),
    "Binara Full Moon Poya Day": date(2026, 9, 5),
    "Vap Full Moon Poya Day": date(2026, 10, 5),
    "Il Full Moon Poya Day": date(2026, 11, 3),
    "Unduvap Full Moon Poya Day": date(2026, 12, 3),
    
    # Hindu Festivals
    "Maha Sivarathri Day": date(2026, 2, 26),
    "Deepavali Festival Day": date(2026, 11, 12),
    
    # Islamic Festivals (Note: These are approximate, based on lunar calendar)
    "Milad-un-Nabi": date(2026, 9, 15),  # Prophet's Birthday (approx)
    "Eid-ul-Fitr": date(2026, 3, 31),    # End of Ramadan (approx)
    "Eid-ul-Alha": date(2026, 6, 7),     # Festival of Sacrifice (approx)
}

# Major cultural events (not public holidays but significant)
SRI_LANKA_EVENTS_2026 = {
    "Kandy Esala Perahera": {
        "month": 7,  # July
        "description": "Grand Buddhist procession in Kandy, usually mid-July to early August",
        "duration_days": 10,
        "approximate_start": date(2026, 7, 15),
    },
    "Nallur Festival": {
        "month": 8,  # August
        "description": "Hindu festival in Jaffna, 25-day celebration",
        "duration_days": 25,
        "approximate_start": date(2026, 8, 1),
    },
}


def get_festivals_in_month(year: int, month: int) -> List[Dict[str, any]]:
    """
    Get all festivals and holidays in a specific month
    
    Args:
        year: Year (e.g., 2026)
        month: Month number (1-12)
    
    Returns:
        List of festival dictionaries with name, date, and description
    """
    if year != 2026:
        return []  # Only 2026 data available currently
    
    festivals_in_month = []
    
    for festival_name, festival_date in SRI_LANKA_FESTIVALS_2026.items():
        if isinstance(festival_date, list):
            # Multi-day festival
            for single_date in festival_date:
                if single_date.month == month:
                    festivals_in_month.append({
                        "name": festival_name,
                        "date": single_date,
                        "type": "public_holiday",
                        "description": get_festival_description(festival_name)
                    })
        elif festival_date.month == month:
            festivals_in_month.append({
                "name": festival_name,
                "date": festival_date,
                "type": "public_holiday",
                "description": get_festival_description(festival_name)
            })
    
    # Add cultural events
    for event_name, event_info in SRI_LANKA_EVENTS_2026.items():
        if event_info["month"] == month:
            festivals_in_month.append({
                "name": event_name,
                "date": event_info["approximate_start"],
                "type": "cultural_event",
                "description": event_info["description"],
                "duration_days": event_info.get("duration_days", 1)
            })
    
    return sorted(festivals_in_month, key=lambda x: x["date"])


def get_festival_description(festival_name: str) -> str:
    """Get description for a festival"""
    descriptions = {
        "Vesak Full Moon Poya Day": "Most important Buddhist festival celebrating the birth, enlightenment, and death of Buddha. Colorful lanterns, decorations, and processions throughout the country.",
        "Poson Full Moon Poya Day": "Celebrates the arrival of Buddhism to Sri Lanka. Major pilgrimages to Mihintale and Anuradhapura.",
        "Sinhala and Tamil New Year": "Traditional New Year celebration with cultural activities, games, and family gatherings.",
        "Kandy Esala Perahera": "Grand Buddhist procession featuring elephants, dancers, drummers, and the Sacred Tooth Relic.",
        "Deepavali Festival Day": "Hindu Festival of Lights celebrated with oil lamps, fireworks, and sweets.",
        "May Day": "International Workers' Day, public holiday.",
        "Independence Day": "Celebrates Sri Lanka's independence from British rule.",
    }
    return descriptions.get(festival_name, "Public holiday in Sri Lanka")


def validate_festival_date(festival_name: str, stated_date: date) -> Dict[str, any]:
    """
    Validate if a stated festival date is correct
    
    Args:
        festival_name: Name of the festival
        stated_date: The date someone claims the festival is on
    
    Returns:
        Dictionary with validation result
    """
    actual_date = SRI_LANKA_FESTIVALS_2026.get(festival_name)
    
    if actual_date is None:
        return {
            "valid": None,
            "message": f"Festival '{festival_name}' not found in 2026 calendar"
        }
    
    if isinstance(actual_date, list):
        if stated_date in actual_date:
            return {
                "valid": True,
                "actual_date": actual_date,
                "message": f"Correct! {festival_name} is on {stated_date.strftime('%B %d, %Y')}"
            }
        else:
            return {
                "valid": False,
                "actual_date": actual_date,
                "stated_date": stated_date,
                "message": f"Incorrect. {festival_name} is on {[d.strftime('%B %d') for d in actual_date]}, not {stated_date.strftime('%B %d')}"
            }
    else:
        if stated_date == actual_date:
            return {
                "valid": True,
                "actual_date": actual_date,
                "message": f"Correct! {festival_name} is on {stated_date.strftime('%B %d, %Y')}"
            }
        else:
            return {
                "valid": False,
                "actual_date": actual_date,
                "stated_date": stated_date,
                "message": f"Incorrect. {festival_name} is on {actual_date.strftime('%B %d, %Y')}, not {stated_date.strftime('%B %d, %Y')}"
            }


def get_date_range_with_festival(festival_name: str, trip_duration_days: int = 3) -> Optional[Dict]:
    """
    Get recommended date range that includes a specific festival
    
    Args:
        festival_name: Name of the festival
        trip_duration_days: Duration of the trip in days
    
    Returns:
        Dictionary with start_date and end_date
    """
    festival_date = SRI_LANKA_FESTIVALS_2026.get(festival_name)
    
    if festival_date is None:
        return None
    
    if isinstance(festival_date, list):
        festival_date = festival_date[0]  # Use first date for multi-day festivals
    
    # Calculate date range that includes the festival
    from datetime import timedelta
    
    # Option 1: Festival on first day
    option1_start = festival_date
    option1_end = festival_date + timedelta(days=trip_duration_days - 1)
    
    # Option 2: Festival on second day
    option2_start = festival_date - timedelta(days=1)
    option2_end = option2_start + timedelta(days=trip_duration_days - 1)
    
    # Option 3: Festival in the middle
    days_before = trip_duration_days // 2
    option3_start = festival_date - timedelta(days=days_before)
    option3_end = option3_start + timedelta(days=trip_duration_days - 1)
    
    return {
        "festival_date": festival_date,
        "options": [
            {"start": option1_start, "end": option1_end, "position": "first_day"},
            {"start": option2_start, "end": option2_end, "position": "second_day"},
            {"start": option3_start, "end": option3_end, "position": "middle"},
        ]
    }


def format_festivals_for_prompt(year: int, month: int) -> str:
    """
    Format festivals for a specific month in a way that can be included in AI prompt
    
    Args:
        year: Year
        month: Month number (1-12)
    
    Returns:
        Formatted string of festivals
    """
    festivals = get_festivals_in_month(year, month)
    
    if not festivals:
        return f"No major festivals found for {month}/{year}"
    
    month_names = ["", "January", "February", "March", "April", "May", "June",
                   "July", "August", "September", "October", "November", "December"]
    
    result = f"\n📅 **Festivals in {month_names[month]} {year}**:\n"
    
    for festival in festivals:
        date_str = festival["date"].strftime("%B %d, %Y")
        result += f"- **{festival['name']}** ({date_str}): {festival['description']}\n"
    
    return result


# Example usage and testing
if __name__ == "__main__":
    print("=== Sri Lanka Festivals 2026 ===\n")
    
    # Test: Get festivals in May
    print("Festivals in May 2026:")
    may_festivals = get_festivals_in_month(2026, 5)
    for f in may_festivals:
        print(f"  - {f['name']}: {f['date'].strftime('%B %d, %Y')}")
    
    print("\n" + "="*50 + "\n")
    
    # Test: Get festivals in June
    print("Festivals in June 2026:")
    june_festivals = get_festivals_in_month(2026, 6)
    for f in june_festivals:
        print(f"  - {f['name']}: {f['date'].strftime('%B %d, %Y')}")
    
    print("\n" + "="*50 + "\n")
    
    # Test: Validate Poson Poya date
    print("Validation Tests:")
    
    # Correct date
    result1 = validate_festival_date("Poson Full Moon Poya Day", date(2026, 6, 9))
    print(f"✓ Poson on June 9: {result1['message']}")
    
    # Incorrect date (what AI said)
    result2 = validate_festival_date("Poson Full Moon Poya Day", date(2026, 6, 29))
    print(f"✗ Poson on June 29: {result2['message']}")
    
    print("\n" + "="*50 + "\n")
    
    # Test: Get date range including Vesak
    print("Date range recommendations for Vesak Festival (3-day trip):")
    vesak_range = get_date_range_with_festival("Vesak Full Moon Poya Day", 3)
    if vesak_range:
        print(f"Festival date: {vesak_range['festival_date'].strftime('%B %d, %Y')}")
        for i, option in enumerate(vesak_range['options'], 1):
            print(f"  Option {i}: {option['start'].strftime('%b %d')} - {option['end'].strftime('%b %d')} ({option['position']})")
