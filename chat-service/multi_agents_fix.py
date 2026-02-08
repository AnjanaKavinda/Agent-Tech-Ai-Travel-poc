# TEMPORARY FILE - Contains the fixed invoke_agent function
# This will be merged back into multi_agents.py

async def invoke_agent_FIXED(message, config_for_this_user, trip_context_summary=None):
    """
    Enhanced multi-agent orchestration with intelligent context awareness.
    
    PHASE 1 ENHANCEMENTS:
    - Auto-interest detection from user messages
    - Interest-aware context injection
    - Festival detection with auto-learning
    - Comprehensive prompt enrichment
    """
    from utility_funcs import generate_follow_up_queries
    
    user_id = config_for_this_user.get('user_id', 'unknown')
    thread_id = config_for_this_user.get('thread_id', 'unknown')
    
    logger.info(f"🎭 Multi-agent orchestration started")
    logger.debug(f"Config: user={user_id}, thread={thread_id}")
    logger.debug(f"Message: {message[:100]}...")
    
    # 🎯 PHASE 1: ENHANCED CONTEXT INJECTION & AUTO-INTEREST DETECTION
    enhanced_message = message
    context_blocks = []
    
    # Get trip_context from config (passed from main.py)
    trip_context = config_for_this_user.get('trip_context')
    message_lower = message.lower()
    month_names = ['january', 'february', 'march', 'april', 'may', 'june',
                  'july', 'august', 'september', 'october', 'november', 'december']
    
    # ==================
    # STEP 1: Auto-Interest Detection
    # ==================
    if trip_context:
        interest_keywords = {
            'nature': ['nature', 'wildlife', 'national park', 'safari', 'bird watching', 'scenery', 'scenic'],
            'culture': ['culture', 'temple', 'heritage', 'history', 'historical', 'traditional', 'monument'],
            'beaches': ['beach', 'coast', 'ocean', 'sea', 'swimming', 'snorkeling', 'diving', 'surf'],
            'adventure': ['hiking', 'trekking', 'climbing', 'mountain', 'trek', 'climb', 'adventure'],
            'food': ['food', 'cuisine', 'restaurant', 'dining', 'eat', 'culinary', 'cooking class'],
            'relaxation': ['relax', 'peaceful', 'calm', 'quiet', 'spa', 'wellness', 'yoga', 'meditation'],
            'festivals': ['festival', 'event', 'celebration', 'perahera', 'poya', 'vesak', 'poson'],
        }
        
        detected_interests = []
        for interest, keywords in interest_keywords.items():
            if any(keyword in message_lower for keyword in keywords):
                if interest not in trip_context.interests:
                    detected_interests.append(interest)
        
        if detected_interests:
            trip_context.interests.extend(detected_interests)
            logger.info(f"✨ Auto-detected interests: {detected_interests} → Total: {trip_context.interests}")
    
    # ==================
    # STEP 2: Festival Detection & Enrichment
    # ==================
    detected_month = None
    detected_year = CURRENT_YEAR
    
    if FESTIVAL_SERVICE_AVAILABLE:
        # Check for month names
        for i, month_name in enumerate(month_names, 1):
            if month_name in message_lower:
                detected_month = i
                break
        
        # Check for festival keywords
        festival_month_mapping = {
            'esala perahera': 7, 'esala poya': 7, 'perahera': 7,
            'vesak': 5, 'poson': 6, 'kandy festival': 7,
            'nallur': 8, 'deepavali': 11,
        }
        
        if not detected_month:
            for festival_keyword, month_num in festival_month_mapping.items():
                if festival_keyword in message_lower:
                    detected_month = month_num
                    logger.info(f"🎉 Detected festival '{festival_keyword}' → {month_names[month_num-1].title()}")
                    
                    # Auto-add cultural interest
                    if trip_context and 'culture' not in trip_context.interests:
                        trip_context.interests.extend(['culture', 'festivals'])
                        logger.info(f"✨ Auto-added: culture, festivals")
                    break
        
        # Check trip context summary for month
        if not detected_month and trip_context_summary:
            for i, month_name in enumerate(month_names, 1):
                if month_name in trip_context_summary.lower():
                    detected_month = i
                    logger.info(f"📋 Month from context: {month_names[i-1].title()}")
                    break
        
        # Fetch festival data
        if detected_month:
            try:
                festivals = festival_service.get_festivals_in_month('LK', detected_year, detected_month)
                if festivals:
                    festival_context = festival_service.format_for_ai_prompt(festivals)
                    context_blocks.append(festival_context)
                    context_blocks.append(f"⚠️ CRITICAL: Use ONLY the verified dates above for {month_names[detected_month-1].title()} festivals.")
                    logger.info(f"✅ Added {len(festivals)} festivals for {month_names[detected_month-1].title()}")
            except Exception as e:
                logger.warning(f"❌ Festival fetch failed: {e}")
        else:
            logger.info("ℹ️ No month/festival detected")
    
    # ==================
    # STEP 3: Interests Context Enrichment
    # ==================
    if trip_context and trip_context.interests and len(trip_context.interests) > 0:
        interests_text = ", ".join(trip_context.interests[:5])
        context_blocks.append(f"✨ **User Interests**: {interests_text}")
        
        interest_guidance = []
        interests_lower = [i.lower() for i in trip_context.interests]
        
        if 'nature' in interests_lower or 'wildlife' in interests_lower:
            interest_guidance.append("🌿 **Nature Focus**: Prioritize national parks, wildlife, scenic viewpoints")
        if 'culture' in interests_lower or 'history' in interests_lower:
            interest_guidance.append("🏛️ **Cultural Focus**: Emphasize temples, heritage sites, traditions")
        if 'adventure' in interests_lower:
            interest_guidance.append("🥾 **Adventure Focus**: Suggest hiking, trekking, outdoor exploration")
        if 'food' in interests_lower:
            interest_guidance.append("🍽️ **Food Focus**: Highlight local cuisine, unique dining")
        if 'beaches' in interests_lower or 'beach' in interests_lower:
            interest_guidance.append("🏖️ **Beach Focus**: Coastal areas, water activities")
        if 'relaxation' in interests_lower:
            interest_guidance.append("🧘 **Relaxation Focus**: Spa, wellness, peaceful locations")
        if 'festivals' in interests_lower:
            interest_guidance.append("🎉 **Festival Focus**: Cultural festivals, traditional events")
        
        if interest_guidance:
            context_blocks.append("\n**📊 Recommendation Priorities**:\n" + "\n".join(interest_guidance))
            logger.info(f"📊 Added {len(interest_guidance)} interest-based guidance blocks")
    
    # ==================
    # STEP 4: Assemble Enhanced Message
    # ==================
    if context_blocks:
        enhanced_message = f"{message}\n\n" + "\n\n".join(context_blocks)
        logger.info(f"✅ Enhanced with {len(context_blocks)} context blocks")
    else:
        logger.info("ℹ️ No additional context")
    
    # Rest of the function continues as before...
    # (AI invocation, response handling, follow-up generation)
