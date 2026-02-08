"""
Phase 2: Conversation Highlights Extraction

Extracts key facts from conversation history to provide context awareness.
Remembers important details like dates, budgets, preferences, and locations.
"""

import re
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def extract_dates_mentioned(message: str) -> List[str]:
    """Extract date references from message"""
    dates = []
    message_lower = message.lower()
    
    # Month patterns
    months = ['january', 'february', 'march', 'april', 'may', 'june',
              'july', 'august', 'september', 'october', 'november', 'december']
    
    for month in months:
        if month in message_lower:
            dates.append(month.capitalize())
    
    # Specific date patterns (e.g., "July 29", "29th July", "July 2026")
    date_patterns = [
        r'\b([A-Z][a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?\b',  # July 29
        r'\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Z][a-z]+)\b',  # 29th July
        r'\b([A-Z][a-z]+)\s+\d{1,2},?\s+(\d{4})\b',        # July 29, 2026
    ]
    
    for pattern in date_patterns:
        matches = re.finditer(pattern, message, re.IGNORECASE)
        for match in matches:
            dates.append(match.group(0))
    
    return dates


def extract_budget_mentioned(message: str) -> Optional[str]:
    """Extract budget information from message"""
    # Pattern: $1000, USD 1000, 1000 dollars, etc.
    budget_patterns = [
        r'\$\s*(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)',  # $1,000 or $1000.00
        r'(?:USD|usd)\s*(\d{1,3}(?:,\d{3})*)',      # USD 1000
        r'(\d{1,3}(?:,\d{3})*)\s*(?:dollars?|USD)',  # 1000 dollars
        r'budget\s+(?:is|of|around)?\s*\$?\s*(\d{1,3}(?:,\d{3})*)',  # budget is $1000
    ]
    
    for pattern in budget_patterns:
        match = re.search(pattern, message, re.IGNORECASE)
        if match:
            amount = match.group(1).replace(',', '')
            return f"${amount}"
    
    return None


def extract_locations_mentioned(message: str) -> List[str]:
    """Extract location/place names mentioned"""
    locations = []
    message_lower = message.lower()
    
    # Common Sri Lankan locations
    sri_lanka_places = [
        'colombo', 'kandy', 'galle', 'ella', 'sigiriya', 'anuradhapura',
        'polonnaruwa', 'nuwara eliya', 'bentota', 'mirissa', 'unawatuna',
        'yala', 'wilpattu', 'arugam bay', 'trincomalee', 'jaffna',
        'dambulla', 'negombo', 'hikkaduwa', 'tangalle', 'udawalawe'
    ]
    
    for place in sri_lanka_places:
        if place in message_lower:
            locations.append(place.title())
    
    # General location keywords
    if 'beach' in message_lower:
        locations.append('beach areas')
    if 'mountain' in message_lower or 'hill country' in message_lower:
        locations.append('hill country')
    if 'national park' in message_lower:
        locations.append('national parks')
    
    return locations


def extract_activities_mentioned(message: str) -> List[str]:
    """Extract activities/experiences mentioned"""
    activities = []
    message_lower = message.lower()
    
    activity_keywords = {
        'safari': ['safari', 'game drive'],
        'hiking': ['hiking', 'trekking', 'climbing', 'trek'],
        'surfing': ['surfing', 'surf'],
        'diving': ['diving', 'snorkeling', 'snorkel'],
        'temple visit': ['temple', 'religious site', 'buddhist'],
        'wildlife watching': ['wildlife', 'elephant', 'leopard', 'bird watching'],
        'beach relaxation': ['beach', 'relax', 'swimming'],
        'cultural tour': ['cultural', 'heritage', 'history', 'historical'],
        'food tour': ['food tour', 'cooking class', 'cuisine tasting'],
        'spa/wellness': ['spa', 'massage', 'wellness', 'yoga'],
    }
    
    for activity, keywords in activity_keywords.items():
        if any(kw in message_lower for kw in keywords):
            activities.append(activity)
    
    return list(set(activities))  # Remove duplicates


def extract_group_info(message: str) -> Optional[Dict]:
    """Extract traveler group information"""
    message_lower = message.lower()
    info = {}
    
    # Solo traveler
    if any(word in message_lower for word in ['solo', 'alone', 'by myself', 'just me']):
        info['type'] = 'Solo traveler'
        info['count'] = 1
    
    # Couple
    elif any(word in message_lower for word in ['couple', 'my partner', 'my wife', 'my husband', 'two of us']):
        info['type'] = 'Couple'
        info['count'] = 2
    
    # Family
    elif any(word in message_lower for word in ['family', 'kids', 'children']):
        info['type'] = 'Family'
        # Try to extract number
        num_match = re.search(r'(\d+)\s+(?:people|persons|travelers)', message_lower)
        if num_match:
            info['count'] = int(num_match.group(1))
    
    # Group
    elif any(word in message_lower for word in ['group', 'friends']):
        info['type'] = 'Group'
        num_match = re.search(r'(\d+)\s+(?:people|persons|friends)', message_lower)
        if num_match:
            info['count'] = int(num_match.group(1))
    
    return info if info else None


def extract_preferences(message: str) -> List[str]:
    """Extract travel preferences and constraints"""
    prefs = []
    message_lower = message.lower()
    
    # Pace preferences
    if 'relaxed' in message_lower or 'slow' in message_lower:
        prefs.append('Prefers relaxed pace')
    elif 'fast' in message_lower or 'packed' in message_lower or 'intensive' in message_lower:
        prefs.append('Prefers fast-paced itinerary')
    
    # Accommodation preferences
    if 'luxury' in message_lower or 'high-end' in message_lower:
        prefs.append('Prefers luxury accommodations')
    elif 'budget' in message_lower and 'accommodation' in message_lower:
        prefs.append('Budget-conscious on accommodations')
    
    # Dietary preferences
    if 'vegetarian' in message_lower:
        prefs.append('Vegetarian')
    elif 'vegan' in message_lower:
        prefs.append('Vegan')
    
    # Accessibility
    if 'accessible' in message_lower or 'wheelchair' in message_lower or 'mobility' in message_lower:
        prefs.append('Requires accessibility accommodations')
    
    # Avoid crowds
    if 'quiet' in message_lower or 'peaceful' in message_lower or 'less crowded' in message_lower:
        prefs.append('Prefers quieter, less touristy spots')
    
    return prefs


def extract_key_facts(message: str, role: str = 'user') -> Dict:
    """Extract all key facts from a single message"""
    facts = {
        'dates': extract_dates_mentioned(message),
        'budget': extract_budget_mentioned(message),
        'locations': extract_locations_mentioned(message),
        'activities': extract_activities_mentioned(message),
        'group_info': extract_group_info(message),
        'preferences': extract_preferences(message),
    }
    
    # Remove empty values
    return {k: v for k, v in facts.items() if v}


def extract_conversation_highlights(
    messages: List[Dict],
    max_messages: int = 10,
    user_role: str = 'user'
) -> Dict:
    """
    Extract key highlights from recent conversation history
    
    Args:
        messages: List of message dicts with 'role' and 'content' keys
        max_messages: Maximum number of recent messages to analyze
        user_role: Role identifier for user messages (default: 'user')
    
    Returns:
        Dict with aggregated highlights: dates, budgets, locations, activities, etc.
    """
    # Take last N messages
    recent_messages = messages[-max_messages:] if len(messages) > max_messages else messages
    
    highlights = {
        'dates': [],
        'budget': None,
        'locations': [],
        'activities': [],
        'group_info': None,
        'preferences': [],
    }
    
    # Extract from each user message
    for msg in recent_messages:
        if msg.get('role') == user_role:
            content = msg.get('content', '')
            if not content:
                continue
            
            facts = extract_key_facts(content)
            
            # Aggregate dates
            if 'dates' in facts:
                highlights['dates'].extend(facts['dates'])
            
            # Budget (take most recent)
            if 'budget' in facts:
                highlights['budget'] = facts['budget']
            
            # Aggregate locations
            if 'locations' in facts:
                highlights['locations'].extend(facts['locations'])
            
            # Aggregate activities
            if 'activities' in facts:
                highlights['activities'].extend(facts['activities'])
            
            # Group info (take most recent)
            if 'group_info' in facts:
                highlights['group_info'] = facts['group_info']
            
            # Aggregate preferences
            if 'preferences' in facts:
                highlights['preferences'].extend(facts['preferences'])
    
    # Remove duplicates
    highlights['dates'] = list(set(highlights['dates']))
    highlights['locations'] = list(set(highlights['locations']))
    highlights['activities'] = list(set(highlights['activities']))
    highlights['preferences'] = list(set(highlights['preferences']))
    
    # Remove empty values
    return {k: v for k, v in highlights.items() if v}


def format_highlights_for_prompt(highlights: Dict) -> str:
    """
    Format extracted highlights into a human-readable context block
    
    Returns:
        Formatted string to inject into AI prompt
    """
    if not highlights:
        return ""
    
    lines = ["📝 **Previous Discussion Highlights:**"]
    
    if highlights.get('dates'):
        dates_str = ', '.join(highlights['dates'])
        lines.append(f"   • **Dates Mentioned:** {dates_str}")
    
    if highlights.get('budget'):
        lines.append(f"   • **Budget:** {highlights['budget']}")
    
    if highlights.get('group_info'):
        info = highlights['group_info']
        group_str = info['type']
        if 'count' in info:
            group_str += f" ({info['count']} travelers)"
        lines.append(f"   • **Travelers:** {group_str}")
    
    if highlights.get('locations'):
        locations_str = ', '.join(highlights['locations'][:5])  # Limit to 5
        if len(highlights['locations']) > 5:
            locations_str += f" (+{len(highlights['locations']) - 5} more)"
        lines.append(f"   • **Locations Discussed:** {locations_str}")
    
    if highlights.get('activities'):
        activities_str = ', '.join(highlights['activities'][:5])
        if len(highlights['activities']) > 5:
            activities_str += f" (+{len(highlights['activities']) - 5} more)"
        lines.append(f"   • **Activities of Interest:** {activities_str}")
    
    if highlights.get('preferences'):
        prefs_str = ', '.join(highlights['preferences'][:3])
        if len(highlights['preferences']) > 3:
            prefs_str += f" (+{len(highlights['preferences']) - 3} more)"
        lines.append(f"   • **Preferences:** {prefs_str}")
    
    return '\n'.join(lines)


def get_conversation_context(
    messages: List[Dict],
    max_messages: int = 10
) -> Tuple[Dict, str]:
    """
    Main function: Extract highlights and format for prompt injection
    
    Args:
        messages: Conversation history
        max_messages: Number of recent messages to analyze
    
    Returns:
        Tuple of (highlights_dict, formatted_string)
    """
    highlights = extract_conversation_highlights(messages, max_messages)
    formatted = format_highlights_for_prompt(highlights)
    
    if formatted:
        logger.info(f"📝 Extracted conversation highlights: {len(highlights)} categories")
    
    return highlights, formatted
