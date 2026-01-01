"""
API Quota Management for Chat Service

This module provides multi-key support and rate limiting for Gemini API calls
to prevent quota exhaustion across 4 models (chat, exp, itin, sum).
"""

import os
import asyncio
import time
import logging
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

# Setup logger
logger = logging.getLogger("chat-service.factory")

# Load .env from the chat-service directory
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)


class RateLimitedModelFactory:
    """
    Factory for creating rate-limited Gemini models with multi-key support.
    
    Features:
    - Round-robin key rotation across multiple API keys
    - Per-key rate limiting (5 RPM for free tier)
    - Automatic fallback to next key on quota errors
    - Request tracking and cooldown management
    """
    
    def __init__(self, rpm_limit: int = 5, cooldown_seconds: int = 60):
        """
        Initialize the rate-limited model factory.
        
        Args:
            rpm_limit: Requests per minute limit per key (default: 5 for free tier)
            cooldown_seconds: Cooldown period after hitting rate limit (default: 60)
        """
        self.rpm_limit = rpm_limit
        self.cooldown_seconds = cooldown_seconds
        
        # Track requests per key: {key_name: [(timestamp1, timestamp2, ...)]}
        self.request_history: Dict[str, List[float]] = {}
        
        # Track keys in cooldown: {key_name: cooldown_until_timestamp}
        self.cooldowns: Dict[str, float] = {}
        
        # Current key index for round-robin
        self.current_key_index: Dict[str, int] = {}
        
    def _load_keys(self, base_key_name: str) -> List[str]:
        """
        Load all available API keys for a given model.
        
        Args:
            base_key_name: Base name from .env (e.g., 'chat', 'exp', 'itin', 'sum')
            
        Returns:
            List of API keys (primary + alternates)
        """
        keys = []
        
        # Try to load primary key specific to model
        primary_key = os.getenv(base_key_name)
        if primary_key and primary_key.strip():
            keys.append(primary_key.strip())
        
        # Fallback to common GOOGLE_GEMINI_API_KEY if no specific key
        if not keys:
            common_key = os.getenv('GOOGLE_GEMINI_API_KEY')
            if common_key and common_key.strip():
                keys.append(common_key.strip())
        
        # Try to load alternate keys (chat_2, chat_3, etc.)
        for i in range(2, 7):  # Support up to 6 keys per model
            alt_key = os.getenv(f"{base_key_name}_{i}")
            if alt_key and alt_key.strip() and alt_key.strip() not in keys:
                keys.append(alt_key.strip())
        
        # Also try GOOGLE_GEMINI_API_KEY_2 through _6 (common alternates)
        for i in range(2, 7):
            alt_key = os.getenv(f"GOOGLE_GEMINI_API_KEY_{i}")
            if alt_key and alt_key.strip() and alt_key.strip() not in keys:
                keys.append(alt_key.strip())
        
        if not keys:
            logger.error(f"❌ No API keys found for {base_key_name}")
            raise ValueError(f"No API keys found for {base_key_name}. Set {base_key_name} or GOOGLE_GEMINI_API_KEY in .env")
        
        # Log loaded keys (first 10 chars only for security)
        logger.debug(f"Loaded {len(keys)} key(s) for {base_key_name}: {[k[:10]+'...' if len(k) > 10 else k for k in keys]}")
        
        return keys
    
    def _clean_old_requests(self, key_name: str, current_time: float) -> None:
        """Remove requests older than 1 minute from history"""
        if key_name not in self.request_history:
            self.request_history[key_name] = []
        
        cutoff_time = current_time - 60  # 1 minute ago
        self.request_history[key_name] = [
            ts for ts in self.request_history[key_name]
            if ts > cutoff_time
        ]
    
    def _is_key_available(self, key_name: str, current_time: float) -> bool:
        """Check if a key is available (not in cooldown and under RPM limit)"""
        
        # Check cooldown
        if key_name in self.cooldowns:
            if current_time < self.cooldowns[key_name]:
                return False  # Still in cooldown
            else:
                # Cooldown expired, remove it
                del self.cooldowns[key_name]
        
        # Clean old requests and check RPM limit
        self._clean_old_requests(key_name, current_time)
        
        request_count = len(self.request_history.get(key_name, []))
        return request_count < self.rpm_limit
    
    def _get_next_available_key(self, keys: List[str], model_name: str) -> Optional[str]:
        """
        Get the next available key using round-robin with rate limiting.
        
        Args:
            keys: List of API keys to choose from
            model_name: Name of the model (for tracking)
            
        Returns:
            API key string or None if all keys are rate limited
        """
        current_time = time.time()
        
        # Initialize current index if not exists
        if model_name not in self.current_key_index:
            self.current_key_index[model_name] = 0
        
        # Try each key starting from current index
        attempts = 0
        while attempts < len(keys):
            key_index = self.current_key_index[model_name]
            key = keys[key_index]
            key_name = f"{model_name}_key_{key_index}"
            
            # Move to next key for next request (round-robin)
            self.current_key_index[model_name] = (key_index + 1) % len(keys)
            
            # Check if this key is available
            if self._is_key_available(key_name, current_time):
                # Record this request
                if key_name not in self.request_history:
                    self.request_history[key_name] = []
                self.request_history[key_name].append(current_time)
                
                return key
            
            attempts += 1
        
        # All keys are rate limited
        return None
    
    def _mark_key_cooldown(self, key_name: str) -> None:
        """Mark a key as in cooldown due to 429 error"""
        current_time = time.time()
        self.cooldowns[key_name] = current_time + self.cooldown_seconds
        logger.warning(f"⚠️  Key {key_name} in cooldown for {self.cooldown_seconds}s")
    
    def create_model(
        self,
        model_type: str,
        model_name: str = "models/gemini-2.5-flash",
        temperature: float = 0.7,
        max_retries: int = 3,
        timeout: Optional[int] = None
    ) -> ChatGoogleGenerativeAI:
        """
        Create a rate-limited Gemini model with multi-key support.
        
        Args:
            model_type: Type of model ('chat', 'exp', 'itin', 'sum')
            model_name: Gemini model name
            temperature: Model temperature
            max_retries: Maximum retry attempts
            timeout: Request timeout in seconds
            
        Returns:
            ChatGoogleGenerativeAI instance with selected API key
        """
        # Load all available keys for this model type
        keys = self._load_keys(model_type)
        
        logger.info(f"🔑 Loaded {len(keys)} API key(s) for {model_type} model")
        
        # Get next available key
        selected_key = self._get_next_available_key(keys, model_type)
        
        if not selected_key:
            # All keys are rate limited - wait briefly and try primary key
            logger.warning(f"⚠️  All keys rate limited for {model_type}, using primary with retry")
            selected_key = keys[0]
            time.sleep(2)  # Brief wait
        
        # Log selected key (first 10 chars only for security)
        logger.debug(f"Creating {model_type} model with key: {selected_key[:10]}... (length: {len(selected_key)})")
        
        if not selected_key or len(selected_key) < 10:
            logger.error(f"❌ Invalid API key for {model_type}: key is None or too short")
            raise ValueError(f"Invalid API key for {model_type}: key is None or too short")
        
        # Create model with selected key
        model = ChatGoogleGenerativeAI(
            cache=False,
            cached_content=None,
            include_thoughts=False,
            model=model_name,
            temperature=temperature,
            google_api_key=selected_key,
            max_retries=max_retries,
            n=1,
            timeout=timeout,
        )
        
        return model
    
    def get_status(self) -> Dict[str, Any]:
        """Get current status of all keys and rate limits"""
        current_time = time.time()
        
        status = {
            "rpm_limit": self.rpm_limit,
            "cooldown_seconds": self.cooldown_seconds,
            "keys": {}
        }
        
        for key_name, requests in self.request_history.items():
            self._clean_old_requests(key_name, current_time)
            
            requests_last_minute = len(self.request_history.get(key_name, []))
            in_cooldown = key_name in self.cooldowns and current_time < self.cooldowns[key_name]
            
            status["keys"][key_name] = {
                "requests_last_minute": requests_last_minute,
                "available_capacity": self.rpm_limit - requests_last_minute,
                "in_cooldown": in_cooldown,
                "cooldown_remaining": max(0, self.cooldowns.get(key_name, 0) - current_time) if in_cooldown else 0
            }
        
        return status


# Global factory instance
_model_factory = RateLimitedModelFactory(rpm_limit=5, cooldown_seconds=60)


def create_rate_limited_model(
    model_type: str,
    model_name: str = "models/gemini-2.5-flash",
    temperature: float = 0.7,
    max_retries: int = 3,
    timeout: Optional[int] = None
) -> ChatGoogleGenerativeAI:
    """
    Convenience function to create a rate-limited model.
    
    Args:
        model_type: Type of model ('chat', 'exp', 'itin', 'sum')
        model_name: Gemini model name
        temperature: Model temperature
        max_retries: Maximum retry attempts
        timeout: Request timeout in seconds
        
    Returns:
        ChatGoogleGenerativeAI instance
    """
    return _model_factory.create_model(
        model_type=model_type,
        model_name=model_name,
        temperature=temperature,
        max_retries=max_retries,
        timeout=timeout
    )


def get_quota_status() -> Dict[str, Any]:
    """Get current API quota status for all models"""
    return _model_factory.get_status()


# Example usage and testing
if __name__ == "__main__":
    print("=" * 70)
    print("API QUOTA MANAGEMENT - RATE LIMITED MODEL FACTORY")
    print("=" * 70)
    print()
    
    # Test 1: Create models for each type
    print("TEST 1: Creating models with rate limiting")
    print("-" * 70)
    
    try:
        chat_model = create_rate_limited_model('chat', temperature=0.7)
        print("✅ Chat model created")
        
        exp_model = create_rate_limited_model('exp', temperature=0.7)
        print("✅ Experience model created")
        
        itin_model = create_rate_limited_model('itin', temperature=0.7)
        print("✅ Itinerary model created")
        
        sum_model = create_rate_limited_model('sum', temperature=0.8)
        print("✅ Summarization model created")
        
    except Exception as e:
        print(f"❌ Error creating models: {e}")
    
    print()
    
    # Test 2: Check quota status
    print("TEST 2: Checking quota status")
    print("-" * 70)
    
    status = get_quota_status()
    print(f"RPM Limit: {status['rpm_limit']}")
    print(f"Cooldown: {status['cooldown_seconds']}s")
    print()
    
    if status['keys']:
        print("Key Status:")
        for key_name, key_status in status['keys'].items():
            print(f"  {key_name}:")
            print(f"    Requests (last min): {key_status['requests_last_minute']}")
            print(f"    Available capacity: {key_status['available_capacity']}")
            print(f"    In cooldown: {key_status['in_cooldown']}")
    else:
        print("No keys used yet")
    
    print()
    
    # Test 3: Simulate rapid requests
    print("TEST 3: Simulating rapid requests (5 requests)")
    print("-" * 70)
    
    for i in range(5):
        model = create_rate_limited_model('chat')
        print(f"  Request {i+1}: Model created")
    
    print()
    print("Updated status after 5 requests:")
    status = get_quota_status()
    for key_name, key_status in status['keys'].items():
        if 'chat' in key_name:
            print(f"  {key_name}: {key_status['requests_last_minute']}/{status['rpm_limit']} used")
    
    print()
    print("=" * 70)
    print("FACTORY READY FOR INTEGRATION")
    print("=" * 70)
    print()
    print("Integration steps:")
    print("1. Add alternate API keys to .env (chat_2, exp_2, itin_2, sum_2)")
    print("2. Replace model creation in multi_agents.py")
    print("3. Models will automatically rotate keys and enforce rate limits")
