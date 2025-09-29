"""
Queue Manager for DevAgent
Handles task submission, monitoring, and coordination
"""

import os
import json
import logging
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from uuid import uuid4

from backend.coordinator.queue.celery.celery_config import celery_app
from backend.coordinator.queue.tasks.agent_tasks import (
    execute_autogen_agent,
    execute_crewai_agent,
    execute_langgraph_agent,
    execute_hybrid_agent,
    get_execution_status,
    retry_failed_execution
)
import redis

logger = logging.getLogger(__name__)

class QueueManager:
    """Manages task queue operations for DevAgent"""

    def __init__(self):
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'redis-master'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            password=os.getenv('REDIS_PASSWORD', 'devagent123'),
            decode_responses=True
        )

        # Task mapping
        self.task_mapping = {
            'autogen': execute_autogen_agent,
            'crewai': execute_crewai_agent,
            'langgraph': execute_langgraph_agent,
            'hybrid': execute_hybrid_agent
        }

    async def submit_execution(self, tenant_id: str, project_id: str,
                             agent_type: str, prompt: str,
                             technologies: List[str], complexity: str,
                             **kwargs) -> Dict[str, Any]:
        """Submit a new agent execution to the queue"""

        execution_id = str(uuid4())

        # Create execution metadata
        execution_data = {
            'execution_id': execution_id,
            'tenant_id': tenant_id,
            'project_id': project_id,
            'agent_type': agent_type,
            'prompt': prompt,
            'technologies': technologies,
            'complexity': complexity,
            'status': 'pending',
            'submitted_at': datetime.utcnow().isoformat(),
            'started_at': None,
            'completed_at': None,
            'result': None,
            'error': None,
            'retry_count': 0,
            **kwargs
        }

        # Store in Redis
        execution_key = f"execution:{tenant_id}:{execution_id}"
        self.redis_client.set(execution_key, json.dumps(execution_data))

        # Determine queue priority
        queue_name = self._get_queue_for_complexity(complexity)

        try:
            # Get appropriate task
            task = self.task_mapping.get(agent_type.lower())
            if not task:
                raise ValueError(f"Unknown agent type: {agent_type}")

            # Submit task to queue
            task_result = task.apply_async(
                args=[tenant_id, execution_id, prompt, technologies, complexity],
                queue=queue_name,
                task_id=execution_id
            )

            # Update execution data with task ID
            execution_data['celery_task_id'] = task_result.id
            self.redis_client.set(execution_key, json.dumps(execution_data))

            logger.info(f"Submitted execution {execution_id} for tenant {tenant_id}")

            return {
                'execution_id': execution_id,
                'status': 'queued',
                'estimated_time': self._estimate_execution_time(complexity),
                'queue_position': self._get_queue_position(queue_name)
            }

        except Exception as e:
            logger.error(f"Failed to submit execution for tenant {tenant_id}: {e}")

            # Update execution status to failed
            execution_data['status'] = 'failed'
            execution_data['error'] = str(e)
            execution_data['completed_at'] = datetime.utcnow().isoformat()
            self.redis_client.set(execution_key, json.dumps(execution_data))

            raise

    async def get_execution_result(self, tenant_id: str, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get execution result from cache or queue"""

        # Try cache first
        cached_result = get_execution_status.apply_async(args=[tenant_id, execution_id]).get(timeout=5)
        if cached_result:
            return cached_result

        # Check execution metadata
        execution_key = f"execution:{tenant_id}:{execution_id}"
        execution_data = self.redis_client.get(execution_key)

        if not execution_data:
            return None

        execution_info = json.loads(execution_data)

        # Check Celery task status if still running
        if execution_info.get('celery_task_id'):
            try:
                task_result = celery_app.AsyncResult(execution_info['celery_task_id'])

                if task_result.state == 'PENDING':
                    execution_info['status'] = 'queued'
                elif task_result.state == 'PROGRESS':
                    execution_info['status'] = 'running'
                elif task_result.state == 'SUCCESS':
                    execution_info['status'] = 'completed'
                    execution_info['result'] = task_result.result
                    execution_info['completed_at'] = datetime.utcnow().isoformat()
                elif task_result.state == 'FAILURE':
                    execution_info['status'] = 'failed'
                    execution_info['error'] = str(task_result.info)
                    execution_info['completed_at'] = datetime.utcnow().isoformat()

                # Update cache
                self.redis_client.set(execution_key, json.dumps(execution_info))

            except Exception as e:
                logger.warning(f"Failed to get task status for {execution_id}: {e}")

        return execution_info

    async def cancel_execution(self, tenant_id: str, execution_id: str) -> bool:
        """Cancel a running execution"""

        execution_key = f"execution:{tenant_id}:{execution_id}"
        execution_data = self.redis_client.get(execution_key)

        if not execution_data:
            return False

        execution_info = json.loads(execution_data)

        if execution_info.get('celery_task_id'):
            try:
                task_result = celery_app.AsyncResult(execution_info['celery_task_id'])
                task_result.revoke(terminate=True)

                # Update status
                execution_info['status'] = 'cancelled'
                execution_info['completed_at'] = datetime.utcnow().isoformat()
                self.redis_client.set(execution_key, json.dumps(execution_info))

                logger.info(f"Cancelled execution {execution_id} for tenant {tenant_id}")
                return True

            except Exception as e:
                logger.error(f"Failed to cancel execution {execution_id}: {e}")

        return False

    async def retry_execution(self, tenant_id: str, execution_id: str) -> Dict[str, Any]:
        """Retry a failed execution"""

        execution_key = f"execution:{tenant_id}:{execution_id}"
        execution_data = self.redis_client.get(execution_key)

        if not execution_data:
            raise ValueError(f"Execution {execution_id} not found")

        execution_info = json.loads(execution_data)

        if execution_info['status'] != 'failed':
            raise ValueError(f"Execution {execution_id} is not in failed state")

        # Increment retry count
        execution_info['retry_count'] += 1
        execution_info['status'] = 'retrying'

        # Reset timestamps
        execution_info['started_at'] = None
        execution_info['completed_at'] = None
        execution_info['error'] = None

        self.redis_client.set(execution_key, json.dumps(execution_info))

        # Submit retry
        retry_result = retry_failed_execution.apply_async(
            args=[
                tenant_id, execution_id, execution_info['agent_type'],
                execution_info['prompt'], execution_info['technologies'],
                execution_info['complexity'], execution_info['retry_count']
            ],
            queue='high_priority'
        )

        execution_info['celery_task_id'] = retry_result.id
        self.redis_client.set(execution_key, json.dumps(execution_info))

        logger.info(f"Retrying execution {execution_id} for tenant {tenant_id} (attempt {execution_info['retry_count']})")

        return {
            'execution_id': execution_id,
            'status': 'retrying',
            'retry_attempt': execution_info['retry_count']
        }

    async def list_tenant_executions(self, tenant_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """List all executions for a tenant"""

        executions = []
        pattern = f"execution:{tenant_id}:*"

        for key in self.redis_client.scan_iter(pattern):
            execution_data = self.redis_client.get(key)
            if execution_data:
                executions.append(json.loads(execution_data))

        # Sort by submission time (newest first)
        executions.sort(key=lambda x: x.get('submitted_at', ''), reverse=True)

        return executions[:limit]

    def _get_queue_for_complexity(self, complexity: str) -> str:
        """Determine queue based on complexity"""
        if complexity in ['simple', 'moderate']:
            return 'agent_executions'
        elif complexity == 'advanced':
            return 'high_priority'
        else:  # complex
            return 'high_priority'

    def _estimate_execution_time(self, complexity: str) -> str:
        """Estimate execution time based on complexity"""
        estimates = {
            'simple': '10-30 minutes',
            'moderate': '30-60 minutes',
            'advanced': '60-120 minutes',
            'complex': '120-240 minutes'
        }
        return estimates.get(complexity, '60-120 minutes')

    def _get_queue_position(self, queue_name: str) -> int:
        """Get approximate queue position (simplified)"""
        try:
            inspect = celery_app.control.inspect()
            active_tasks = inspect.active()
            scheduled_tasks = inspect.scheduled()

            # Count tasks in the specified queue
            queue_count = 0
            for worker, tasks in active_tasks.items():
                queue_count += len([t for t in tasks if t.get('delivery_info', {}).get('routing_key') == queue_name])

            return queue_count + 1  # +1 for the current task

        except Exception:
            return 1  # Default to first in queue

    async def get_queue_stats(self) -> Dict[str, Any]:
        """Get queue statistics"""
        try:
            inspect = celery_app.control.inspect()

            stats = {
                'timestamp': datetime.utcnow().isoformat(),
                'workers': {},
                'queues': {
                    'agent_executions': {'active': 0, 'scheduled': 0},
                    'high_priority': {'active': 0, 'scheduled': 0},
                    'low_priority': {'active': 0, 'scheduled': 0},
                    'cleanup': {'active': 0, 'scheduled': 0}
                }
            }

            # Get worker stats
            worker_stats = inspect.stats()
            if worker_stats:
                stats['workers'] = worker_stats

            # Count tasks per queue
            active_tasks = inspect.active()
            scheduled_tasks = inspect.scheduled()

            for worker, tasks in active_tasks.items():
                for task in tasks:
                    queue = task.get('delivery_info', {}).get('routing_key', 'agent_executions')
                    if queue in stats['queues']:
                        stats['queues'][queue]['active'] += 1

            for worker, tasks in scheduled_tasks.items():
                for task in tasks:
                    queue = task.get('delivery_info', {}).get('routing_key', 'agent_executions')
                    if queue in stats['queues']:
                        stats['queues'][queue]['scheduled'] += 1

            return stats

        except Exception as e:
            logger.error(f"Failed to get queue stats: {e}")
            return {'error': str(e)}

# Global queue manager instance
queue_manager = QueueManager()