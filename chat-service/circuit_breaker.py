"""
Circuit Breaker Pattern for Gemini API Calls

Prevents quota exhaustion cascades by temporarily stopping API calls
when quota limits are reached. Automatically retries after a timeout period.

Usage:
    from circuit_breaker import CircuitBreaker, is_quota_error
    
    breaker = CircuitBreaker(
        failure_threshold=5,  # Open after 5 consecutive failures
        timeout=300           # Wait 5 minutes before retrying
    )
    
    @breaker.call
    async def my_api_call():
        # Your API call here
        return await model.ainvoke(prompt)
"""

import time
import logging
from typing import Optional, Callable, Any
from functools import wraps
from datetime import datetime, timedelta

logger = logging.getLogger("chat-service.circuit_breaker")


class CircuitBreakerError(Exception):
    """Raised when circuit breaker is open"""
    pass


class CircuitBreaker:
    """
    Circuit Breaker pattern implementation for API quota management.
    
    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Too many failures, requests blocked
    - HALF_OPEN: Testing if service recovered
    """
    
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"
    
    def __init__(
        self,
        failure_threshold: int = 5,
        timeout: int = 300,  # 5 minutes
        name: str = "default"
    ):
        """
        Args:
            failure_threshold: Number of consecutive failures before opening
            timeout: Seconds to wait before attempting half-open
            name: Identifier for logging
        """
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.name = name
        
        self.state = self.CLOSED
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.success_count = 0
        
        logger.info(
            f"🛡️  Circuit breaker '{name}' initialized: "
            f"threshold={failure_threshold}, timeout={timeout}s"
        )
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to try half-open state"""
        if self.last_failure_time is None:
            return False
        
        elapsed = time.time() - self.last_failure_time
        return elapsed >= self.timeout
    
    def _transition_to_open(self):
        """Transition to OPEN state"""
        self.state = self.OPEN
        self.last_failure_time = time.time()
        logger.warning(
            f"⚠️  Circuit breaker '{self.name}' OPENED after "
            f"{self.failure_count} failures. Will retry in {self.timeout}s"
        )
    
    def _transition_to_half_open(self):
        """Transition to HALF_OPEN state"""
        self.state = self.HALF_OPEN
        logger.info(f"🔄 Circuit breaker '{self.name}' entering HALF_OPEN state (testing)")
    
    def _transition_to_closed(self):
        """Transition to CLOSED state"""
        self.state = self.CLOSED
        self.failure_count = 0
        self.success_count = 0
        logger.info(f"✅ Circuit breaker '{self.name}' CLOSED (recovered)")
    
    def record_success(self):
        """Record a successful call"""
        if self.state == self.HALF_OPEN:
            self.success_count += 1
            # After 2 successful calls in half-open, close the circuit
            if self.success_count >= 2:
                self._transition_to_closed()
        elif self.state == self.CLOSED:
            # Reset failure count on success
            if self.failure_count > 0:
                logger.debug(f"Circuit breaker '{self.name}': Success after {self.failure_count} failures")
            self.failure_count = 0
    
    def record_failure(self, error: Exception):
        """Record a failed call"""
        self.failure_count += 1
        
        # Check if it's a quota error
        is_quota = is_quota_error(error)
        
        if is_quota:
            logger.warning(
                f"⚠️  Quota error detected in '{self.name}': "
                f"{self.failure_count}/{self.failure_threshold} failures"
            )
        
        if self.state == self.HALF_OPEN:
            # Failed during testing, reopen circuit
            self._transition_to_open()
        elif self.failure_count >= self.failure_threshold:
            # Too many failures, open circuit
            self._transition_to_open()
    
    def can_execute(self) -> bool:
        """Check if a call can be made"""
        if self.state == self.CLOSED:
            return True
        
        if self.state == self.OPEN:
            if self._should_attempt_reset():
                self._transition_to_half_open()
                return True
            return False
        
        # HALF_OPEN: allow one test call
        return True
    
    def call(self, func: Callable) -> Callable:
        """
        Decorator to wrap async functions with circuit breaker.
        
        Usage:
            @breaker.call
            async def my_function():
                return await api_call()
        """
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if not self.can_execute():
                wait_time = self.timeout - (time.time() - (self.last_failure_time or 0))
                raise CircuitBreakerError(
                    f"Circuit breaker '{self.name}' is OPEN. "
                    f"Retry in {int(wait_time)}s"
                )
            
            try:
                result = await func(*args, **kwargs)
                self.record_success()
                return result
            except Exception as e:
                self.record_failure(e)
                raise
        
        return wrapper
    
    def get_state(self) -> dict:
        """Get current circuit breaker state"""
        return {
            "name": self.name,
            "state": self.state,
            "failure_count": self.failure_count,
            "failure_threshold": self.failure_threshold,
            "last_failure_time": datetime.fromtimestamp(self.last_failure_time).isoformat() 
                if self.last_failure_time else None,
            "time_until_retry": max(0, self.timeout - (time.time() - (self.last_failure_time or 0)))
                if self.last_failure_time else 0
        }


def is_quota_error(error: Exception) -> bool:
    """
    Check if an exception is a quota/rate limit error.
    
    Args:
        error: Exception to check
    
    Returns:
        True if it's a quota error
    """
    error_str = str(error).lower()
    error_type = type(error).__name__.lower()
    
    # Check for common quota error patterns
    quota_indicators = [
        "quota exceeded",
        "rate limit",
        "429",
        "resourceexhausted",
        "too many requests",
        "limit exceeded",
        "free tier",
        "requests per minute",
        "requests per day"
    ]
    
    return any(indicator in error_str or indicator in error_type 
               for indicator in quota_indicators)


# Global circuit breakers for different model types
_circuit_breakers = {}


def get_circuit_breaker(name: str) -> CircuitBreaker:
    """
    Get or create a circuit breaker for a specific model/operation.
    
    Args:
        name: Identifier (e.g., 'chat_model', 'entity_extraction')
    
    Returns:
        CircuitBreaker instance
    """
    if name not in _circuit_breakers:
        _circuit_breakers[name] = CircuitBreaker(
            failure_threshold=5,
            timeout=300,  # 5 minutes
            name=name
        )
    return _circuit_breakers[name]


def get_all_breaker_states() -> dict:
    """Get state of all circuit breakers"""
    return {
        name: breaker.get_state()
        for name, breaker in _circuit_breakers.items()
    }
