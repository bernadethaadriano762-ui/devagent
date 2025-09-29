# DevAgent Task Queue System

This directory implements a comprehensive task queue system using RabbitMQ and Redis for asynchronous processing of AI agent executions.

## Architecture

The queue system consists of:

- **RabbitMQ**: Message broker for task distribution and queuing
- **Redis**: Result backend and caching layer
- **Celery**: Task queue framework with worker management
- **Queue Manager**: High-level API for task submission and monitoring

## Components

### RabbitMQ (`rabbitmq/`)
- **Cluster**: 3-node RabbitMQ cluster with HA
- **Queues**: Separate queues for different priorities
- **Management**: Web UI for monitoring and management
- **Prometheus**: Metrics export for monitoring

### Redis (`redis/`)
- **Master-Slave**: Redis with persistence and replication
- **Caching**: Execution results and session storage
- **Pub/Sub**: Real-time notifications (future use)

### Celery (`celery/`)
- **Workers**: Scalable worker pool for task execution
- **Beat**: Periodic task scheduler
- **Flower**: Web-based monitoring interface
- **Routing**: Priority-based task routing

### Tasks (`tasks/`)
- **Agent Tasks**: AI agent execution tasks
- **Queue Manager**: High-level queue operations
- **Background Jobs**: Cleanup and maintenance tasks

## Queue Types

### Priority Queues
1. **high_priority**: Complex agent executions, retries
2. **agent_executions**: Standard agent workflows
3. **low_priority**: Background tasks, cleanup
4. **cleanup**: Maintenance and cleanup operations

### Task Types
- `execute_autogen_agent`: AutoGen framework execution
- `execute_crewai_agent`: CrewAI framework execution
- `execute_langgraph_agent`: LangGraph framework execution
- `execute_hybrid_agent`: Multi-framework execution
- `cleanup_workspace`: Workspace cleanup
- `health_check`: System health monitoring

## Quick Start

### 1. Deploy RabbitMQ

```bash
kubectl apply -f rabbitmq/rabbitmq-deployment.yaml
```

### 2. Deploy Redis

```bash
kubectl apply -f redis/redis-deployment.yaml
```

### 3. Deploy Celery Workers

```bash
kubectl apply -f celery/celery-worker-deployment.yaml
```

### 4. Verify Deployment

```bash
# Check RabbitMQ
kubectl get pods -n devagent-system -l app=rabbitmq

# Check Redis
kubectl get pods -n devagent-system -l app=redis

# Check Celery workers
kubectl get pods -n devagent-system -l app=celery-worker
```

## Usage

### Submit Agent Execution

```python
from devagent.queue.tasks.queue_manager import queue_manager

# Submit execution
result = await queue_manager.submit_execution(
    tenant_id="user-123",
    project_id="project-456",
    agent_type="hybrid",
    prompt="Create a React dashboard with real-time data",
    technologies=["react", "typescript", "websocket"],
    complexity="advanced"
)

print(f"Execution submitted: {result['execution_id']}")
```

### Check Execution Status

```python
# Get execution result
status = await queue_manager.get_execution_result("user-123", execution_id)

if status['status'] == 'completed':
    print("Execution completed:", status['result'])
elif status['status'] == 'failed':
    print("Execution failed:", status['error'])
```

### List Tenant Executions

```python
# Get recent executions for tenant
executions = await queue_manager.list_tenant_executions("user-123", limit=10)

for exec in executions:
    print(f"{exec['execution_id']}: {exec['status']} - {exec['agent_type']}")
```

## Monitoring

### Celery Flower

```bash
# Port forward Flower UI
kubectl port-forward -n devagent-system svc/celery-flower 5555:5555
# Open http://localhost:5555
```

### Queue Statistics

```python
# Get queue statistics
stats = await queue_manager.get_queue_stats()

for queue_name, queue_stats in stats['queues'].items():
    print(f"{queue_name}: {queue_stats['active']} active, {queue_stats['scheduled']} scheduled")
```

### Health Checks

```python
from devagent.queue.tasks.agent_tasks import health_check

# Manual health check
health = health_check.apply_async().get(timeout=10)
print("System health:", health['overall_healthy'])
```

## Configuration

### Environment Variables

```bash
# RabbitMQ
CELERY_BROKER_URL=amqp://devagent:devagent123@rabbitmq:5672/devagent

# Redis
CELERY_RESULT_BACKEND=redis://:devagent123@redis-master:6379/0
REDIS_HOST=redis-master
REDIS_PORT=6379
REDIS_PASSWORD=devagent123

# API Keys
OPENROUTER_API_KEY=your-openrouter-key
TAVILY_API_KEY=your-tavily-key
```

### Queue Routing

Tasks are automatically routed based on:

- **Complexity**: Simple/moderate → `agent_executions`, Advanced/complex → `high_priority`
- **Type**: Cleanup tasks → `cleanup`, Retries → `high_priority`

## Scaling

### Horizontal Scaling

```yaml
# Scale Celery workers
kubectl scale deployment celery-worker --replicas=10 -n devagent-system
```

### Vertical Scaling

```yaml
# Increase worker resources
resources:
  requests:
    cpu: 1000m
    memory: 2Gi
  limits:
    cpu: 2000m
    memory: 4Gi
```

### Queue Partitioning

For high-throughput scenarios, create additional queues:

```python
# Add new queue configuration
task_queues=(
    Queue('gpu_tasks', Exchange('agent_executions'), routing_key='gpu_tasks'),
    # ... existing queues
)
```

## Error Handling

### Automatic Retries

Tasks are configured with automatic retry logic:

```python
@celery_app.task(bind=True, autoretry_for=(Exception,), retry_kwargs={'max_retries': 3})
def execute_autogen_agent(self, tenant_id, execution_id, prompt, technologies, complexity):
    # Task implementation
    pass
```

### Manual Retry

```python
# Retry failed execution
await queue_manager.retry_execution("user-123", execution_id)
```

### Cancellation

```python
# Cancel running execution
cancelled = await queue_manager.cancel_execution("user-123", execution_id)
```

## Security

### Network Policies

RabbitMQ and Redis are protected by network policies:

- Only DevAgent system components can access
- TLS encryption for inter-service communication
- Service mesh integration with Istio

### Authentication

- RabbitMQ: Username/password authentication
- Redis: Password authentication
- API Keys: Securely stored in Kubernetes secrets

### Resource Isolation

- Tenant-specific execution contexts
- Resource quotas per worker
- Rate limiting and throttling

## Backup and Recovery

### RabbitMQ Persistence

RabbitMQ data is persisted to persistent volumes:

```yaml
volumeClaimTemplates:
- metadata:
    name: data
  spec:
    accessModes: ["ReadWriteOnce"]
    storageClassName: tenant-storage
    resources:
      requests:
        storage: 50Gi
```

### Redis Persistence

Redis data is persisted with RDB snapshots:

```yaml
# Redis configuration
save 900 1
save 300 10
save 60 10000
```

### Task Recovery

Failed tasks can be recovered via:

1. Automatic retries (up to 3 attempts)
2. Manual retry API
3. Dead letter queues for failed tasks

## Troubleshooting

### Common Issues

1. **Tasks not being processed**
   ```bash
   # Check worker status
   kubectl logs -n devagent-system deployment/celery-worker

   # Check RabbitMQ connections
   kubectl exec -n devagent-system -it rabbitmq-0 -- rabbitmqctl list_connections
   ```

2. **High queue backlog**
   ```bash
   # Scale workers
   kubectl scale deployment celery-worker --replicas=15 -n devagent-system

   # Check queue lengths
   kubectl exec -n devagent-system -it rabbitmq-0 -- rabbitmqctl list_queues
   ```

3. **Memory issues**
   ```bash
   # Check worker memory usage
   kubectl top pods -n devagent-system -l app=celery-worker

   # Restart workers
   kubectl rollout restart deployment/celery-worker -n devagent-system
   ```

### Debug Commands

```bash
# Check queue status
celery -A devagent.queue.celery.celery_config inspect active

# Check worker stats
celery -A devagent.queue.celery.celery_config inspect stats

# Purge queues (emergency)
celery -A devagent.queue.celery.celery_config purge

# Monitor tasks in real-time
celery -A devagent.queue.celery.celery_config events
```

## Development

### Running Locally

```bash
# Start Redis
redis-server --port 6379 --requirepass devagent123

# Start RabbitMQ
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 \
  -e RABBITMQ_DEFAULT_USER=devagent \
  -e RABBITMQ_DEFAULT_PASS=devagent123 \
  rabbitmq:3-management

# Run Celery worker
celery -A devagent.queue.celery.celery_config worker --loglevel=info
```

### Testing

```python
# Submit test task
from devagent.queue.tasks.agent_tasks import execute_autogen_agent

result = execute_autogen_agent.apply_async(
    args=["test-tenant", "test-exec", "Hello world", ["python"], "simple"]
)
print("Task result:", result.get(timeout=60))
```

### Adding New Tasks

1. Define task in `tasks/agent_tasks.py`
2. Add to `celery_config.py` routing
3. Update `queue_manager.py` if needed
4. Add to Kubernetes deployment

This queue system provides reliable, scalable, and secure asynchronous processing for DevAgent's AI agent executions.