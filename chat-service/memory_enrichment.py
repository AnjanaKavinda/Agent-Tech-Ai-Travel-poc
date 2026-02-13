"""
Memory Enrichment Module - Phase 3
Extracts actionable insights from semantic memory search results for cross-thread context awareness.
"""

from typing import List, Dict, Set
import re
import logging

logger = logging.getLogger(__name__)

# Patterns for extraction
DESTINATION_PATTERNS = [
    "sri lanka", "japan", "bali", "thailand", "maldives", "singapore", "malaysia",
    "vietnam", "cambodia", "india", "nepal", "bhutan", "myanmar", "philippines",
    "indonesia", "south korea", "china", "taiwan", "hong kong", "dubai", "turkey"
]

INTEREST_PATTERNS = {
    "hiking": ["hiking", "trekking", "trails", "mountains"],
    "culture": ["culture", "cultural", "temples", "monuments", "heritage", "history"],
    "beaches": ["beach", "beaches", "ocean", "seaside", "coastal"],
    "adventure": ["adventure", "adventurous", "adrenaline", "extreme"],
    "nature": ["nature", "wildlife", "safari", "national park", "rainforest"],
    "food": ["food", "cuisine", "culinary", "restaurants", "dining"],
    "shopping": ["shopping", "markets", "souvenirs"],
    "photography": ["photography", "photos", "pictures", "instagram"],
    "relaxation": ["relaxation", "spa", "wellness", "peaceful", "quiet"],
    "nightlife": ["nightlife", "bars", "clubs", "party"],
}

PACE_PATTERNS = {
    "relaxed": ["relaxed", "slow pace", "no rush", "leisurely", "easy-going"],
    "moderate": ["moderate", "balanced", "comfortable pace"],
    "active": ["adventurous", "fast pace", "active", "busy", "packed schedule"],
}

DIETARY_PATTERNS = {
    "vegetarian": ["vegetarian", "veg only", "no meat"],
    "vegan": ["vegan", "plant-based"],
    "no spicy": ["no spicy", "mild food", "not spicy", "avoid spicy"],
    "halal": ["halal"],
    "kosher": ["kosher"],
}

ACCOMMODATION_PATTERNS = {
    "boutique": ["boutique", "unique", "character", "charming"],
    "luxury": ["luxury", "5-star", "high-end", "premium", "upscale"],
    "budget": ["budget", "affordable", "cheap", "low-cost", "backpacker"],
    "eco-friendly": ["eco", "sustainable", "green", "environmental"],
    "resorts": ["resort", "all-inclusive"],
}


def extract_user_preferences(memory_results: List[Dict]) -> Dict[str, List[str]]:
    """
    Extract user preferences from past conversations using semantic memory results.
    
    Args:
        memory_results: List of memory search results from memory service
        
    Returns:
        Dictionary with extracted preferences:
        {
            "destinations": ["Sri Lanka", "Japan"],
            "interests": ["hiking", "culture", "beaches"],
            "pace": ["relaxed"],
            "dietary": ["vegetarian"],
            "accommodation": ["boutique hotels"],
            "budget_range": ["mid-range"],
        }
    """
    preferences = {
        "destinations": set(),
        "interests": set(),
        "pace": set(),
        "dietary": set(),
        "accommodation": set(),
        "budget_range": set(),
    }
    
    if not memory_results:
        return {k: list(v) for k, v in preferences.items()}
    
    for mem in memory_results:
        text = mem.get("text", "").lower()
        if not text:
            continue
        
        # Extract destinations
        for dest in DESTINATION_PATTERNS:
            if dest in text:
                preferences["destinations"].add(dest.title())
        
        # Extract interests
        for interest_name, patterns in INTEREST_PATTERNS.items():
            if any(pattern in text for pattern in patterns):
                preferences["interests"].add(interest_name)
        
        # Extract pace preferences
        for pace_name, patterns in PACE_PATTERNS.items():
            if any(pattern in text for pattern in patterns):
                preferences["pace"].add(pace_name)
        
        # Extract dietary preferences
        for dietary_name, patterns in DIETARY_PATTERNS.items():
            if any(pattern in text for pattern in patterns):
                preferences["dietary"].add(dietary_name)
        
        # Extract accommodation preferences
        for acc_name, patterns in ACCOMMODATION_PATTERNS.items():
            if any(pattern in text for pattern in patterns):
                preferences["accommodation"].add(acc_name)
        
        # Extract budget mentions
        budget_match = re.search(r'\$(\d{3,5})', text)
        if budget_match:
            amount = int(budget_match.group(1))
            if amount < 1000:
                preferences["budget_range"].add("budget-friendly")
            elif amount < 2500:
                preferences["budget_range"].add("mid-range")
            else:
                preferences["budget_range"].add("luxury")
    
    # Convert sets to lists and limit
    result = {}
    for key, value_set in preferences.items():
        result[key] = list(value_set)[:5]  # Limit to 5 items per category
    
    return result


def generate_memory_summary(preferences: Dict[str, List[str]], memory_results: List[Dict]) -> str:
    """
    Generate human-readable summary of user's past preferences for AI prompt injection.
    
    Args:
        preferences: Extracted preferences from extract_user_preferences()
        memory_results: Raw memory results for additional context
        
    Returns:
        Formatted string to inject into AI prompt
    """
    if not any(preferences.values()):
        return ""
    
    summary_parts = []
    
    if preferences["destinations"]:
        dests = preferences["destinations"][:3]
        summary_parts.append(f"**Past Trips:** {', '.join(dests)}")
    
    if preferences["interests"]:
        interests = preferences["interests"][:5]
        summary_parts.append(f"**Known Interests:** {', '.join(interests)}")
    
    if preferences["pace"]:
        summary_parts.append(f"**Preferred Pace:** {', '.join(preferences['pace'])}")
    
    if preferences["dietary"]:
        summary_parts.append(f"**Dietary Preferences:** {', '.join(preferences['dietary'])}")
    
    if preferences["accommodation"]:
        acc = preferences["accommodation"][:2]
        summary_parts.append(f"**Accommodation Style:** {', '.join(acc)}")
    
    if preferences["budget_range"]:
        summary_parts.append(f"**Typical Budget:** {', '.join(preferences['budget_range'])}")
    
    if summary_parts:
        header = "\n\n🧠 **Based on Your Previous Trips:**"
        formatted_parts = "\n".join([f"   • {part}" for part in summary_parts])
        return f"{header}\n{formatted_parts}"
    
    return ""


def format_memory_for_prompt(memory_context_text: str, memory_results: List[Dict]) -> str:
    """
    Format semantic memory search results for AI prompt injection.
    Combines raw memory context with extracted insights.
    
    Args:
        memory_context_text: Pre-formatted memory context from main.py
        memory_results: Raw memory search results
        
    Returns:
        Formatted string combining memory context and extracted insights
    """
    if not memory_context_text and not memory_results:
        return ""
    
    # Extract user preferences from memories
    preferences = extract_user_preferences(memory_results)
    
    # Generate insights summary
    insights_summary = generate_memory_summary(preferences, memory_results)
    
    # Combine raw memory context with insights
    formatted = ""
    
    if insights_summary:
        formatted = insights_summary
    
    # Add detailed memory context if available and relevant
    if memory_context_text and len(memory_results) > 0:
        # Add top 3 most relevant memories
        formatted += f"\n\n📚 **Relevant Past Conversations:**"
        for i, mem in enumerate(memory_results[:3], 1):
            text = mem.get("text", "").strip()
            score = mem.get("score", 0)
            if text:
                # Truncate long texts
                if len(text) > 200:
                    text = text[:200] + "..."
                formatted += f"\n   {i}. (relevance: {score:.2f}) {text}"
    
    return formatted


def should_inject_memory(memory_results: List[Dict], min_relevance: float = 0.7) -> bool:
    """
    Determine if memory context should be injected based on relevance scores.
    
    Args:
        memory_results: Raw memory search results
        min_relevance: Minimum relevance score threshold (0-1)
        
    Returns:
        True if at least one memory meets the relevance threshold
    """
    if not memory_results:
        return False
    
    # Check if any result meets minimum relevance
    for mem in memory_results:
        score = mem.get("score", 0)
        if isinstance(score, (int, float)) and score >= min_relevance:
            return True
    
    return False


def extract_key_insights(memory_results: List[Dict]) -> Dict[str, any]:
    """
    Extract key actionable insights from memories for logging/debugging.
    
    Returns:
        {
            "total_memories": 5,
            "high_relevance_count": 3,
            "destinations_found": ["Sri Lanka", "Japan"],
            "interests_found": ["hiking", "culture"],
            "avg_relevance": 0.85
        }
    """
    if not memory_results:
        return {"total_memories": 0}
    
    preferences = extract_user_preferences(memory_results)
    
    scores = [mem.get("score", 0) for mem in memory_results if isinstance(mem.get("score"), (int, float))]
    avg_score = sum(scores) / len(scores) if scores else 0
    
    high_relevance = sum(1 for s in scores if s >= 0.7)
    
    return {
        "total_memories": len(memory_results),
        "high_relevance_count": high_relevance,
        "destinations_found": preferences.get("destinations", [])[:3],
        "interests_found": preferences.get("interests", [])[:5],
        "avg_relevance": round(avg_score, 3),
    }
