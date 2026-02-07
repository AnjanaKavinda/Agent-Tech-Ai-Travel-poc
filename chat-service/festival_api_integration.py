"""
Festival and Holiday Calendar Integration
Uses external APIs and lunar calendar calculations for accurate dates
"""
from datetime import date, timedelta
from typing import List, Dict, Optional
import requests
from functools import lru_cache
import logging
import os

logger = logging.getLogger(__name__)

# ============================================================================
# OPTION 1: Use Calendarific API (Free tier available)
# https://calendarific.com/
# Provides accurate holiday data for 200+ countries
# ============================================================================

CALENDARIFIC_API_KEY = os.getenv("CALENDARIFIC_API_KEY", "")  # Read from environment
CALENDARIFIC_BASE_URL = "https://calendarific.com/api/v2"


@lru_cache(maxsize=100)
def get_holidays_from_calendarific(country: str, year: int) -> List[Dict]:
    """
    Fetch holidays from Calendarific API
    
    Args:
        country: Country code (e.g., 'LK' for Sri Lanka)
        year: Year
    
    Returns:
        List of holidays with accurate dates
    """
    try:
        params = {
            'api_key': CALENDARIFIC_API_KEY,
            'country': country,
            'year': year
        }
        response = requests.get(f"{CALENDARIFIC_BASE_URL}/holidays", params=params, timeout=5)
        response.raise_for_status()
        
        data = response.json()
        holidays = data.get('response', {}).get('holidays', [])
        
        return holidays
    except Exception as e:
        logger.error(f"Failed to fetch holidays from Calendarific: {e}")
        return []


def get_festivals_in_month_from_api(country: str, year: int, month: int) -> List[Dict]:
    """
    Get festivals in a specific month from Calendarific API
    
    Args:
        country: Country code (e.g., 'LK')
        year: Year
        month: Month (1-12)
    
    Returns:
        List of festivals
    """
    all_holidays = get_holidays_from_calendarific(country, year)
    
    festivals_in_month = []
    for holiday in all_holidays:
        holiday_date = holiday.get('date', {}).get('iso')
        if holiday_date:
            # Handle ISO format with timezone (e.g., '2026-03-20T20:16:00+05:30')
            # Extract just the date part
            if 'T' in holiday_date:
                holiday_date = holiday_date.split('T')[0]
            
            hol_date = date.fromisoformat(holiday_date)
            if hol_date.month == month:
                festivals_in_month.append({
                    'name': holiday.get('name'),
                    'date': hol_date,
                    'description': holiday.get('description', ''),
                    'type': holiday.get('type', []),
                    'primary_type': holiday.get('primary_type', '')
                })
    
    return sorted(festivals_in_month, key=lambda x: x['date'])


# ============================================================================
# OPTION 2: Use Abstract API (Alternative)
# https://www.abstractapi.com/holidays-api
# ============================================================================

ABSTRACT_API_KEY = os.getenv("ABSTRACT_API_KEY", "")  # Read from environment
ABSTRACT_BASE_URL = "https://holidays.abstractapi.com/v1"


@lru_cache(maxsize=100)
def get_holidays_from_abstract_api(country: str, year: int, month: int) -> List[Dict]:
    """
    Fetch holidays from Abstract API
    
    Args:
        country: Country code (e.g., 'LK')
        year: Year
        month: Month (1-12)
    
    Returns:
        List of holidays
    """
    try:
        params = {
            'api_key': ABSTRACT_API_KEY,
            'country': country,
            'year': year,
            'month': month
        }
        response = requests.get(ABSTRACT_BASE_URL, params=params, timeout=5)
        response.raise_for_status()
        
        holidays = response.json()
        
        formatted_holidays = []
        for holiday in holidays:
            formatted_holidays.append({
                'name': holiday.get('name'),
                'date': date.fromisoformat(holiday.get('date')),
                'description': holiday.get('description', ''),
                'type': holiday.get('type', ''),
                'country': holiday.get('country', '')
            })
        
        return formatted_holidays
    except Exception as e:
        logger.error(f"Failed to fetch holidays from Abstract API: {e}")
        return []


# ============================================================================
# OPTION 3: Lunar Calendar Calculation (For Buddhist/Hindu festivals)
# Uses ephem library for accurate moon phase calculations
# ============================================================================

try:
    import ephem
    EPHEM_AVAILABLE = True
except ImportError:
    EPHEM_AVAILABLE = False
    logger.warning("ephem library not available. Lunar calendar calculations disabled.")


def calculate_full_moon_dates(year: int) -> List[date]:
    """
    Calculate all full moon dates for a given year
    Used for Buddhist Poya days
    
    Args:
        year: Year
    
    Returns:
        List of full moon dates
    """
    if not EPHEM_AVAILABLE:
        logger.error("ephem library required for lunar calculations")
        return []
    
    full_moons = []
    start_date = ephem.Date(f'{year}/1/1')
    end_date = ephem.Date(f'{year}/12/31')
    
    current_date = ephem.next_full_moon(start_date)
    
    while current_date < end_date:
        # Convert ephem date to Python date
        full_moon_datetime = ephem.Date(current_date).datetime()
        full_moons.append(date(full_moon_datetime.year, 
                               full_moon_datetime.month, 
                               full_moon_datetime.day))
        current_date = ephem.next_full_moon(current_date)
    
    return full_moons


def get_poya_days(year: int) -> Dict[str, date]:
    """
    Get all Poya days (full moon Buddhist holidays) for Sri Lanka
    
    Args:
        year: Year
    
    Returns:
        Dictionary mapping Poya day names to dates
    """
    full_moons = calculate_full_moon_dates(year)
    
    poya_names = [
        "Duruthu Full Moon Poya Day",
        "Navam Full Moon Poya Day",
        "Madin Full Moon Poya Day",
        "Bak Full Moon Poya Day",
        "Vesak Full Moon Poya Day",
        "Poson Full Moon Poya Day",
        "Esala Full Moon Poya Day",
        "Nikini Full Moon Poya Day",
        "Binara Full Moon Poya Day",
        "Vap Full Moon Poya Day",
        "Il Full Moon Poya Day",
        "Unduvap Full Moon Poya Day"
    ]
    
    poya_days = {}
    for i, poya_name in enumerate(poya_names):
        if i < len(full_moons):
            poya_days[poya_name] = full_moons[i]
    
    return poya_days


# ============================================================================
# OPTION 4: Google Calendar API Integration
# Use public holiday calendars published by governments
# ============================================================================

def get_holidays_from_google_calendar(calendar_id: str, year: int, month: int) -> List[Dict]:
    """
    Fetch holidays from Google Calendar API
    
    Args:
        calendar_id: Google Calendar ID (e.g., 'en.lk#holiday@group.v.calendar.google.com')
        year: Year
        month: Month
    
    Returns:
        List of holidays
    """
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        
        # Requires Google Calendar API credentials
        # See: https://developers.google.com/calendar/api/quickstart/python
        
        SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']
        credentials = service_account.Credentials.from_service_account_file(
            'path/to/service-account-key.json', scopes=SCOPES
        )
        
        service = build('calendar', 'v3', credentials=credentials)
        
        # Get events for the specified month
        time_min = f'{year}-{month:02d}-01T00:00:00Z'
        if month == 12:
            time_max = f'{year+1}-01-01T00:00:00Z'
        else:
            time_max = f'{year}-{month+1:02d}-01T00:00:00Z'
        
        events_result = service.events().list(
            calendarId=calendar_id,
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        holidays = []
        for event in events:
            start = event['start'].get('dateTime', event['start'].get('date'))
            holidays.append({
                'name': event.get('summary'),
                'date': date.fromisoformat(start.split('T')[0]),
                'description': event.get('description', '')
            })
        
        return holidays
    
    except Exception as e:
        logger.error(f"Failed to fetch from Google Calendar: {e}")
        return []


# ============================================================================
# UNIFIED INTERFACE
# ============================================================================

class FestivalCalendarService:
    """
    Unified service for fetching festival/holiday data from multiple sources
    """
    
    def __init__(self, api_provider: str = 'calendarific'):
        """
        Initialize the service
        
        Args:
            api_provider: 'calendarific', 'abstract', 'google', or 'lunar'
        """
        self.api_provider = api_provider
    
    def get_festivals_in_month(self, country: str, year: int, month: int) -> List[Dict]:
        """
        Get festivals for a specific month from the configured provider
        
        Args:
            country: Country code (e.g., 'LK' for Sri Lanka)
            year: Year
            month: Month (1-12)
        
        Returns:
            List of festivals with accurate dates
        """
        try:
            if self.api_provider == 'calendarific':
                return get_festivals_in_month_from_api(country, year, month)
            elif self.api_provider == 'abstract':
                return get_holidays_from_abstract_api(country, year, month)
            elif self.api_provider == 'lunar':
                # For Buddhist Poya days
                poya_days = get_poya_days(year)
                festivals = []
                for name, poya_date in poya_days.items():
                    if poya_date.month == month:
                        festivals.append({
                            'name': name,
                            'date': poya_date,
                            'description': 'Buddhist full moon holiday',
                            'type': 'Poya Day'
                        })
                return festivals
            else:
                logger.error(f"Unknown API provider: {self.api_provider}")
                return []
        except Exception as e:
            logger.error(f"Failed to fetch festivals: {e}")
            return []
    
    def format_for_ai_prompt(self, festivals: List[Dict]) -> str:
        """
        Format festivals in a way that can be injected into AI prompts
        
        Args:
            festivals: List of festival dictionaries
        
        Returns:
            Formatted string for AI consumption
        """
        if not festivals:
            return "No major festivals found for this period."
        
        result = "\n📅 **Verified Festival Dates**:\n"
        for festival in festivals:
            date_str = festival['date'].strftime("%B %d, %Y")
            result += f"- **{festival['name']}** ({date_str}): {festival.get('description', 'Public holiday')}\n"
        
        return result


# ============================================================================
# FALLBACK: Minimal Essential Dates (If APIs unavailable)
# ============================================================================

# Only store absolutely essential fixed-date holidays as fallback
ESSENTIAL_FIXED_HOLIDAYS = {
    "New Year's Day": (1, 1),
    "May Day": (5, 1),
    "Christmas Day": (12, 25),
}


def get_essential_holidays(year: int, month: int) -> List[Dict]:
    """
    Fallback function for essential fixed-date holidays
    """
    holidays = []
    for name, (hol_month, hol_day) in ESSENTIAL_FIXED_HOLIDAYS.items():
        if hol_month == month:
            holidays.append({
                'name': name,
                'date': date(year, hol_month, hol_day),
                'description': 'Public holiday',
                'source': 'fallback'
            })
    return holidays


# ============================================================================
# INSTALLATION INSTRUCTIONS
# ============================================================================

"""
SETUP INSTRUCTIONS:

Option 1 - Calendarific (Recommended for production):
1. Sign up at https://calendarific.com/
2. Get free API key (1000 requests/month)
3. Set CALENDARIFIC_API_KEY in environment variables
4. pip install requests

Option 2 - Abstract API:
1. Sign up at https://www.abstractapi.com/
2. Get API key
3. Set ABSTRACT_API_KEY in environment variables

Option 3 - Lunar Calendar (For Poya days):
1. pip install ephem
2. Calculates moon phases accurately

Option 4 - Google Calendar API:
1. Enable Google Calendar API in Google Cloud Console
2. Create service account and download credentials
3. pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client

Dockerfile addition:
RUN pip install requests ephem google-auth google-auth-oauthlib google-api-python-client
"""
