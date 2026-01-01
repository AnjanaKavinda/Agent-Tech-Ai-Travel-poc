"""
Enhanced Service Client for Chat Service

This module provides robust service integration with:
- Circuit breaker pattern
- Exponential backoff retry logic
- Specific error handling for 429/502/503
- Automatic fallback responses
- Request/response logging
"""

import asyncio
import time
from typing import Optional, Dict, Any, Callable
from enum import Enum
import httpx


class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, don't attempt requests
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """
    Circuit breaker implementation to prevent cascading failures.
    
    States:
    - CLOSED: Normal operation, all requests go through
    - OPEN: Service is failing, reject requests immediately
    - HALF_OPEN: Testing if service recovered, allow limited requests
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        half_open_attempts: int = 3
    ):
        """
        Initialize circuit breaker.
        
        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before trying again (open -> half-open)
            half_open_attempts: Number of test requests in half-open state
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_attempts = half_open_attempts
        
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time = 0
        self.half_open_requests = 0
    
    def can_request(self) -> bool:
        """Check if a request should be attempted"""
        if self.state == CircuitState.CLOSED:
            return True
        
        if self.state == CircuitState.OPEN:
            # Check if recovery timeout has passed
            if time.time() - self.last_failure_time >= self.recovery_timeout:
                print(f"🔄 Circuit breaker: OPEN -> HALF_OPEN (recovery timeout)")
                self.state = CircuitState.HALF_OPEN
                self.half_open_requests = 0
                return True
            return False
        
        # HALF_OPEN state
        if self.half_open_requests < self.half_open_attempts:
            return True
        return False
    
    def record_success(self):
        """Record a successful request"""
        if self.state == CircuitState.HALF_OPEN:
            self.half_open_requests += 1
            if self.half_open_requests >= self.half_open_attempts:
                print(f"✅ Circuit breaker: HALF_OPEN -> CLOSED (service recovered)")
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.half_open_requests = 0
        elif self.state == CircuitState.CLOSED:
            # Reset failure count on success
            self.failure_count = 0
    
    def record_failure(self):
        """Record a failed request"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.state == CircuitState.HALF_OPEN:
            # Failed while testing, go back to OPEN
            print(f"❌ Circuit breaker: HALF_OPEN -> OPEN (test failed)")
            self.state = CircuitState.OPEN
            self.half_open_requests = 0
        elif self.state == CircuitState.CLOSED:
            if self.failure_count >= self.failure_threshold:
                print(f"⚠️ Circuit breaker: CLOSED -> OPEN (threshold reached: {self.failure_count} failures)")
                self.state = CircuitState.OPEN
    
    def get_state(self) -> Dict[str, Any]:
        """Get current circuit breaker state"""
        return {
            "state": self.state.value,
            "failure_count": self.failure_count,
            "last_failure_ago": time.time() - self.last_failure_time if self.last_failure_time else None,
            "half_open_requests": self.half_open_requests if self.state == CircuitState.HALF_OPEN else None
        }


class EnhancedServiceClient:
    """
    Enhanced HTTP client for calling downstream services with resilience features.
    
    Features:
    - Circuit breaker per service
    - Exponential backoff retry logic
    - Specific error handling (429, 502, 503)
    - Automatic fallback responses
    - Request/response logging
    """
    
    def __init__(
        self,
        base_url: str,
        timeout: float = 30.0,
        max_retries: int = 3,
        initial_backoff: float = 1.0,
        max_backoff: float = 30.0,
        enable_circuit_breaker: bool = True
    ):
        """
        Initialize enhanced service client.
        
        Args:
            base_url: Base URL of the service (e.g., "http://localhost:8005")
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts
            initial_backoff: Initial backoff delay in seconds
            max_backoff: Maximum backoff delay in seconds
            enable_circuit_breaker: Whether to enable circuit breaker
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.max_retries = max_retries
        self.initial_backoff = initial_backoff
        self.max_backoff = max_backoff
        
        # Circuit breaker (one per service)
        self.circuit_breaker = CircuitBreaker() if enable_circuit_breaker else None
        
        # Statistics
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "retried_requests": 0,
            "circuit_breaker_rejections": 0
        }
    
    def _calculate_backoff(self, attempt: int) -> float:
        """Calculate exponential backoff delay"""
        delay = self.initial_backoff * (2 ** attempt)
        return min(delay, self.max_backoff)
    
    def _should_retry(self, status_code: int, attempt: int) -> bool:
        """Determine if request should be retried based on status code"""
        if attempt >= self.max_retries:
            return False
        
        # Retry on:
        # - 429 (Too Many Requests)
        # - 502 (Bad Gateway)
        # - 503 (Service Unavailable)
        # - 504 (Gateway Timeout)
        retryable_statuses = {429, 502, 503, 504}
        return status_code in retryable_statuses
    
    async def post_json(
        self,
        path: str,
        json: Dict[str, Any],
        extra_headers: Optional[Dict[str, str]] = None,
        fallback_response: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Make a POST request with JSON body and resilience features.
        
        Args:
            path: API path (e.g., "/plan")
            json: JSON request body
            extra_headers: Additional headers
            fallback_response: Response to return if all retries fail
            
        Returns:
            Response JSON dictionary
            
        Raises:
            httpx.HTTPError: If request fails and no fallback provided
        """
        self.stats["total_requests"] += 1
        
        # Check circuit breaker
        if self.circuit_breaker and not self.circuit_breaker.can_request():
            self.stats["circuit_breaker_rejections"] += 1
            print(f"⛔ Circuit breaker OPEN for {self.base_url}{path}, using fallback")
            
            if fallback_response:
                return fallback_response
            
            raise httpx.HTTPError(
                f"Circuit breaker open for {self.base_url}. Service unavailable."
            )
        
        url = f"{self.base_url}{path}"
        headers = {"Content-Type": "application/json"}
        if extra_headers:
            headers.update(extra_headers)
        
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(url, json=json, headers=headers)
                    
                    # Check if we should retry
                    if response.status_code >= 400:
                        if self._should_retry(response.status_code, attempt):
                            # Calculate backoff
                            backoff = self._calculate_backoff(attempt)
                            
                            print(f"⚠️ {url} returned {response.status_code}, retrying in {backoff:.1f}s (attempt {attempt + 1}/{self.max_retries})")
                            
                            self.stats["retried_requests"] += 1
                            
                            # Record failure for circuit breaker
                            if self.circuit_breaker:
                                self.circuit_breaker.record_failure()
                            
                            await asyncio.sleep(backoff)
                            continue
                        else:
                            # Not retryable or max retries reached
                            print(f"❌ {url} returned {response.status_code}, no more retries")
                            response.raise_for_status()
                    
                    # Success!
                    self.stats["successful_requests"] += 1
                    
                    # Record success for circuit breaker
                    if self.circuit_breaker:
                        self.circuit_breaker.record_success()
                    
                    return response.json()
                    
            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as e:
                last_exception = e
                
                if attempt < self.max_retries:
                    backoff = self._calculate_backoff(attempt)
                    print(f"🔌 Connection error to {url}, retrying in {backoff:.1f}s (attempt {attempt + 1}/{self.max_retries})")
                    
                    self.stats["retried_requests"] += 1
                    
                    # Record failure for circuit breaker
                    if self.circuit_breaker:
                        self.circuit_breaker.record_failure()
                    
                    await asyncio.sleep(backoff)
                    continue
                else:
                    print(f"❌ Connection failed to {url} after {self.max_retries} retries")
                    break
            
            except Exception as e:
                last_exception = e
                print(f"❌ Unexpected error calling {url}: {e}")
                break
        
        # All retries failed
        self.stats["failed_requests"] += 1
        
        # Record final failure for circuit breaker
        if self.circuit_breaker:
            self.circuit_breaker.record_failure()
        
        # Return fallback if provided
        if fallback_response:
            print(f"↩️ Using fallback response for {url}")
            return fallback_response
        
        # Raise last exception
        if last_exception:
            raise last_exception
        else:
            raise httpx.HTTPError(f"Request to {url} failed after {self.max_retries} retries")
    
    async def get_json(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        fallback_response: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Make a GET request with resilience features.
        
        Args:
            path: API path
            params: Query parameters
            fallback_response: Response to return if all retries fail
            
        Returns:
            Response JSON dictionary
        """
        self.stats["total_requests"] += 1
        
        # Check circuit breaker
        if self.circuit_breaker and not self.circuit_breaker.can_request():
            self.stats["circuit_breaker_rejections"] += 1
            
            if fallback_response:
                return fallback_response
            
            raise httpx.HTTPError(
                f"Circuit breaker open for {self.base_url}. Service unavailable."
            )
        
        url = f"{self.base_url}{path}"
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.get(url, params=params)
                    
                    if response.status_code >= 400:
                        if self._should_retry(response.status_code, attempt):
                            backoff = self._calculate_backoff(attempt)
                            self.stats["retried_requests"] += 1
                            
                            if self.circuit_breaker:
                                self.circuit_breaker.record_failure()
                            
                            await asyncio.sleep(backoff)
                            continue
                        else:
                            response.raise_for_status()
                    
                    self.stats["successful_requests"] += 1
                    
                    if self.circuit_breaker:
                        self.circuit_breaker.record_success()
                    
                    return response.json()
                    
            except (httpx.TimeoutException, httpx.ConnectError, httpx.NetworkError) as e:
                last_exception = e
                
                if attempt < self.max_retries:
                    backoff = self._calculate_backoff(attempt)
                    self.stats["retried_requests"] += 1
                    
                    if self.circuit_breaker:
                        self.circuit_breaker.record_failure()
                    
                    await asyncio.sleep(backoff)
                    continue
                else:
                    break
            
            except Exception as e:
                last_exception = e
                break
        
        self.stats["failed_requests"] += 1
        
        if self.circuit_breaker:
            self.circuit_breaker.record_failure()
        
        if fallback_response:
            return fallback_response
        
        if last_exception:
            raise last_exception
        else:
            raise httpx.HTTPError(f"Request to {url} failed")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get client statistics"""
        stats = dict(self.stats)
        
        if self.circuit_breaker:
            stats["circuit_breaker"] = self.circuit_breaker.get_state()
        
        # Calculate success rate
        total = stats["total_requests"]
        if total > 0:
            stats["success_rate"] = (stats["successful_requests"] / total) * 100
        else:
            stats["success_rate"] = 0
        
        return stats
    
    def reset_stats(self):
        """Reset statistics"""
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "retried_requests": 0,
            "circuit_breaker_rejections": 0
        }


# Example usage
if __name__ == "__main__":
    import asyncio
    
    async def test_enhanced_client():
        print("=" * 70)
        print("ENHANCED SERVICE CLIENT TEST")
        print("=" * 70)
        print()
        
        # Create client
        client = EnhancedServiceClient(
            base_url="http://localhost:8005",
            timeout=10.0,
            max_retries=3,
            enable_circuit_breaker=True
        )
        
        print("Client created with:")
        print(f"  Base URL: {client.base_url}")
        print(f"  Timeout: {client.timeout}s")
        print(f"  Max retries: {client.max_retries}")
        print(f"  Circuit breaker: Enabled")
        print()
        
        # Test with fallback
        print("TEST: POST with fallback response")
        print("-" * 70)
        
        fallback = {
            "status": "fallback",
            "message": "Service temporarily unavailable"
        }
        
        try:
            response = await client.post_json(
                path="/test_endpoint",
                json={"test": "data"},
                fallback_response=fallback
            )
            print(f"Response: {response}")
        except Exception as e:
            print(f"Error: {e}")
        
        print()
        
        # Show statistics
        print("CLIENT STATISTICS:")
        print("-" * 70)
        stats = client.get_stats()
        for key, value in stats.items():
            print(f"  {key}: {value}")
        
        print()
        print("=" * 70)
    
    asyncio.run(test_enhanced_client())
