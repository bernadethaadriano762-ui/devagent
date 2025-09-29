"""
API Routes for Agent Execution Service
REST API endpoints for managing agent executions
"""

import os
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field
import jwt

from devagent.services.agent_execution.controllers.pod_manager import pod_manager
from devagent.queue.tasks.queue_manager import queue_manager

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/api/agent-executions", tags=["agent-executions"])

# Pydantic models
class ExecutionRequest(BaseModel):
    tenant_id: str = Field(..., description="Tenant identifier")
    project_id: str = Field(..., description="Project identifier")
    agent_type: str = Field(..., description="Type of agent (autogen, crewai, langgraph, hybrid)")
    prompt: str = Field(..., description="Execution prompt/instruction")
    technologies: List[str] = Field(default_factory=list, description="Required technologies")
    complexity: str = Field("moderate", description="Complexity level")
    timeout: Optional[int] = Field(None, description="Execution timeout in seconds")
    resource_requirements: Optional[Dict[str, Any]] = Field(None, description="Resource requirements")

class ExecutionResponse(BaseModel):
    execution_id: str
    status: str
    estimated_time: str
    queue_position: int

class ExecutionStatus(BaseModel):
    execution_id: str
    tenant_id: str
    project_id: str
    agent_type: str
    status: str
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]
    result: Optional[Dict[str, Any]]
    error: Optional[str]
    logs: List[str] = Field(default_factory=list)

class ResourceUsage(BaseModel):
    pods: Dict[str, int]
    cpu_usage: float
    memory_usage: float
    executions: Dict[str, int]

# Authentication dependency
def get_current_tenant(token: str) -> str:
    """Extract tenant ID from JWT token"""
    try:
        payload = jwt.decode(token, os.getenv('JWT_SECRET', 'devagent-secret'), algorithms=['HS256'])
        return payload.get('tenant_id')
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# Routes
@router.post("/", response_model=ExecutionResponse)
async def create_execution(
    request: ExecutionRequest,
    background_tasks: BackgroundTasks
) -> ExecutionResponse:
    """Create a new agent execution"""

    try:
        # Validate agent type
        valid_types = ['autogen', 'crewai', 'langgraph', 'hybrid']
        if request.agent_type not in valid_types:
            raise HTTPException(status_code=400, detail=f"Invalid agent type. Must be one of: {valid_types}")

        # Validate complexity
        valid_complexities = ['simple', 'moderate', 'advanced', 'complex']
        if request.complexity not in valid_complexities:
            raise HTTPException(status_code=400, detail=f"Invalid complexity. Must be one of: {valid_complexities}")

        # Submit to queue
        result = await queue_manager.submit_execution(
            tenant_id=request.tenant_id,
            project_id=request.project_id,
            agent_type=request.agent_type,
            prompt=request.prompt,
            technologies=request.technologies,
            complexity=request.complexity
        )

        # Create Kubernetes job in background
        background_tasks.add_task(
            pod_manager.create_execution_job,
            tenant_id=request.tenant_id,
            execution_id=result['execution_id'],
            agent_type=request.agent_type,
            resource_requirements=request.resource_requirements or {}
        )

        return ExecutionResponse(**result)

    except Exception as e:
        logger.error(f"Failed to create execution: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{execution_id}", response_model=ExecutionStatus)
async def get_execution_status(
    execution_id: str,
    tenant_id: str
) -> ExecutionStatus:
    """Get execution status"""

    try:
        # Try queue manager first (for real-time status)
        status = await queue_manager.get_execution_result(tenant_id, execution_id)

        if not status:
            # Try pod manager (for detailed pod-level status)
            status = await pod_manager.get_execution_status(tenant_id, execution_id)

        if not status:
            raise HTTPException(status_code=404, detail="Execution not found")

        return ExecutionStatus(**status)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get execution status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tenant/{tenant_id}", response_model=List[ExecutionStatus])
async def list_tenant_executions(
    tenant_id: str,
    limit: int = 50,
    status: Optional[str] = None
) -> List[ExecutionStatus]:
    """List executions for a tenant"""

    try:
        executions = []

        # Get from queue manager
        queue_executions = await queue_manager.list_tenant_executions(tenant_id, limit)
        executions.extend(queue_executions)

        # Filter by status if specified
        if status:
            executions = [e for e in executions if e.get('status') == status]

        return [ExecutionStatus(**exec) for exec in executions[:limit]]

    except Exception as e:
        logger.error(f"Failed to list tenant executions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{execution_id}")
async def cancel_execution(
    execution_id: str,
    tenant_id: str
) -> Dict[str, str]:
    """Cancel an execution"""

    try:
        # Try queue manager first
        cancelled = await queue_manager.cancel_execution(tenant_id, execution_id)

        if not cancelled:
            # Try pod manager
            cancelled = await pod_manager.cancel_execution(tenant_id, execution_id)

        if not cancelled:
            raise HTTPException(status_code=404, detail="Execution not found or cannot be cancelled")

        return {"message": "Execution cancelled successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel execution: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/{execution_id}/retry")
async def retry_execution(
    execution_id: str,
    tenant_id: str,
    background_tasks: BackgroundTasks
) -> Dict[str, Any]:
    """Retry a failed execution"""

    try:
        result = await queue_manager.retry_execution(tenant_id, execution_id)

        # Create new Kubernetes job
        background_tasks.add_task(
            pod_manager.create_execution_job,
            tenant_id=tenant_id,
            execution_id=result['execution_id'],
            agent_type=result.get('agent_type', 'hybrid'),
            resource_requirements={}
        )

        return result

    except Exception as e:
        logger.error(f"Failed to retry execution: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/resources/{tenant_id}", response_model=ResourceUsage)
async def get_tenant_resources(
    tenant_id: str
) -> ResourceUsage:
    """Get resource usage for a tenant"""

    try:
        usage = await pod_manager.get_tenant_resource_usage(tenant_id)
        return ResourceUsage(**usage)

    except Exception as e:
        logger.error(f"Failed to get tenant resources: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/scale/{replicas}")
async def scale_workers(
    replicas: int
) -> Dict[str, str]:
    """Scale the worker pool (admin only)"""

    try:
        if replicas < 1 or replicas > 50:
            raise HTTPException(status_code=400, detail="Replicas must be between 1 and 50")

        success = await pod_manager.scale_worker_pool(replicas)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to scale worker pool")

        return {"message": f"Worker pool scaled to {replicas} replicas"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to scale workers: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check() -> Dict[str, str]:
    """Service health check"""

    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "agent-execution"
    }

@router.get("/stats")
async def get_system_stats() -> Dict[str, Any]:
    """Get system-wide execution statistics"""

    try:
        # Get queue stats
        queue_stats = await queue_manager.get_queue_stats()

        # Get active executions count
        active_count = len(pod_manager.active_executions)

        return {
            "timestamp": datetime.utcnow().isoformat(),
            "active_executions": active_count,
            "queue_stats": queue_stats,
            "workers": queue_stats.get('workers', {}),
            "queues": queue_stats.get('queues', {})
        }

    except Exception as e:
        logger.error(f"Failed to get system stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))