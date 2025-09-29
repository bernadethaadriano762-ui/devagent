"""
Celery configuration for DevAgent task queue system
"""

import os
from celery import Celery
from kombu import Exchange, Queue

# Celery configuration
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'amqp://devagent:devagent123@rabbitmq:5672/devagent')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://:devagent123@redis-master:6379/0')

# Create Celery app
celery_app = Celery('devagent',
                     broker=CELERY_BROKER_URL,
                     backend=CELERY_RESULT_BACKEND,
                     include=['devagent.tasks.agent_tasks'])

# Celery settings
celery_app.conf.update(
    # Task settings
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,

    # Worker settings
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_max_tasks_per_child=50,
    worker_disable_rate_limits=False,

    # Queue configuration
    task_default_queue='agent_executions',
    task_default_exchange='agent_executions',
    task_default_routing_key='agent_executions',

    # Task queues
    task_queues=(
        Queue('agent_executions', Exchange('agent_executions'), routing_key='agent_executions'),
        Queue('high_priority', Exchange('agent_executions'), routing_key='high_priority'),
        Queue('low_priority', Exchange('agent_executions'), routing_key='low_priority'),
        Queue('cleanup', Exchange('agent_executions'), routing_key='cleanup'),
    ),

    # Task routing
    task_routes={
        'devagent.tasks.agent_tasks.execute_autogen_agent': {'queue': 'agent_executions'},
        'devagent.tasks.agent_tasks.execute_crewai_agent': {'queue': 'agent_executions'},
        'devagent.tasks.agent_tasks.execute_langgraph_agent': {'queue': 'agent_executions'},
        'devagent.tasks.agent_tasks.execute_hybrid_agent': {'queue': 'high_priority'},
        'devagent.tasks.agent_tasks.cleanup_workspace': {'queue': 'cleanup'},
    },

    # Task time limits
    task_time_limit=3600,  # 1 hour
    task_soft_time_limit=3300,  # 55 minutes

    # Result settings
    result_expires=86400,  # 24 hours
    result_cache_max=10000,

    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
    task_ignore_result=False,

    # Beat scheduler (for periodic tasks)
    beat_schedule={
        'cleanup-expired-sessions': {
            'task': 'devagent.tasks.agent_tasks.cleanup_expired_sessions',
            'schedule': 3600.0,  # every hour
        },
        'health-check': {
            'task': 'devagent.tasks.agent_tasks.health_check',
            'schedule': 300.0,  # every 5 minutes
        },
    },
)

# Error handling
@celery_app.task(bind=True, autoretry_for=(Exception,), retry_kwargs={'max_retries': 3})
def retry_task(self, *args, **kwargs):
    """Base task with automatic retry logic"""
    pass

# Custom task class with tenant isolation
class TenantTask(celery_app.Task):
    """Base task class that sets up tenant-specific context"""

    def __init__(self):
        self.tenant_id = None
        self.execution_id = None

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Handle task failure"""
        logger = self.get_logger()
        logger.error(f"Task {task_id} failed for tenant {self.tenant_id}: {exc}")

        # Update execution status in database
        if self.execution_id:
            self._update_execution_status('failed', str(exc))

    def on_success(self, retval, task_id, args, kwargs):
        """Handle task success"""
        logger = self.get_logger()
        logger.info(f"Task {task_id} completed successfully for tenant {self.tenant_id}")

        # Update execution status
        if self.execution_id:
            self._update_execution_status('completed', retval)

    def _update_execution_status(self, status, details):
        """Update execution status in database"""
        # This would integrate with the database to update execution status
        pass

# Export the app
__all__ = ['celery_app', 'TenantTask']