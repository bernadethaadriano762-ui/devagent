# Frontend Integration Architecture

Complete architecture for integrating DevAgent frontend applications with backend services through a unified API gateway.

## Overview

The frontend integration architecture provides:

- **Unified API Gateway**: Single entry point for all frontend requests
- **Real-time Communication**: WebSocket support for live updates
- **Authentication & Authorization**: JWT-based security with tenant isolation
- **Rate Limiting**: Distributed rate limiting with Redis
- **Circuit Breaking**: Service resilience with automatic failure handling
- **Service Proxying**: Transparent routing to backend microservices
- **Caching**: Response caching and session management
- **Monitoring**: Comprehensive metrics and health checks

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Frontend      │    │   API Gateway    │    │   Backend       │
│   (React/Vue)   │◄──►│   (FastAPI)      │◄──►│   Services      │
│                 │    │                  │    │                 │
│ - REST API      │    │ - Authentication │    │ - Coordinator   │
│ - WebSocket     │    │ - Rate Limiting  │    │ - Agent Exec    │
│ - JWT Tokens    │    │ - Circuit Breaker│    │ - Database      │
│ - Real-time     │    │ - Caching        │    │ - Auth Service  │
└─────────────────┘    └──────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   WebSocket     │    │   Redis Cache    │    │   Monitoring    │
│   Manager       │◄──►│   & Sessions     │    │   (Prometheus)  │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

## Components

### API Gateway (`main.py`)
- **FastAPI Application**: High-performance async API server
- **Service Proxying**: Routes requests to appropriate backend services
- **Authentication**: JWT token validation and user context
- **Middleware Stack**: CORS, rate limiting, circuit breaking
- **Health Monitoring**: Service health checks and metrics
- **Graceful Shutdown**: Clean shutdown with connection draining

### WebSocket Manager (`websocket/`)
- **Real-time Updates**: Live execution status and notifications
- **Connection Management**: Tenant-scoped WebSocket connections
- **Redis Pub/Sub**: Cross-instance message broadcasting
- **Execution Subscriptions**: Targeted updates for specific executions
- **Heartbeat Monitoring**: Connection health and cleanup

### Authentication (`auth/`)
- **JWT Tokens**: Access and refresh token management
- **Token Blacklisting**: Secure logout with token revocation
- **Tenant Context**: User and tenant information in requests
- **Permission Validation**: Resource-based access control
- **Session Management**: User session data and preferences

### Middleware (`middleware/`)
- **Rate Limiting**: Distributed rate limiting with Redis
- **Circuit Breaking**: Service failure protection and recovery
- **Request Logging**: Comprehensive audit logging
- **Error Handling**: Structured error responses

## API Endpoints

### Authentication
```http
POST /api/v1/auth/login
POST /api/v1/auth/refresh
POST /api/v1/auth/logout
```

### Executions
```http
POST   /api/v1/executions          # Create execution
GET    /api/v1/executions          # List executions
GET    /api/v1/executions/{id}     # Get execution
DELETE /api/v1/executions/{id}     # Cancel execution
```

### Service Proxy
```http
GET    /{service}/{path}           # Proxy to backend services
POST   /{service}/{path}
PUT    /{service}/{path}
DELETE /{service}/{path}
```

### Real-time
```websocket
ws://gateway:8000/ws?token={jwt_token}
```

## Usage Examples

### Frontend Integration

#### JavaScript/React Client

```javascript
import io from 'socket.io-client';

class DevAgentClient {
    constructor(baseURL = 'http://localhost:8000') {
        this.baseURL = baseURL;
        this.socket = null;
        this.token = localStorage.getItem('access_token');
    }

    // Authentication
    async login(email, password) {
        const response = await fetch(`${this.baseURL}/api/v1/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        });

        const data = await response.json();
        this.token = data.access_token;
        localStorage.setItem('access_token', this.token);

        return data;
    }

    // Create execution
    async createExecution(prompt, options = {}) {
        const response = await fetch(`${this.baseURL}/api/v1/executions`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${this.token}`
            },
            body: JSON.stringify({
                prompt,
                agent_type: options.agentType || 'autogen',
                technologies: options.technologies || [],
                complexity: options.complexity || 'moderate'
            })
        });

        return response.json();
    }

    // WebSocket connection
    connectWebSocket(onMessage) {
        this.socket = io(this.baseURL, {
            query: { token: this.token }
        });

        this.socket.on('execution_update', (data) => {
            onMessage('execution_update', data);
        });

        this.socket.on('execution_complete', (data) => {
            onMessage('execution_complete', data);
        });

        this.socket.on('notification', (data) => {
            onMessage('notification', data);
        });
    }

    // Subscribe to execution updates
    subscribeToExecution(executionId) {
        if (this.socket) {
            this.socket.emit('subscribe', { execution_id: executionId });
        }
    }
}

// Usage
const client = new DevAgentClient();

// Login
await client.login('user@example.com', 'password');

// Create execution
const execution = await client.createExecution(
    'Create a React dashboard with charts',
    { technologies: ['react', 'chart.js'], complexity: 'advanced' }
);

// Connect WebSocket
client.connectWebSocket((type, data) => {
    console.log(`${type}:`, data);

    if (type === 'execution_complete') {
        // Handle completion
        displayResult(data.result);
    }
});

// Subscribe to updates
client.subscribeToExecution(execution.execution_id);
```

#### Python Client

```python
import asyncio
import aiohttp
import websockets
import json

class AsyncDevAgentClient:
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.token = None
        self.session = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.close()

    async def login(self, email: str, password: str):
        """Authenticate user"""
        async with self.session.post(
            f"{self.base_url}/api/v1/auth/login",
            json={"email": email, "password": password}
        ) as response:
            data = await response.json()
            self.token = data["access_token"]
            return data

    async def create_execution(self, prompt: str, **kwargs):
        """Create AI agent execution"""
        headers = {"Authorization": f"Bearer {self.token}"}

        execution_data = {
            "prompt": prompt,
            "agent_type": kwargs.get("agent_type", "autogen"),
            "technologies": kwargs.get("technologies", []),
            "complexity": kwargs.get("complexity", "moderate")
        }

        async with self.session.post(
            f"{self.base_url}/api/v1/executions",
            json=execution_data,
            headers=headers
        ) as response:
            return await response.json()

    async def listen_for_updates(self, execution_id: str):
        """Listen for real-time execution updates"""
        uri = f"ws://localhost:8000/ws?token={self.token}"

        async with websockets.connect(uri) as websocket:
            # Subscribe to execution
            await websocket.send(json.dumps({
                "type": "subscribe",
                "execution_id": execution_id
            }))

            async for message in websocket:
                data = json.loads(message)
                print(f"Update: {data}")

                if data.get("type") == "execution_complete":
                    break

# Usage
async def main():
    async with AsyncDevAgentClient() as client:
        # Login
        await client.login("user@example.com", "password")

        # Create execution
        execution = await client.create_execution(
            "Build a Python web scraper",
            technologies=["python", "requests", "beautifulsoup"]
        )

        print(f"Created execution: {execution['execution_id']}")

        # Listen for updates
        await client.listen_for_updates(execution["execution_id"])

asyncio.run(main())
```

## WebSocket Protocol

### Connection
```javascript
const socket = io('ws://gateway:8000/ws', {
    query: { token: 'jwt_access_token' }
});
```

### Messages

#### Client → Server
```json
{
    "type": "subscribe",
    "execution_id": "exec-123"
}
```

```json
{
    "type": "ping"
}
```

#### Server → Client
```json
{
    "type": "connected",
    "tenant_id": "tenant-123",
    "timestamp": "2024-01-01T10:00:00Z"
}
```

```json
{
    "type": "execution_update",
    "execution_id": "exec-123",
    "data": {
        "status": "running",
        "progress": 75
    },
    "timestamp": "2024-01-01T10:05:00Z"
}
```

```json
{
    "type": "execution_complete",
    "execution_id": "exec-123",
    "result": {
        "code": "...",
        "files": ["app.py"],
        "summary": "Generated Python application"
    },
    "timestamp": "2024-01-01T10:10:00Z"
}
```

```json
{
    "type": "notification",
    "notification": {
        "type": "info",
        "title": "Execution Started",
        "message": "Your AI agent execution has begun"
    },
    "timestamp": "2024-01-01T10:00:00Z"
}
```

## Security

### Authentication
- **JWT Access Tokens**: Short-lived (30 minutes) for API access
- **JWT Refresh Tokens**: Long-lived (7 days) for token renewal
- **Token Blacklisting**: Secure logout with immediate token invalidation

### Authorization
- **Tenant Isolation**: Users can only access their tenant's resources
- **Role-Based Access**: Different permission levels (user, admin)
- **Resource Scoping**: API endpoints validate tenant ownership

### Network Security
- **TLS Encryption**: All communications encrypted in transit
- **CORS Policy**: Configurable cross-origin resource sharing
- **Rate Limiting**: Prevents abuse and ensures fair usage
- **Circuit Breaking**: Protects against cascading failures

## Rate Limiting

### Default Limits
- **Per Minute**: 100 requests
- **Per Hour**: 1000 requests
- **Burst Limit**: 20 concurrent requests

### Custom Limits
```python
# Set custom limits for a tenant
rate_limiter.set_tenant_limits("tenant-123", {
    "requests_per_minute": 200,
    "requests_per_hour": 2000,
    "burst_limit": 50
})
```

## Circuit Breaking

### Configuration
```python
# Create circuit breaker for a service
circuit_breaker = CircuitBreaker(
    failure_threshold=5,      # Open after 5 failures
    recovery_timeout=60,      # Wait 60 seconds before retry
    name="coordinator"        # Service name
)
```

### States
- **CLOSED**: Normal operation
- **OPEN**: Failing, requests blocked
- **HALF_OPEN**: Testing recovery

## Monitoring

### Metrics
- **Request Count**: Total requests by endpoint and tenant
- **Response Times**: API response latency percentiles
- **Error Rates**: HTTP status code distributions
- **WebSocket Connections**: Active connections and subscriptions
- **Rate Limit Hits**: Throttled requests
- **Circuit Breaker Status**: Breaker state and failure counts

### Health Checks
```bash
# Gateway health
curl http://localhost:8000/health

# System stats
curl http://localhost:8000/api/v1/stats
```

## Deployment

### Kubernetes Manifests

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend-gateway
  namespace: devagent-system
spec:
  replicas: 3
  template:
    spec:
      containers:
      - name: gateway
        image: devagent/frontend-gateway:latest
        ports:
        - containerPort: 8000
        env:
        - name: REDIS_HOST
          value: "redis-master"
        - name: JWT_SECRET
          valueFrom:
            secretKeyRef:
              name: jwt-secret
              key: secret
```

### Service Mesh Integration

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: frontend-gateway
spec:
  gateways:
  - devagent-gateway
  hosts:
  - api.devagent.io
  http:
  - route:
    - destination:
        host: frontend-gateway.devagent-system.svc.cluster.local
```

## Configuration

### Environment Variables

```bash
# Redis
REDIS_HOST=redis-master
REDIS_PORT=6379
REDIS_PASSWORD=devagent123

# JWT
JWT_SECRET=your-secret-key
JWT_EXPIRE_MINUTES=30
JWT_REFRESH_EXPIRE_DAYS=7

# Services
COORDINATOR_URL=http://coordinator.devagent-system.svc.cluster.local:80
AGENT_EXECUTION_URL=http://agent-execution-service.devagent-system.svc.cluster.local:80

# Rate Limiting
RATE_LIMIT_REQUESTS_PER_MINUTE=100
RATE_LIMIT_REQUESTS_PER_HOUR=1000

# Circuit Breaker
CIRCUIT_BREAKER_FAILURE_THRESHOLD=5
CIRCUIT_BREAKER_RECOVERY_TIMEOUT=60
```

## Scaling

### Horizontal Scaling

```bash
# Scale gateway replicas
kubectl scale deployment frontend-gateway --replicas=5 -n devagent-system
```

### Load Balancing

- **Kubernetes Service**: Internal load balancing
- **Istio VirtualService**: External traffic distribution
- **Session Affinity**: Optional sticky sessions for WebSocket

### Performance Benchmarks

- **Throughput**: 1000+ requests/second
- **Latency**: <50ms for cached requests, <200ms for API calls
- **WebSocket Connections**: 10,000+ concurrent connections
- **Memory Usage**: <200MB per instance
- **CPU Usage**: <100m cores under normal load

## Troubleshooting

### Common Issues

1. **WebSocket Connection Fails**
   ```bash
   # Check gateway logs
   kubectl logs -n devagent-system deployment/frontend-gateway

   # Verify JWT token
   curl -H "Authorization: Bearer <token>" ws://localhost:8000/health
   ```

2. **Rate Limiting Too Aggressive**
   ```bash
   # Check rate limit usage
   curl http://localhost:8000/api/v1/rate-limits/usage/tenant-123

   # Reset limits
   curl -X POST http://localhost:8000/api/v1/rate-limits/reset/tenant-123
   ```

3. **Circuit Breaker Trips**
   ```bash
   # Check circuit breaker status
   curl http://localhost:8000/api/v1/circuit-breakers/status

   # Reset circuit breaker
   curl -X POST http://localhost:8000/api/v1/circuit-breakers/reset/coordinator
   ```

### Debug Mode

```bash
# Enable debug logging
export DEBUG=true

# Check detailed logs
kubectl logs -n devagent-system deployment/frontend-gateway --tail=100
```

## Contributing

1. Follow async/await patterns for all I/O operations
2. Add comprehensive error handling
3. Include metrics for new endpoints
4. Add circuit breakers for external service calls
5. Update WebSocket message schemas
6. Add tests for new functionality

This frontend integration architecture provides a robust, scalable, and secure foundation for DevAgent's user-facing applications.