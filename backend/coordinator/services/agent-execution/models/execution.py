"""
Execution Models
Pydantic models for agent execution data structures
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, validator

class AgentType(str, Enum):
    """Supported agent types"""
    AUTOGEN = "autogen"
    CREWAI = "crewai"
    LANGGRAPH = "langgraph"
    HYBRID = "hybrid"

class Complexity(str, Enum):
    """Execution complexity levels"""
    SIMPLE = "simple"
    MODERATE = "moderate"
    ADVANCED = "advanced"
    COMPLEX = "complex"

class ExecutionStatus(str, Enum):
    """Execution status values"""
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"

class ResourceRequirements(BaseModel):
    """Resource requirements for execution"""
    cpu: str = Field("500m", description="CPU requirement")
    memory: str = Field("1Gi", description="Memory requirement")
    gpu: Optional[int] = Field(None, description="GPU requirement")

    @validator('cpu')
    def validate_cpu(cls, v):
        """Validate CPU format"""
        if not v.endswith(('m', 'Mi', 'Gi')) and not v.isdigit():
            raise ValueError('CPU must be in format like 500m, 1, 2000m')
        return v

    @validator('memory')
    def validate_memory(cls, v):
        """Validate memory format"""
        if not v.endswith(('Mi', 'Gi', 'Ti')):
            raise ValueError('Memory must be in format like 512Mi, 1Gi, 2Gi')
        return v

class ExecutionRequest(BaseModel):
    """Request model for creating executions"""
    tenant_id: str = Field(..., description="Tenant identifier")
    project_id: str = Field(..., description="Project identifier")
    agent_type: AgentType = Field(..., description="Type of agent to execute")
    prompt: str = Field(..., min_length=1, max_length=10000, description="Execution prompt")
    technologies: List[str] = Field(default_factory=list, description="Required technologies")
    complexity: Complexity = Field(Complexity.MODERATE, description="Complexity level")
    timeout: Optional[int] = Field(None, ge=30, le=3600, description="Timeout in seconds")
    resource_requirements: Optional[ResourceRequirements] = Field(None, description="Resource requirements")
    environment: Optional[Dict[str, str]] = Field(default_factory=dict, description="Environment variables")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")

class ExecutionSpec(BaseModel):
    """Internal execution specification"""
    execution_id: str
    tenant_id: str
    project_id: str
    agent_type: AgentType
    prompt: str
    technologies: List[str]
    complexity: Complexity
    timeout: Optional[int]
    resource_requirements: ResourceRequirements
    environment: Dict[str, str]
    metadata: Dict[str, Any]
    created_at: datetime
    created_by: Optional[str]

class ExecutionResult(BaseModel):
    """Result model for completed executions"""
    execution_id: str
    status: ExecutionStatus
    result: Optional[Dict[str, Any]]
    error: Optional[str]
    logs: List[str]
    metrics: Optional[Dict[str, Any]]
    artifacts: Optional[List[Dict[str, Any]]]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration: Optional[float]  # in seconds

class ExecutionSummary(BaseModel):
    """Summary model for execution listings"""
    execution_id: str
    tenant_id: str
    project_id: str
    agent_type: AgentType
    status: ExecutionStatus
    complexity: Complexity
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration: Optional[float]

class ResourceUsage(BaseModel):
    """Resource usage statistics"""
    pods: Dict[str, int] = Field(default_factory=dict)
    cpu_usage: float = Field(0.0)
    memory_usage: float = Field(0.0)
    gpu_usage: Optional[float] = Field(None)
    executions: Dict[str, int] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class QueueStats(BaseModel):
    """Queue statistics"""
    active: int = Field(0)
    scheduled: int = Field(0)
    failed: int = Field(0)
    retry: int = Field(0)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class SystemStats(BaseModel):
    """System-wide statistics"""
    total_executions: int = Field(0)
    active_executions: int = Field(0)
    completed_today: int = Field(0)
    failed_today: int = Field(0)
    average_duration: Optional[float] = Field(None)
    resource_usage: ResourceUsage
    queue_stats: Dict[str, QueueStats] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class ExecutionLog(BaseModel):
    """Log entry for executions"""
    execution_id: str
    timestamp: datetime
    level: str = Field("INFO")
    message: str
    source: str = Field("agent")  # agent, system, user
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)

class ExecutionEvent(BaseModel):
    """Event model for execution lifecycle events"""
    execution_id: str
    event_type: str  # created, started, completed, failed, cancelled
    timestamp: datetime
    details: Optional[Dict[str, Any]] = Field(default_factory=dict)
    source: str = Field("system")