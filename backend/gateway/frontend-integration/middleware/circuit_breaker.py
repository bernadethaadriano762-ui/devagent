"""
Circuit Breaker Middleware
Implements circuit breaker pattern for service resilience
"""

import os
import time
import asyncio
import logging
from typing import Any, Callable, Optional, Dict
from enum import Enum
from contextlib import asynccontextmanager
import redis

logger = logging.getLogger(__name__)

class CircuitBreakerState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"         # Failing, requests blocked
    HALF_OPEN = "half_open"  # Testing if service recovered

class CircuitBreaker:
    """Circuit breaker implementation for service resilience"""

    def __init__(self,
                 failure_threshold: int = 5,
                 recovery_timeout: int = 60,
                 expected_exception: Exception = Exception,
                 name: str = "default"):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.name = name

        # Circuit state
        self.state = CircuitBreakerState.CLOSED
        self.failures = 0
        self.last_failure_time = None
        self.success_count = 0
        self.next_attempt_time = None

        # Redis for distributed state
        self.redis = redis.Redis(
            host=os.getenv('REDIS_HOST', 'redis-master'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            password=os.getenv('REDIS_PASSWORD', 'devagent123'),
            decode_responses=True
        )

        # Load initial state from Redis
        self._load_state()

    def _load_state(self):
        """Load circuit breaker state from Redis"""
        try:
            state_key = f"circuit_breaker:{self.name}:state"
            stored_state = self.redis.get(state_key)

            if stored_state:
                self.state = CircuitBreakerState(stored_state)

                # Load additional state
                failures_key = f"circuit_breaker:{self.name}:failures"
                failures = self.redis.get(failures_key)
                if failures:
                    self.failures = int(failures)

                last_failure_key = f"circuit_breaker:{self.name}:last_failure"
                last_failure = self.redis.get(last_failure_key)
                if last_failure:
                    self.last_failure_time = float(last_failure)

                next_attempt_key = f"circuit_breaker:{self.name}:next_attempt"
                next_attempt = self.redis.get(next_attempt_key)
                if next_attempt:
                    self.next_attempt_time = float(next_attempt)

        except Exception as e:
            logger.warning(f"Failed to load circuit breaker state: {e}")

    def _save_state(self):
        """Save circuit breaker state to Redis"""
        try:
            state_key = f"circuit_breaker:{self.name}:state"
            self.redis.set(state_key, self.state.value)

            # Save additional state with expiration
            failures_key = f"circuit_breaker:{self.name}:failures"
            self.redis.setex(failures_key, 3600, str(self.failures))  # 1 hour

            if self.last_failure_time:
                last_failure_key = f"circuit_breaker:{self.name}:last_failure"
                self.redis.setex(last_failure_key, 3600, str(self.last_failure_time))

            if self.next_attempt_time:
                next_attempt_key = f"circuit_breaker:{self.name}:next_attempt"
                self.redis.setex(next_attempt_key, 3600, str(self.next_attempt_time))

        except Exception as e:
            logger.warning(f"Failed to save circuit breaker state: {e}")

    async def __call__(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection"""
        if not self._can_attempt():
            raise CircuitBreakerOpenException(
                f"Circuit breaker '{self.name}' is OPEN"
            )

        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result

        except self.expected_exception as e:
            self._on_failure()
            raise e

    def _can_attempt(self) -> bool:
        """Check if request can be attempted"""
        if self.state == CircuitBreakerState.CLOSED:
            return True

        if self.state == CircuitBreakerState.OPEN:
            if self.next_attempt_time and time.time() >= self.next_attempt_time:
                self.state = CircuitBreakerState.HALF_OPEN
                self._save_state()
                return True
            return False

        if self.state == CircuitBreakerState.HALF_OPEN:
            return True

        return False

    def _on_success(self):
        """Handle successful request"""
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.success_count += 1

            # If we've had enough successes, close the circuit
            if self.success_count >= 3:  # Configurable
                self._close_circuit()

        # Reset failure count on success
        self.failures = 0
        self._save_state()

    def _on_failure(self):
        """Handle failed request"""
        self.failures += 1
        self.last_failure_time = time.time()

        if self.state == CircuitBreakerState.HALF_OPEN:
            # If we fail in half-open state, go back to open
            self._open_circuit()
        elif self.failures >= self.failure_threshold:
            # If we hit the failure threshold, open the circuit
            self._open_circuit()

        self._save_state()

    def _open_circuit(self):
        """Open the circuit breaker"""
        self.state = CircuitBreakerState.OPEN
        self.next_attempt_time = time.time() + self.recovery_timeout
        self.success_count = 0
        logger.warning(f"Circuit breaker '{self.name}' opened")

    def _close_circuit(self):
        """Close the circuit breaker"""
        self.state = CircuitBreakerState.CLOSED
        self.failures = 0
        self.success_count = 0
        self.last_failure_time = None
        self.next_attempt_time = None
        logger.info(f"Circuit breaker '{self.name}' closed")

    def get_status(self) -> Dict[str, Any]:
        """Get circuit breaker status"""
        return {
            "name": self.name,
            "state": self.state.value,
            "failures": self.failures,
            "failure_threshold": self.failure_threshold,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time,
            "next_attempt_time": self.next_attempt_time,
            "recovery_timeout": self.recovery_timeout
        }

    @asynccontextmanager
    async def protect(self):
        """Context manager for protecting code blocks"""
        if not self._can_attempt():
            raise CircuitBreakerOpenException(
                f"Circuit breaker '{self.name}' is OPEN"
            )

        try:
            yield
            self._on_success()
        except self.expected_exception as e:
            self._on_failure()
            raise e

class CircuitBreakerOpenException(Exception):
    """Exception raised when circuit breaker is open"""
    pass

class CircuitBreakerRegistry:
    """Registry for managing multiple circuit breakers"""

    def __init__(self):
        self.breakers: Dict[str, CircuitBreaker] = {}

    def get_or_create(self, name: str, **kwargs) -> CircuitBreaker:
        """Get or create a circuit breaker"""
        if name not in self.breakers:
            self.breakers[name] = CircuitBreaker(name=name, **kwargs)
        return self.breakers[name]

    def get_all_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all circuit breakers"""
        return {
            name: breaker.get_status()
            for name, breaker in self.breakers.items()
        }

    def reset_all(self):
        """Reset all circuit breakers"""
        for breaker in self.breakers.values():
            breaker._close_circuit()

# Global circuit breaker registry
circuit_breaker_registry = CircuitBreakerRegistry()

# Convenience function to create circuit breakers
def create_circuit_breaker(name: str, **kwargs) -> CircuitBreaker:
    """Create a new circuit breaker"""
    return circuit_breaker_registry.get_or_create(name, **kwargs)

# Default circuit breaker instance
default_circuit_breaker = CircuitBreaker(name="default")