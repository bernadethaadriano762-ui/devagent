"""
Rate Limiter Middleware
Implements distributed rate limiting using Redis
"""

import os
import time
import redis
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

class RateLimiter:
    """Distributed rate limiter using Redis"""

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client

        # Default rate limits
        self.default_limits = {
            "requests_per_minute": 100,
            "requests_per_hour": 1000,
            "burst_limit": 20
        }

    async def check_limit(self, tenant_id: str, endpoint: str) -> bool:
        """Check if request is within rate limits"""
        try:
            # Get tenant-specific limits
            limits = self._get_tenant_limits(tenant_id)

            # Check different time windows
            checks = [
                self._check_window(tenant_id, endpoint, "minute", 60, limits["requests_per_minute"]),
                self._check_window(tenant_id, endpoint, "hour", 3600, limits["requests_per_hour"]),
                self._check_burst(tenant_id, endpoint, limits["burst_limit"])
            ]

            # All checks must pass
            return all(checks)

        except Exception as e:
            # On error, allow request (fail open)
            print(f"Rate limit check error: {e}")
            return True

    def _get_tenant_limits(self, tenant_id: str) -> Dict[str, int]:
        """Get rate limits for a tenant"""
        # This would typically come from a database or config
        # For now, return default limits

        # Check if tenant has custom limits in Redis
        limits_key = f"tenant_limits:{tenant_id}"
        stored_limits = self.redis.get(limits_key)

        if stored_limits:
            try:
                return eval(stored_limits)  # In production, use JSON
            except:
                pass

        return self.default_limits

    def _check_window(self, tenant_id: str, endpoint: str,
                     window: str, window_seconds: int, max_requests: int) -> bool:
        """Check rate limit for a time window"""

        current_time = int(time.time())
        window_start = current_time - window_seconds

        # Create Redis key
        key = f"ratelimit:{tenant_id}:{endpoint}:{window}:{current_time // window_seconds}"

        # Use Redis pipeline for atomic operations
        with self.redis.pipeline() as pipe:
            # Remove old entries
            pipe.zremrangebyscore(key, 0, window_start)

            # Count current requests in window
            pipe.zcard(key)

            # Add current request
            pipe.zadd(key, {str(current_time): current_time})

            # Set expiry on the key
            pipe.expire(key, window_seconds * 2)

            results = pipe.execute()

        request_count = results[1]

        return request_count <= max_requests

    def _check_burst(self, tenant_id: str, endpoint: str, burst_limit: int) -> bool:
        """Check burst rate limit (very short window)"""

        current_time = int(time.time())
        window_start = current_time - 10  # 10 second window

        key = f"ratelimit:{tenant_id}:{endpoint}:burst"

        with self.redis.pipeline() as pipe:
            # Remove old entries
            pipe.zremrangebyscore(key, 0, window_start)

            # Count current requests
            pipe.zcard(key)

            # Add current request
            pipe.zadd(key, {str(current_time): current_time})

            # Set expiry
            pipe.expire(key, 20)

            results = pipe.execute()

        request_count = results[1]

        return request_count <= burst_limit

    def set_tenant_limits(self, tenant_id: str, limits: Dict[str, int]):
        """Set custom rate limits for a tenant"""
        limits_key = f"tenant_limits:{tenant_id}"

        # Validate limits
        required_keys = ["requests_per_minute", "requests_per_hour", "burst_limit"]
        if not all(key in limits for key in required_keys):
            raise ValueError("Missing required limit keys")

        # Store limits
        self.redis.set(limits_key, str(limits))

    def get_tenant_limits(self, tenant_id: str) -> Dict[str, int]:
        """Get current rate limits for a tenant"""
        return self._get_tenant_limits(tenant_id)

    def get_usage_stats(self, tenant_id: str, endpoint: str = None) -> Dict[str, Any]:
        """Get current usage statistics"""

        stats = {
            "tenant_id": tenant_id,
            "limits": self._get_tenant_limits(tenant_id),
            "current_usage": {}
        }

        # Get current usage for different windows
        windows = ["minute", "hour", "burst"]

        for window in windows:
            if window == "burst":
                window_seconds = 10
                key_pattern = f"ratelimit:{tenant_id}:{endpoint or '*'}:{window}"
            else:
                window_seconds = 60 if window == "minute" else 3600
                current_window = int(time.time()) // window_seconds
                key_pattern = f"ratelimit:{tenant_id}:{endpoint or '*'}:{window}:{current_window}"

            # Get matching keys
            keys = self.redis.keys(key_pattern)
            total_requests = 0

            for key in keys:
                count = self.redis.zcard(key)
                total_requests += count

            stats["current_usage"][window] = total_requests

        return stats

    def reset_limits(self, tenant_id: str, endpoint: str = None):
        """Reset rate limits for a tenant"""

        # Find all rate limit keys for the tenant
        pattern = f"ratelimit:{tenant_id}:{endpoint or '*'}*"
        keys = self.redis.keys(pattern)

        if keys:
            self.redis.delete(*keys)

    def is_blocked(self, tenant_id: str) -> bool:
        """Check if tenant is currently blocked due to rate limiting"""

        # Check if tenant has exceeded limits too many times
        violations_key = f"violations:{tenant_id}"
        violations = self.redis.get(violations_key)

        if violations:
            violation_count = int(violations)

            # If too many violations, tenant is blocked
            if violation_count > 10:  # Configurable threshold
                return True

        return False

    def record_violation(self, tenant_id: str):
        """Record a rate limit violation"""

        violations_key = f"violations:{tenant_id}"

        # Increment violation count
        count = self.redis.incr(violations_key)

        # Set expiry on violation counter (1 hour)
        self.redis.expire(violations_key, 3600)

        # If too many violations, implement progressive delays
        if count > 5:
            # Could implement temporary blocks here
            pass

    def get_blocked_tenants(self) -> List[str]:
        """Get list of currently blocked tenants"""

        blocked = []
        violation_keys = self.redis.keys("violations:*")

        for key in violation_keys:
            tenant_id = key.split(":", 1)[1]
            violations = int(self.redis.get(key) or 0)

            if violations > 10:  # Configurable threshold
                blocked.append(tenant_id)

        return blocked

    def unblock_tenant(self, tenant_id: str):
        """Remove block from a tenant"""

        violations_key = f"violations:{tenant_id}"
        self.redis.delete(violations_key)

        # Reset all rate limit keys for the tenant
        self.reset_limits(tenant_id)

# Global rate limiter instance
rate_limiter = RateLimiter(redis.Redis(
    host=os.getenv('REDIS_HOST', 'redis-master'),
    port=int(os.getenv('REDIS_PORT', 6379)),
    password=os.getenv('REDIS_PASSWORD', 'devagent123'),
    decode_responses=True
))