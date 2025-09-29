"""
API Routes for Frontend Integration Gateway
REST API endpoints for frontend applications
"""

import os
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends, Query, BackgroundTasks
from pydantic import BaseModel, Field

from devagent.gateway.frontend_integration.auth.jwt import jwt_handler, JWTHandler
from devagent.gateway.frontend_integration.websocket.manager import ws_manager

logger = logging.getLogger(__name__)

# Create router
router = APIRouter()

# Pydantic models
class LoginRequest(BaseModel):
    email: str = Field(..., description="User email")
    password: str = Field(..., description="User password")

class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int
    user: Dict[str, Any]

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class ExecutionRequest(BaseModel):
    prompt: str = Field(..., description="AI agent prompt")
    agent_type: str = Field("autogen", description="Type of AI agent")
    technologies: List[str] = Field(default_factory=list, description="Required technologies")
    complexity: str = Field("moderate", description="Execution complexity")
    timeout: Optional[int] = Field(None, description="Execution timeout in seconds")

class ExecutionResponse(BaseModel):
    execution_id: str
    status: str
    estimated_time: str
    message: str

class NotificationRequest(BaseModel):
    type: str = Field(..., description="Notification type")
    title: str = Field(..., description="Notification title")
    message: str = Field(..., description="Notification message")
    data: Optional[Dict[str, Any]] = Field(None, description="Additional data")

# Routes
@router.post("/auth/login", response_model=LoginResponse)
async def login(request: LoginRequest):
    """Authenticate user and return tokens"""
    try:
        # This would typically validate against your auth service
        # For now, return mock data
        user_data = {
            "user_id": "user-123",
            "tenant_id": "tenant-123",
            "email": request.email,
            "role": "user",
            "name": "Test User"
        }

        tokens = jwt_handler.generate_token_pair(user_data)

        return LoginResponse(
            access_token=tokens["access_token"],
            refresh_token=tokens["refresh_token"],
            token_type=tokens["token_type"],
            expires_in=tokens["expires_in"],
            user=user_data
        )

    except Exception as e:
        logger.error(f"Login failed for {request.email}: {e}")
        raise HTTPException(status_code=401, detail="Invalid credentials")

@router.post("/auth/refresh")
async def refresh_token(request: RefreshTokenRequest):
    """Refresh access token using refresh token"""
    try:
        new_tokens = jwt_handler.refresh_access_token(request.refresh_token)

        if not new_tokens:
            raise HTTPException(status_code=401, detail="Invalid refresh token")

        return new_tokens

    except Exception as e:
        logger.error(f"Token refresh failed: {e}")
        raise HTTPException(status_code=401, detail="Token refresh failed")

@router.post("/auth/logout")
async def logout(access_token: str = None, refresh_token: str = None):
    """Logout user by blacklisting tokens"""
    try:
        jwt_handler.logout(access_token, refresh_token)
        return {"message": "Successfully logged out"}

    except Exception as e:
        logger.error(f"Logout failed: {e}")
        raise HTTPException(status_code=500, detail="Logout failed")

@router.post("/executions", response_model=ExecutionResponse)
async def create_execution(
    request: ExecutionRequest,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(JWTHandler.decode_token)
):
    """Create a new AI agent execution"""
    try:
        tenant_id = current_user.get('tenant_id')

        # Prepare execution data
        execution_data = {
            "tenant_id": tenant_id,
            "project_id": f"project-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}",
            "agent_type": request.agent_type,
            "prompt": request.prompt,
            "technologies": request.technologies,
            "complexity": request.complexity,
            "timeout": request.timeout
        }

        # This would call your agent execution service
        # For now, simulate the response
        execution_id = f"exec-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        # Broadcast execution start
        await ws_manager.broadcast_execution_update(tenant_id, {
            "execution_id": execution_id,
            "status": "queued",
            "message": "Execution queued for processing"
        })

        # Start background processing
        background_tasks.add_task(process_execution_background, tenant_id, execution_id, execution_data)

        return ExecutionResponse(
            execution_id=execution_id,
            status="queued",
            estimated_time="5-15 minutes",
            message="Execution has been queued and will start shortly"
        )

    except Exception as e:
        logger.error(f"Failed to create execution: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/executions")
async def list_executions(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Optional[str] = None,
    current_user: Dict[str, Any] = Depends(JWTHandler.decode_token)
):
    """List user executions"""
    try:
        tenant_id = current_user.get('tenant_id')

        # This would query your database for executions
        # For now, return mock data
        executions = [
            {
                "execution_id": f"exec-{i}",
                "status": "completed" if i % 3 == 0 else "running" if i % 3 == 1 else "failed",
                "created_at": datetime.utcnow().isoformat(),
                "agent_type": "autogen",
                "complexity": "moderate"
            } for i in range(min(limit, 10))
        ]

        if status:
            executions = [e for e in executions if e['status'] == status]

        return {
            "executions": executions[offset:offset + limit],
            "total": len(executions),
            "limit": limit,
            "offset": offset
        }

    except Exception as e:
        logger.error(f"Failed to list executions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/executions/{execution_id}")
async def get_execution(
    execution_id: str,
    current_user: Dict[str, Any] = Depends(JWTHandler.decode_token)
):
    """Get execution details"""
    try:
        tenant_id = current_user.get('tenant_id')

        # This would query your database
        # For now, return mock data
        execution = {
            "execution_id": execution_id,
            "tenant_id": tenant_id,
            "status": "completed",
            "created_at": datetime.utcnow().isoformat(),
            "completed_at": datetime.utcnow().isoformat(),
            "result": {
                "code": "console.log('Hello World!');",
                "files": ["app.js"],
                "summary": "Generated a simple Node.js application"
            },
            "logs": [
                "2024-01-01T10:00:00Z - Starting execution",
                "2024-01-01T10:05:00Z - Code generation complete",
                "2024-01-01T10:10:00Z - Execution completed successfully"
            ]
        }

        return execution

    except Exception as e:
        logger.error(f"Failed to get execution {execution_id}: {e}")
        raise HTTPException(status_code=404, detail="Execution not found")

@router.delete("/executions/{execution_id}")
async def cancel_execution(
    execution_id: str,
    current_user: Dict[str, Any] = Depends(JWTHandler.decode_token)
):
    """Cancel a running execution"""
    try:
        tenant_id = current_user.get('tenant_id')

        # This would cancel the execution in your system
        # For now, simulate success
        await ws_manager.broadcast_execution_update(tenant_id, {
            "execution_id": execution_id,
            "status": "cancelled",
            "message": "Execution cancelled by user"
        })

        return {"message": "Execution cancelled successfully"}

    except Exception as e:
        logger.error(f"Failed to cancel execution {execution_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/notifications")
async def send_notification(
    request: NotificationRequest,
    current_user: Dict[str, Any] = Depends(JWTHandler.decode_token)
):
    """Send a notification to the user"""
    try:
        tenant_id = current_user.get('tenant_id')

        notification = {
            "id": f"notif-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            "type": request.type,
            "title": request.title,
            "message": request.message,
            "data": request.data,
            "timestamp": datetime.utcnow().isoformat(),
            "read": False
        }

        # Broadcast notification via WebSocket
        await ws_manager.broadcast_tenant_notification(tenant_id, notification)

        return {"message": "Notification sent successfully", "notification_id": notification["id"]}

    except Exception as e:
        logger.error(f"Failed to send notification: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/stats")
async def get_user_stats(current_user: Dict[str, Any] = Depends(JWTHandler.decode_token)):
    """Get user statistics"""
    try:
        tenant_id = current_user.get('tenant_id')

        # This would aggregate stats from your services
        # For now, return mock data
        stats = {
            "total_executions": 42,
            "successful_executions": 38,
            "failed_executions": 4,
            "running_executions": 2,
            "storage_used_gb": 2.5,
            "api_calls_today": 156,
            "last_activity": datetime.utcnow().isoformat()
        }

        return stats

    except Exception as e:
        logger.error(f"Failed to get user stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    """Gateway health check"""
    return {
        "status": "healthy",
        "service": "frontend-integration-gateway",
        "version": "1.0.0",
        "websocket_connections": len(await ws_manager.get_connection_stats())
    }

# Background task functions
async def process_execution_background(tenant_id: str, execution_id: str, execution_data: Dict[str, Any]):
    """Background task to process execution"""
    try:
        # Update status to running
        await ws_manager.broadcast_execution_update(tenant_id, {
            "execution_id": execution_id,
            "status": "running",
            "message": "Execution started"
        })

        # Simulate processing time
        import asyncio
        await asyncio.sleep(10)  # Simulate 10 seconds of processing

        # Simulate completion
        result = {
            "execution_id": execution_id,
            "status": "completed",
            "result": {
                "code": "print('Hello, DevAgent!')",
                "files": ["main.py"],
                "summary": "Generated a simple Python application"
            }
        }

        await ws_manager.broadcast_execution_complete(tenant_id, execution_id, result)

    except Exception as e:
        logger.error(f"Background execution failed: {e}")

        # Broadcast failure
        await ws_manager.broadcast_execution_update(tenant_id, {
            "execution_id": execution_id,
            "status": "failed",
            "error": str(e)
        })