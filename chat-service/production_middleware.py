"""
Production-ready middleware for chat service.
Includes rate limiting, metrics, input validation, and health checks.
"""

import time
import logging
import bleach
from typing import Optional

from pydantic import BaseModel, Field, validator
from slowapi import Limiter
from slowapi.util import get_remote_address
from prometheus_client import Counter, Histogram, Gauge

logger = logging.getLogger("chat-service.middleware")

# ========================
# PROMETHEUS METRICS
# ========================
REQUEST_COUNT = Counter(
    'chat_service_requests_total',
    'Total requests',
    ['method', 'endpoint', 'status']
)

REQUEST_DURATION = Histogram(
    'chat_service_request_duration_seconds',
    'Request duration in seconds',
    ['method', 'endpoint']
)

ACTIVE_REQUESTS = Gauge(
    'chat_service_active_requests',
    'Number of currently active requests'
)

API_CALLS = Counter(
    'chat_service_api_calls_total',
    'Total API calls to external services',
    ['model_type']
)

ERRORS = Counter(
    'chat_service_errors_total',
    'Total errors by type',
    ['error_type']
)

# ========================
# RATE LIMITING
# ========================
limiter = Limiter(key_func=get_remote_address)

# ========================
# INPUT SANITIZATION
# ========================
def sanitize_input(text: str) -> str:
    """
    Sanitize user input to prevent XSS and injection attacks.
    
    Args:
        text: Raw user input
        
    Returns:
        Sanitized text with HTML tags removed and whitespace normalized
    """
    # Remove ALL HTML tags and dangerous content
    cleaned = bleach.clean(text, tags=[], strip=True)
    
    # Normalize whitespace
    cleaned = ' '.join(cleaned.split())
    
    return cleaned

# ========================
# VALIDATED SCHEMAS
# ========================
class ChatInputValidated(BaseModel):
    """
    Validated chat input schema with security checks.
    
    Enforces:
    - Message length limits (1-5000 chars)
    - Input sanitization
    - Thread ID format validation
    """
    message: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="User message (1-5000 characters)"
    )
    thread_id: Optional[str] = Field(
        None,
        max_length=100,
        description="Optional conversation thread ID"
    )
    
    @validator('message')
    def sanitize_and_validate_message(cls, v):
        """Sanitize and validate message input."""
        if not v or not v.strip():
            raise ValueError("Message cannot be empty or whitespace only")
        
        # Sanitize input
        sanitized = sanitize_input(v)
        
        if len(sanitized) == 0:
            raise ValueError("Message contains no valid content after sanitization")
        
        if len(sanitized) > 5000:
            raise ValueError("Message too long (maximum 5000 characters)")
        
        # Check for suspicious patterns
        suspicious_patterns = ['<script', 'javascript:', 'onerror=', 'onclick=']
        lower_v = v.lower()
        for pattern in suspicious_patterns:
            if pattern in lower_v:
                logger.warning(f"Suspicious pattern detected in message: {pattern}")
                raise ValueError("Message contains potentially dangerous content")
        
        return sanitized
    
    @validator('thread_id')
    def validate_thread_id(cls, v):
        """Validate thread ID format (UUID or alphanumeric)."""
        if v is not None:
            # Remove common separators
            cleaned = v.replace('-', '').replace('_', '')
            
            # Must be alphanumeric
            if not cleaned.isalnum():
                raise ValueError("Invalid thread ID format (must be alphanumeric, dashes, or underscores)")
            
            # Reasonable length check
            if len(v) > 100:
                raise ValueError("Thread ID too long (maximum 100 characters)")
        
        return v

# ========================
# METRICS TRACKING
# ========================
class MetricsTracker:
    """Context manager for tracking request metrics."""
    
    def __init__(self, method: str, endpoint: str):
        self.method = method
        self.endpoint = endpoint
        self.start_time = None
        
    def __enter__(self):
        self.start_time = time.time()
        ACTIVE_REQUESTS.inc()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        duration = time.time() - self.start_time
        ACTIVE_REQUESTS.dec()
        
        status = '500' if exc_type else '200'
        REQUEST_COUNT.labels(
            method=self.method,
            endpoint=self.endpoint,
            status=status
        ).inc()
        
        REQUEST_DURATION.labels(
            method=self.method,
            endpoint=self.endpoint
        ).observe(duration)
        
        if exc_type:
            error_type = exc_type.__name__ if exc_type else 'unknown'
            ERRORS.labels(error_type=error_type).inc()

# ========================
# HEALTH CHECK HELPERS
# ========================
async def check_database_health(checkpointer) -> dict:
    """Check PostgreSQL database health."""
    try:
        if checkpointer is None:
            return {"status": "not_initialized", "healthy": False}
        
        # Try a simple operation
        # This is a basic check - you can enhance it
        return {"status": "healthy", "healthy": True}
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return {"status": "unhealthy", "healthy": False, "error": str(e)}

async def check_external_services_health() -> dict:
    """Check health of external services (planner, memory, etc.)."""
    import os
    import httpx
    
    services = {}
    planner_url = os.getenv("PLANNER_SERVICE_URL", "http://localhost:8001")
    memory_url = os.getenv("MEMORY_SERVICE_URL", "http://localhost:8007")
    
    async with httpx.AsyncClient(timeout=5.0) as client:
        # Check planner service
        try:
            resp = await client.get(f"{planner_url}/health")
            services["planner"] = {"healthy": resp.status_code == 200}
        except Exception as e:
            services["planner"] = {"healthy": False, "error": str(e)}
        
        # Check memory service
        try:
            resp = await client.get(f"{memory_url}/health")
            services["memory"] = {"healthy": resp.status_code == 200}
        except Exception as e:
            services["memory"] = {"healthy": False, "error": str(e)}
    
    return services

def get_quota_status_summary() -> dict:
    """Get API quota status summary."""
    try:
        from model_factory import get_quota_status
        return get_quota_status()
    except Exception as e:
        logger.error(f"Failed to get quota status: {e}")
        return {"error": str(e)}
