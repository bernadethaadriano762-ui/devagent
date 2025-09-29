"""
Frontend Integration Gateway
FastAPI-based API gateway for DevAgent frontend integration
"""

import os
import logging
import asyncio
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional
import time

from fastapi import FastAPI, Request, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import httpx
import jwt
import redis

from backend.gateway.frontend_integration.api.routes import router as api_router
from backend.gateway.frontend_integration.websocket.manager import ws_manager
from backend.gateway.frontend_integration.auth.jwt import JWTHandler
from backend.gateway.frontend_integration.middleware.rate_limiter import RateLimiter
from backend.gateway.frontend_integration.middleware.circuit_breaker import CircuitBreaker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Redis client for caching and sessions
redis_client = redis.Redis(
    host=os.getenv('REDIS_HOST', 'redis-master'),
    port=int(os.getenv('REDIS_PORT', 6379)),
    password=os.getenv('REDIS_PASSWORD', 'devagent123'),
    decode_responses=True
)

# HTTP client for service communication
http_client = httpx.AsyncClient(
    timeout=httpx.Timeout(30.0, connect=10.0),
    limits=httpx.Limits(max_keepalive_connections=100, max_connections=1000)
)

# Lifespan context manager
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""

    logger.info("Starting Frontend Integration Gateway...")

    # Initialize components
    await ws_manager.initialize()
    logger.info("WebSocket manager initialized")

    # Start background tasks
    cleanup_task = asyncio.create_task(cleanup_sessions())
    health_check_task = asyncio.create_task(health_monitor())

    logger.info("Frontend Integration Gateway started successfully")

    yield

    # Shutdown
    logger.info("Shutting down Frontend Integration Gateway...")

    cleanup_task.cancel()
    health_check_task.cancel()
    await ws_manager.shutdown()
    await http_client.aclose()

    try:
        await cleanup_task
        await health_check_task
    except asyncio.CancelledError:
        pass

    logger.info("Frontend Integration Gateway shut down")

# Create FastAPI app
app = FastAPI(
    title="DevAgent Frontend Integration Gateway",
    description="API Gateway for frontend-backend integration with real-time features",
    version="1.0.0",
    lifespan=lifespan
)

# Security
security = HTTPBearer()

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"]  # Configure appropriately for production
)

# Rate limiter
rate_limiter = RateLimiter(redis_client)

# Circuit breaker for service communication
circuit_breaker = CircuitBreaker(
    failure_threshold=5,
    recovery_timeout=60,
    expected_exception=httpx.RequestError
)

# Include routers
app.include_router(api_router, prefix="/api/v1", tags=["api"])

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": str(exc) if os.getenv('DEBUG', 'false').lower() == 'true' else "An error occurred",
            "timestamp": time.time()
        }
    )

# Authentication dependency
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, Any]:
    """Authenticate user from JWT token"""
    try:
        payload = JWTHandler.decode_token(credentials.credentials)
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# Rate limiting dependency
async def rate_limit_check(request: Request, user: Dict[str, Any] = Depends(get_current_user)):
    """Apply rate limiting"""
    tenant_id = user.get('tenant_id', 'anonymous')
    endpoint = request.url.path

    if not await rate_limiter.check_limit(tenant_id, endpoint):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded"
        )

# Service proxy endpoints
SERVICE_ENDPOINTS = {
    'coordinator': os.getenv('COORDINATOR_URL', 'http://coordinator.devagent-system.svc.cluster.local:80'),
    'agent-execution': os.getenv('AGENT_EXECUTION_URL', 'http://agent-execution-service.devagent-system.svc.cluster.local:80'),
    'database': os.getenv('DATABASE_URL', 'http://database.devagent-system.svc.cluster.local:80'),
    'auth': os.getenv('AUTH_URL', 'http://auth.devagent-system.svc.cluster.local:80'),
    'files': os.getenv('FILES_URL', 'http://files.devagent-system.svc.cluster.local:80'),
    'terminal': os.getenv('TERMINAL_URL', 'http://terminal.devagent-system.svc.cluster.local:80'),
}

@app.api_route("/{service}/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_to_service(
    service: str,
    path: str,
    request: Request,
    user: Dict[str, Any] = Depends(get_current_user),
    _: None = Depends(rate_limit_check)
):
    """Proxy requests to backend services"""

    if service not in SERVICE_ENDPOINTS:
        raise HTTPException(status_code=404, detail="Service not found")

    service_url = f"{SERVICE_ENDPOINTS[service]}/{path}"

    # Add tenant context to headers
    headers = dict(request.headers)
    headers['X-Tenant-ID'] = user.get('tenant_id', '')
    headers['X-User-ID'] = user.get('user_id', '')
    headers['Authorization'] = f"Bearer {request.headers.get('Authorization', '')}"

    # Remove hop-by-hop headers
    hop_by_hop_headers = [
        'connection', 'keep-alive', 'proxy-authenticate',
        'proxy-authorization', 'te', 'trailers', 'transfer-encoding', 'upgrade'
    ]
    for header in hop_by_hop_headers:
        headers.pop(header, None)

    try:
        # Use circuit breaker for service calls
        async with circuit_breaker:
            response = await http_client.request(
                method=request.method,
                url=service_url,
                headers=headers,
                content=await request.body(),
                params=request.query_params
            )

            # Cache successful GET responses
            if request.method == "GET" and response.status_code == 200:
                cache_key = f"api:{service}:{path}:{user.get('tenant_id')}"
                redis_client.setex(cache_key, 300, response.text)  # 5 minute cache

            return JSONResponse(
                status_code=response.status_code,
                content=response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text
            )

    except httpx.RequestError as e:
        logger.error(f"Service request failed: {e}")
        raise HTTPException(status_code=503, detail="Service temporarily unavailable")

# WebSocket endpoint for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket, token: str = None):
    """WebSocket endpoint for real-time communication"""
    try:
        # Authenticate WebSocket connection
        if not token:
            await websocket.close(code=1008)  # Policy violation
            return

        user = JWTHandler.decode_token(token)
        tenant_id = user.get('tenant_id')

        if not tenant_id:
            await websocket.close(code=1008)
            return

        # Accept connection
        await websocket.accept()

        # Register connection
        await ws_manager.connect(websocket, tenant_id)

        try:
            # Keep connection alive and handle messages
            while True:
                data = await websocket.receive_json()

                # Handle incoming messages
                if data.get('type') == 'subscribe':
                    execution_id = data.get('execution_id')
                    if execution_id:
                        await ws_manager.subscribe_to_execution(tenant_id, execution_id, websocket)

                elif data.get('type') == 'ping':
                    await websocket.send_json({'type': 'pong', 'timestamp': time.time()})

        except Exception as e:
            logger.error(f"WebSocket error: {e}")
        finally:
            await ws_manager.disconnect(websocket, tenant_id)

    except jwt.InvalidTokenError:
        await websocket.close(code=1008)
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")
        await websocket.close(code=1011)  # Internal error

# Health check endpoint
@app.get("/health")
async def health_check():
    """Gateway health check"""
    return {
        "status": "healthy",
        "service": "frontend-integration-gateway",
        "version": "1.0.0",
        "timestamp": time.time()
    }

# Metrics endpoint
@app.get("/metrics")
async def metrics():
    """Prometheus metrics"""
    # This would integrate with prometheus_client
    return {
        "requests_total": 0,
        "active_connections": len(ws_manager.active_connections),
        "rate_limits_exceeded": 0,
        "circuit_breaker_trips": circuit_breaker.failures
    }

async def cleanup_sessions():
    """Background task to cleanup expired sessions"""
    while True:
        try:
            # Cleanup expired sessions from Redis
            # This would remove old session data and cached responses
            expired_keys = []
            for key in redis_client.scan_iter("session:*"):
                if redis_client.ttl(key) == -1:  # No expiry set
                    # Check if session is old
                    if redis_client.exists(f"{key}:created"):
                        created_time = float(redis_client.get(f"{key}:created"))
                        if time.time() - created_time > 86400:  # 24 hours
                            expired_keys.append(key)
                            expired_keys.append(f"{key}:created")

            if expired_keys:
                redis_client.delete(*expired_keys)
                logger.info(f"Cleaned up {len(expired_keys)//2} expired sessions")

        except Exception as e:
            logger.error(f"Session cleanup error: {e}")

        await asyncio.sleep(3600)  # Run every hour

async def health_monitor():
    """Background task to monitor service health"""
    while True:
        try:
            health_status = {}

            # Check all services
            for service_name, service_url in SERVICE_ENDPOINTS.items():
                try:
                    response = await http_client.get(f"{service_url}/health", timeout=5.0)
                    health_status[service_name] = {
                        "status": "healthy" if response.status_code == 200 else "unhealthy",
                        "response_time": response.elapsed.total_seconds()
                    }
                except Exception as e:
                    health_status[service_name] = {
                        "status": "unhealthy",
                        "error": str(e)
                    }

            # Store health status in Redis
            redis_client.setex("gateway:health", 60, str(health_status))

            # Broadcast health updates to connected clients
            await ws_manager.broadcast_health_status(health_status)

        except Exception as e:
            logger.error(f"Health monitor error: {e}")

        await asyncio.sleep(30)  # Check every 30 seconds

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)),
        reload=os.getenv("DEBUG", "false").lower() == "true",
        log_level="info",
        access_log=True
    )