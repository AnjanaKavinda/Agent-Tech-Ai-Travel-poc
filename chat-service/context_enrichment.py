# chat-service/context_enrichment.py
"""
Context Enrichment Module - Phase 1 Enhancements

Provides intelligent context awareness for chat service:
1. Auto-interest detection from user messages
2. Interest-based prompt enrichment  
3. Festival detection with auto-learning

This module separates context logic from the main orchestration flow.
"""

import logging
from typing import List, Dict, Optional, Tuple

logger = logging.getLogger("chat-service.context_enrichment")

# Interest keyword mappings
INTEREST_KEYWORDS = {
    'nature': ['nature', 'wildlife', 'national park', 'safari', 'bird watching', 'scenery', 'scenic', 'park'],
    'culture': ['culture', 'temple', 'heritage', 'history', 'historical', 'traditional', 'monument', 'ancient'],
    'beaches': ['beach', 'coast', 'ocean', 'sea', 'swimming', 'snorkeling', 'diving', 'surf', 'shore'],
    'adventure': ['hiking', 'trekking', 'climbing', 'mountain', 'trek', 'climb', 'adventure', 'outdoor'],
    'food': ['food', 'cuisine', 'restaurant', 'dining', 'eat', 'culinary', 'cooking class', 'gastronomy'],
    'relaxation': ['relax', 'peaceful', 'calm', 'quiet', 'spa', 'wellness', 'yoga', 'meditation', 'zen'],
    'festivals': ['festival', 'event', 'celebration', 'perahera', 'poya', 'vesak', 'poson', 'ceremony'],
}

# Festival-to-month mappings
FESTIVAL_MONTH_MAPPING = {
    'esala perahera': 7, 'esala poya': 7, 'perahera': 7,
    'vesak': 5, 'vesak poya': 5,
    'poson': 6, 'poson poya': 6,
    'kandy festival': 7, 'kandy': 7,
    'nallur': 8, 'nallur festival': 8,
    'deepavali': 11, 'diwali': 11,
}


def detect_interests(message: str, existing_interests: List[str]) -> List[str]:
    """
    Auto-detect user interests from message text.
    
    Args:
        message: User message to analyze
        existing_interests: Already detected interests
        
    Returns:
        List of newly detected interests
    """
    message_lower = message.lower()
    detected = []
    
    for interest, keywords in INTEREST_KEYWORDS.items():
        if interest not in existing_interests:
            if any(keyword in message_lower for keyword in keywords):
                detected.append(interest)
    
    if detected:
        logger.info(f"✨ Auto-detected interests: {detected}")
    
    return detected


def detect_festival_month(message: str) -> Optional[Tuple[int, str]]:
    """
    Detect festival keywords and return corresponding month.
    
    Args:
        message: User message
        
    Returns:
        Tuple of (month_number, festival_keyword) or None
    """
    message_lower = message.lower()
    
    for festival_keyword, month_num in FESTIVAL_MONTH_MAPPING.items():
        if festival_keyword in message_lower:
            logger.info(f"🎉 Detected festival '{festival_keyword}' → Month {month_num}")
            return (month_num, festival_keyword)
    
    return None


def build_interest_guidance(interests: List[str]) -> List[str]:
    """
    Build AI guidance based on user interests.
    
    Args:
        interests: List of user interests
        
    Returns:
        List of guidance strings for AI prompt
    """
    guidance = []
    interests_lower = [i.lower() for i in interests]
    
    if 'nature' in interests_lower or 'wildlife' in interests_lower:
        guidance.append("🌿 **Nature Focus**: Prioritize national parks, wildlife, scenic viewpoints")
    if 'culture' in interests_lower or 'history' in interests_lower:
        guidance.append("🏛️ **Cultural Focus**: Emphasize temples, heritage sites, traditions")
    if 'adventure' in interests_lower:
        guidance.append("🥾 **Adventure Focus**: Suggest hiking, trekking, outdoor exploration")
    if 'food' in interests_lower:
        guidance.append("🍽️ **Food Focus**: Highlight local cuisine, unique dining")
    if 'beaches' in interests_lower or 'beach' in interests_lower:
        guidance.append("🏖️ **Beach Focus**: Coastal areas, water activities")
    if 'relaxation' in interests_lower:
        guidance.append("🧘 **Relaxation Focus**: Spa, wellness, peaceful locations")
    if 'festivals' in interests_lower:
        guidance.append("🎉 **Festival Focus**: Cultural festivals, traditional events")
    
    return guidance


def enrich_message_with_context(
    message: str,
    trip_context,
    festival_context: Optional[str] = None
) -> Tuple[str, int]:
    """
    Enrich user message with comprehensive context.
    
    This is the main entry point for Phase 1 context enrichment.
    
    Args:
        message: Original user message
        trip_context: ComprehensiveTripContext object
        festival_context: Optional pre-formatted festival data
        
    Returns:
        Tuple of (enriched_message, num_context_blocks)
    """
    context_blocks = []
    
    # Add festival context if provided
    if festival_context:
        context_blocks.append(festival_context)
    
    # Add user interests
    if trip_context and trip_context.interests and len(trip_context.interests) > 0:
        interests_text = ", ".join(trip_context.interests[:5])  # Top 5
        context_blocks.append(f"✨ **User Interests**: {interests_text}")
        
        # Add interest-based guidance
        guidance = build_interest_guidance(trip_context.interests)
        if guidance:
            context_blocks.append("\n**📊 Recommendation Priorities**:\n" + "\n".join(guidance))
            logger.info(f"📊 Added {len(guidance)} interest-based guidance blocks")
    
    # Assemble enriched message
    if context_blocks:
        enriched = f"{message}\n\n" + "\n\n".join(context_blocks)
        logger.info(f"✅ Enhanced message with {len(context_blocks)} context blocks")
        return enriched, len(context_blocks)
    else:
        logger.info("ℹ️ No additional context to inject")
        return message, 0
