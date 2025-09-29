"""
Celery tasks for DevAgent AI execution
"""

import os
import json
import logging
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

from backend.coordinator.queue.celery.celery_config import celery_app, TenantTask
from backend.coordinator.agents import MultiAgentSystem
import redis
import httpx

logger = logging.getLogger(__name__)

# Redis client for caching
redis_client = redis.Redis(
    host=os.getenv('REDIS_HOST', 'redis-master'),
    port=int(os.getenv('REDIS_PORT', 6379)),
    password=os.getenv('REDIS_PASSWORD', 'devagent123'),
    decode_responses=True
)

@celery_app.task(bind=True, base=TenantTask)
def execute_autogen_agent(self, tenant_id: str, execution_id: str, prompt: str,
                         technologies: list, complexity: str, **kwargs) -> Dict[str, Any]:
    """Execute an AutoGen agent workflow"""
    self.tenant_id = tenant_id
    self.execution_id = execution_id

    try:
        # Set up tenant context
        os.environ['TENANT_ID'] = tenant_id
        os.environ['EXECUTION_ID'] = execution_id

        # Initialize agent system
        agent_system = MultiAgentSystem(project_id=execution_id)

        # Execute workflow
        result = asyncio.run(
            agent_system.execute_workflow(prompt, technologies, complexity)
        )

        # Cache result
        cache_key = f"execution:{tenant_id}:{execution_id}"
        redis_client.setex(cache_key, 86400, json.dumps(result))  # 24 hour TTL

        return result

    except Exception as e:
        logger.error(f"AutoGen execution failed for tenant {tenant_id}: {e}")
        raise

@celery_app.task(bind=True, base=TenantTask)
def execute_crewai_agent(self, tenant_id: str, execution_id: str, prompt: str,
                        technologies: list, complexity: str, **kwargs) -> Dict[str, Any]:
    """Execute a CrewAI agent workflow"""
    self.tenant_id = tenant_id
    self.execution_id = execution_id

    try:
        # Set up tenant context
        os.environ['TENANT_ID'] = tenant_id
        os.environ['EXECUTION_ID'] = execution_id

        # Initialize agent system
        agent_system = MultiAgentSystem(project_id=execution_id)

        # Execute workflow
        result = asyncio.run(
            agent_system.execute_workflow(prompt, technologies, complexity)
        )

        # Cache result
        cache_key = f"execution:{tenant_id}:{execution_id}"
        redis_client.setex(cache_key, 86400, json.dumps(result))

        return result

    except Exception as e:
        logger.error(f"CrewAI execution failed for tenant {tenant_id}: {e}")
        raise

@celery_app.task(bind=True, base=TenantTask)
def execute_langgraph_agent(self, tenant_id: str, execution_id: str, prompt: str,
                           technologies: list, complexity: str, **kwargs) -> Dict[str, Any]:
    """Execute a LangGraph agent workflow"""
    self.tenant_id = tenant_id
    self.execution_id = execution_id

    try:
        # Set up tenant context
        os.environ['TENANT_ID'] = tenant_id
        os.environ['EXECUTION_ID'] = execution_id

        # Initialize agent system
        agent_system = MultiAgentSystem(project_id=execution_id)

        # Execute workflow
        result = asyncio.run(
            agent_system.execute_workflow(prompt, technologies, complexity)
        )

        # Cache result
        cache_key = f"execution:{tenant_id}:{execution_id}"
        redis_client.setex(cache_key, 86400, json.dumps(result))

        return result

    except Exception as e:
        logger.error(f"LangGraph execution failed for tenant {tenant_id}: {e}")
        raise

@celery_app.task(bind=True, base=TenantTask)
def execute_hybrid_agent(self, tenant_id: str, execution_id: str, prompt: str,
                        technologies: list, complexity: str, **kwargs) -> Dict[str, Any]:
    """Execute a hybrid multi-framework agent workflow"""
    self.tenant_id = tenant_id
    self.execution_id = execution_id

    try:
        # Set up tenant context
        os.environ['TENANT_ID'] = tenant_id
        os.environ['EXECUTION_ID'] = execution_id

        # Initialize agent system
        agent_system = MultiAgentSystem(project_id=execution_id)

        # Execute hybrid workflow
        result = asyncio.run(
            agent_system.execute_workflow(prompt, technologies, complexity)
        )

        # Cache result
        cache_key = f"execution:{tenant_id}:{execution_id}"
        redis_client.setex(cache_key, 86400, json.dumps(result))

        return result

    except Exception as e:
        logger.error(f"Hybrid execution failed for tenant {tenant_id}: {e}")
        raise

@celery_app.task(bind=True)
def cleanup_workspace(self, tenant_id: str, execution_id: str) -> bool:
    """Clean up workspace after execution"""
    try:
        # Delete temporary files
        workspace_path = f"/tmp/devagent/{tenant_id}/{execution_id}"
        if os.path.exists(workspace_path):
            import shutil
            shutil.rmtree(workspace_path)

        # Clear Redis cache for old executions
        pattern = f"execution:{tenant_id}:*"
        keys = redis_client.keys(pattern)
        if keys:
            redis_client.delete(*keys)

        logger.info(f"Cleaned up workspace for tenant {tenant_id}, execution {execution_id}")
        return True

    except Exception as e:
        logger.error(f"Workspace cleanup failed for tenant {tenant_id}: {e}")
        return False

@celery_app.task(bind=True)
def cleanup_expired_sessions(self) -> int:
    """Clean up expired user sessions"""
    try:
        # Find expired session keys
        expired_keys = []
        for key in redis_client.scan_iter("session:*"):
            # Check if session has expiry
            ttl = redis_client.ttl(key)
            if ttl == -2:  # key doesn't exist
                continue
            elif ttl == -1:  # no expiry set, check age
                # Sessions older than 24 hours are considered expired
                if redis_client.exists(f"{key}:created"):
                    created_timestamp = float(redis_client.get(f"{key}:created"))
                    if datetime.now().timestamp() - created_timestamp > 86400:
                        expired_keys.append(key)
                        expired_keys.append(f"{key}:created")

        # Delete expired keys
        if expired_keys:
            redis_client.delete(*expired_keys)

        logger.info(f"Cleaned up {len(expired_keys)//2} expired sessions")
        return len(expired_keys) // 2

    except Exception as e:
        logger.error(f"Session cleanup failed: {e}")
        return 0

@celery_app.task(bind=True)
def health_check(self) -> Dict[str, Any]:
    """Perform health check on all components"""
    health_status = {
        "timestamp": datetime.utcnow().isoformat(),
        "services": {},
        "overall_healthy": True
    }

    try:
        # Check Redis
        redis_client.ping()
        health_status["services"]["redis"] = {"status": "healthy"}
    except Exception as e:
        health_status["services"]["redis"] = {"status": "unhealthy", "error": str(e)}
        health_status["overall_healthy"] = False

    try:
        # Check RabbitMQ via HTTP API
        response = httpx.get("http://rabbitmq:15672/api/overview",
                           auth=("devagent", "devagent123"), timeout=5)
        if response.status_code == 200:
            health_status["services"]["rabbitmq"] = {"status": "healthy"}
        else:
            health_status["services"]["rabbitmq"] = {"status": "unhealthy"}
            health_status["overall_healthy"] = False
    except Exception as e:
        health_status["services"]["rabbitmq"] = {"status": "unhealthy", "error": str(e)}
        health_status["overall_healthy"] = False

    # Cache health status
    redis_client.setex("health:status", 300, json.dumps(health_status))  # 5 minute TTL

    return health_status

@celery_app.task(bind=True)
def get_execution_status(self, tenant_id: str, execution_id: str) -> Optional[Dict[str, Any]]:
    """Get cached execution status"""
    try:
        cache_key = f"execution:{tenant_id}:{execution_id}"
        cached_result = redis_client.get(cache_key)
        if cached_result:
            return json.loads(cached_result)
        return None
    except Exception as e:
        logger.error(f"Failed to get execution status: {e}")
        return None

@celery_app.task(bind=True)
def retry_failed_execution(self, tenant_id: str, execution_id: str,
                          agent_type: str, prompt: str, technologies: list,
                          complexity: str, retry_count: int = 1) -> Dict[str, Any]:
    """Retry a failed execution"""
    try:
        # Select appropriate task based on agent type
        task_mapping = {
            "autogen": execute_autogen_agent,
            "crewai": execute_crewai_agent,
            "langgraph": execute_langgraph_agent,
            "hybrid": execute_hybrid_agent
        }

        task = task_mapping.get(agent_type.lower())
        if not task:
            raise ValueError(f"Unknown agent type: {agent_type}")

        logger.info(f"Retrying execution {execution_id} for tenant {tenant_id} (attempt {retry_count})")

        # Execute with retry metadata
        return task.apply_async(
            args=[tenant_id, execution_id, prompt, technologies, complexity],
            kwargs={"retry_attempt": retry_count},
            queue="high_priority"
        ).get(timeout=3600)

    except Exception as e:
        logger.error(f"Retry failed for execution {execution_id}: {e}")
        raise