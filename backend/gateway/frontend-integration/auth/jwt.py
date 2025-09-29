"""
JWT Authentication Handler
Handles JWT token creation, validation, and user context management
"""

import os
import jwt
import time
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import redis
import json

class JWTHandler:
    """Handles JWT token operations"""

    SECRET_KEY = os.getenv('JWT_SECRET', 'devagent-secret-key-change-in-production')
    ALGORITHM = 'HS256'
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv('JWT_EXPIRE_MINUTES', '30'))
    REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv('JWT_REFRESH_EXPIRE_DAYS', '7'))

    def __init__(self):
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'redis-master'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            password=os.getenv('REDIS_PASSWORD', 'devagent123'),
            decode_responses=True
        )

    @classmethod
    def create_access_token(cls, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """Create an access JWT token"""
        to_encode = data.copy()

        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=cls.ACCESS_TOKEN_EXPIRE_MINUTES)

        to_encode.update({
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "access"
        })

        encoded_jwt = jwt.encode(to_encode, cls.SECRET_KEY, algorithm=cls.ALGORITHM)
        return encoded_jwt

    @classmethod
    def create_refresh_token(cls, data: Dict[str, Any]) -> str:
        """Create a refresh JWT token"""
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=cls.REFRESH_TOKEN_EXPIRE_DAYS)

        to_encode.update({
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "refresh"
        })

        encoded_jwt = jwt.encode(to_encode, cls.SECRET_KEY, algorithm=cls.ALGORITHM)
        return encoded_jwt

    @classmethod
    def decode_token(cls, token: str) -> Dict[str, Any]:
        """Decode and validate a JWT token"""
        try:
            payload = jwt.decode(token, cls.SECRET_KEY, algorithms=[cls.ALGORITHM])

            # Check if token is blacklisted
            if cls._is_token_blacklisted(token):
                raise jwt.InvalidTokenError("Token has been revoked")

            return payload

        except jwt.ExpiredSignatureError:
            raise
        except jwt.InvalidTokenError:
            raise

    @classmethod
    def _is_token_blacklisted(cls, token: str) -> bool:
        """Check if token is blacklisted (for logout)"""
        redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'redis-master'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            password=os.getenv('REDIS_PASSWORD', 'devagent123'),
            decode_responses=True
        )

        # Check if token exists in blacklist
        return redis_client.exists(f"blacklist:{token}")

    @classmethod
    def blacklist_token(cls, token: str):
        """Add token to blacklist (logout)"""
        redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'redis-master'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            password=os.getenv('REDIS_PASSWORD', 'devagent123'),
            decode_responses=True
        )

        # Add to blacklist with expiration
        redis_client.setex(f"blacklist:{token}", 86400, "revoked")  # 24 hours

    def generate_token_pair(self, user_data: Dict[str, Any]) -> Dict[str, str]:
        """Generate access and refresh token pair"""
        access_token = self.create_access_token(user_data)
        refresh_token = self.create_refresh_token(user_data)

        # Store refresh token
        self._store_refresh_token(refresh_token, user_data)

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": self.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }

    def refresh_access_token(self, refresh_token: str) -> Optional[Dict[str, str]]:
        """Refresh access token using refresh token"""
        try:
            # Validate refresh token
            payload = self.decode_token(refresh_token)

            if payload.get('type') != 'refresh':
                return None

            # Verify refresh token exists in storage
            if not self._validate_refresh_token(refresh_token, payload):
                return None

            # Remove old refresh token
            self._remove_refresh_token(refresh_token)

            # Create new token pair
            user_data = {
                key: value for key, value in payload.items()
                if key not in ['exp', 'iat', 'type']
            }

            return self.generate_token_pair(user_data)

        except jwt.InvalidTokenError:
            return None

    def _store_refresh_token(self, refresh_token: str, user_data: Dict[str, Any]):
        """Store refresh token in Redis"""
        user_id = user_data.get('user_id')
        tenant_id = user_data.get('tenant_id')

        if user_id and tenant_id:
            key = f"refresh:{tenant_id}:{user_id}"
            self.redis_client.setex(key, 604800, refresh_token)  # 7 days

    def _validate_refresh_token(self, refresh_token: str, payload: Dict[str, Any]) -> bool:
        """Validate refresh token against stored value"""
        user_id = payload.get('user_id')
        tenant_id = payload.get('tenant_id')

        if not user_id or not tenant_id:
            return False

        key = f"refresh:{tenant_id}:{user_id}"
        stored_token = self.redis_client.get(key)

        return stored_token == refresh_token

    def _remove_refresh_token(self, refresh_token: str):
        """Remove refresh token from storage"""
        # Find and remove the token (could be optimized with a reverse index)
        for key in self.redis_client.scan_iter("refresh:*"):
            if self.redis_client.get(key) == refresh_token:
                self.redis_client.delete(key)
                break

    def logout(self, access_token: str, refresh_token: Optional[str] = None):
        """Logout user by blacklisting tokens"""
        # Blacklist access token
        self.blacklist_token(access_token)

        # Remove refresh token
        if refresh_token:
            try:
                payload = jwt.decode(refresh_token, self.SECRET_KEY,
                                   algorithms=[self.ALGORITHM], verify_exp=False)
                self._remove_refresh_token(refresh_token)
            except jwt.InvalidTokenError:
                pass

    def validate_permissions(self, user: Dict[str, Any], resource: str, action: str) -> bool:
        """Validate user permissions for a resource and action"""
        tenant_id = user.get('tenant_id')
        user_id = user.get('user_id')
        role = user.get('role', 'user')

        # Implement permission logic based on your requirements
        # This is a simplified example

        if role == 'admin':
            return True

        if role == 'user':
            # Users can only access their own tenant's resources
            if resource.startswith(f'/tenant/{tenant_id}'):
                return True

            # Users can access public resources
            if resource.startswith('/public'):
                return True

        return False

    def get_user_context(self, user: Dict[str, Any]) -> Dict[str, Any]:
        """Get additional user context from Redis/database"""
        tenant_id = user.get('tenant_id')
        user_id = user.get('user_id')

        if not tenant_id or not user_id:
            return {}

        # Get user session data from Redis
        session_key = f"session:{tenant_id}:{user_id}"
        session_data = self.redis_client.get(session_key)

        if session_data:
            try:
                return json.loads(session_data)
            except json.JSONDecodeError:
                pass

        return {}

    def update_user_context(self, user: Dict[str, Any], context: Dict[str, Any]):
        """Update user context in Redis"""
        tenant_id = user.get('tenant_id')
        user_id = user.get('user_id')

        if tenant_id and user_id:
            session_key = f"session:{tenant_id}:{user_id}"
            self.redis_client.setex(session_key, 3600, json.dumps(context))  # 1 hour

    def get_tenant_limits(self, tenant_id: str) -> Dict[str, Any]:
        """Get tenant rate limits and quotas"""
        # This would typically come from a database
        # For now, return default limits
        return {
            "requests_per_minute": 100,
            "requests_per_hour": 1000,
            "concurrent_executions": 5,
            "storage_limit_gb": 10
        }

    def is_tenant_active(self, tenant_id: str) -> bool:
        """Check if tenant is active"""
        # This would check tenant status in database
        # For now, assume all tenants are active
        return True

    def log_auth_event(self, event_type: str, user: Dict[str, Any], details: Optional[Dict[str, Any]] = None):
        """Log authentication events"""
        event = {
            "event_type": event_type,
            "user_id": user.get('user_id'),
            "tenant_id": user.get('tenant_id'),
            "timestamp": datetime.utcnow().isoformat(),
            "details": details or {}
        }

        # Store in Redis for monitoring
        event_key = f"auth_event:{int(time.time())}"
        self.redis_client.setex(event_key, 86400, json.dumps(event))  # 24 hours

# Global JWT handler instance
jwt_handler = JWTHandler()