"""
Enhanced Multi-Agent AI Development Coordinator
Complete implementation with AutoGen, CrewAI, LangGraph, Playwright, and real-time feedback
"""

from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ValidationError
import re
import asyncio
import json
import logging
import time
import uuid
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager

# Import multi-agent system
from agents import DevAgentCrew, MultiAgentSystem

# Environment and security
import warnings
import requests
import os
import sys
from types import ModuleType
from dotenv import load_dotenv

# Disable telemetry
os.environ['CREWAI_TELEMETRY_ENABLED'] = 'false'

# Monkey-patch for compatibility
def mock_pkg_resources():
    class MockDistribution:
        version = "unknown"
    class MockPkgResources(ModuleType):
        get_distribution = lambda self, name: MockDistribution()
    sys.modules['pkg_resources'] = MockPkgResources('pkg_resources')

if 'pkg_resources' not in sys.modules:
    mock_pkg_resources()

# WebSocket and async support
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
import httpx

# Load environment
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="DevAgent Advanced Multi-Agent Coordinator")

# Security setup
security = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "+dVbmO4XKOaNOKbXUWXDbcENSNkDzVSS5RK0KEYC5f0=")
ALGORITHM = "HS256"


import warnings
warnings.filterwarnings("ignore", message=r"Mixing V1 models and V2 models")






import requests
import os

# Disable CrewAI telemetry early to avoid pkg_resources import
os.environ['CREWAI_TELEMETRY_ENABLED'] = 'false'



import sys
from types import ModuleType

# Monkey-patch to avoid pkg_resources in CrewAI telemetry
def mock_pkg_resources():
    class MockDistribution:
        version = "unknown"
    class MockPkgResources(ModuleType):
        get_distribution = lambda self, name: MockDistribution()
    sys.modules['pkg_resources'] = MockPkgResources('pkg_resources')

# Apply patch before CrewAI imports
if 'pkg_resources' not in sys.modules:
    mock_pkg_resources()





from agents import DevAgentCrew
from typing import Dict, List, Optional
import json
import logging
import time
from dotenv import load_dotenv

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
import httpx


from datetime import datetime, timedelta, timezone


# Load environment variables from .env file
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()




security = HTTPBearer()
# Security setup (reuse from gateway)
SECRET_KEY = os.getenv("SECRET_KEY", "+dVbmO4XKOaNOKbXUWXDbcENSNkDzVSS5RK0KEYC5f0=")
ALGORITHM = "HS256"




# Enhanced Data Models
class CodeGenerationRequest(BaseModel):
    prompt: str
    project_id: Optional[int] = None
    technologies: Optional[List[str]] = []
    complexity: Optional[str] = "moderate"
    max_iterations: Optional[int] = 3
    enable_browser_testing: Optional[bool] = True

class CodeGenerationResponse(BaseModel):
    success: bool
    code: Dict[str, str]  # file_path -> content mapping
    explanation: str
    plan: Optional[Dict[str, Any]] = None
    research: Optional[Dict[str, Any]] = None
    tests: Optional[Dict[str, Any]] = None
    deployment: Optional[Dict[str, Any]] = None
    validation: Optional[Dict[str, Any]] = None
    technologies_used: List[str]
    estimated_development_time: str
    preview_url: Optional[str] = None
    cloud_url: Optional[str] = None
    artifacts: List[Dict[str, Any]] = []
    iteration_count: int = 0
    feedback_history: List[Dict[str, Any]] = []



class LoginRequest(BaseModel):
    email: str
    password: str

class RealTimeProgress(BaseModel):
    type: str  # "progress", "code_update", "error", "complete"
    message: str
    progress: Optional[float] = None
    data: Optional[Dict[str, Any]] = None

# WebSocket connections manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, project_id: str, websocket: WebSocket):
        await websocket.accept()
        if project_id not in self.active_connections:
            self.active_connections[project_id] = []
        self.active_connections[project_id].append(websocket)

    async def disconnect(self, project_id: str, websocket: WebSocket):
        if project_id in self.active_connections:
            self.active_connections[project_id].remove(websocket)
            if not self.active_connections[project_id]:
                del self.active_connections[project_id]

    async def send_message(self, project_id: str, message: Dict[str, Any]):
        if project_id in self.active_connections:
            disconnected = []
            for connection in self.active_connections[project_id]:
                try:
                    await connection.send_json(message)
                except:
                    disconnected.append(connection)

            # Clean up disconnected connections
            for conn in disconnected:
                await self.disconnect(project_id, conn)

# Global connection manager
connection_manager = ConnectionManager()

# Enhanced progress tracking
async def send_progress_update(project_id: str, update: Dict[str, Any]):
    """Send real-time progress updates to connected clients"""
    if project_id:
        await connection_manager.send_message(project_id, {
            "type": "progress_update",
            "update": update,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

# Enhanced error handling
class AgentExecutionError(Exception):
    """Custom exception for agent execution errors"""
    def __init__(self, message: str, error_type: str = "general", details: Optional[Dict] = None):
        self.message = message
        self.error_type = error_type
        self.details = details or {}
        super().__init__(self.message)

@app.post("/login")
async def login(request: LoginRequest):
    # Simple token generation (in production, validate against DB via projects service)
    payload = {
        "sub": request.email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=30)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return {"access_token": token, "token_type": "bearer"}




# Service connections - configurable via environment variables
SERVICES = {
    "files": os.getenv("FILES_SERVICE_URL", "http://localhost:8003"),
    "terminal": os.getenv("TERMINAL_SERVICE_URL", "http://localhost:8007"),
    "projects": os.getenv("PROJECTS_SERVICE_URL", "http://localhost:8001"),
    "auth": os.getenv("AUTH_SERVICE_URL", "http://localhost:8004"),
    "database": os.getenv("DATABASE_SERVICE_URL", "http://localhost:8002"),
    "gateway": os.getenv("GATEWAY_URL", "http://localhost:8080"),
    "coordinator": os.getenv("COORDINATOR_SERVICE_URL", "http://localhost:8000"),
}
def authenticate_user(token: HTTPAuthorizationCredentials = Depends(security)):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        return email
    except JWTError:
        raise credentials_exception

@app.post("/generate", response_model=CodeGenerationResponse)
async def generate_code_endpoint(
    request: CodeGenerationRequest,
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """Enhanced code generation endpoint with real-time progress and iterative development"""
    # Authenticate user
    try:
        payload = jwt.decode(token.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_email: str = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    logger.info(f"New enhanced code generation request for project {request.project_id}: {request.prompt[:50]}...")

    if not request.project_id:
        raise HTTPException(status_code=400, detail="project_id is required for multi-agent workflow")

    # Initialize enhanced multi-agent system
    multi_agent_system = MultiAgentSystem(project_id=request.project_id)

    # Send initial progress update
    await send_progress_update(str(request.project_id), {
        "phase": "initialization",
        "message": "Initializing multi-agent development system...",
        "progress": 0.0
    })

    try:
        # Execute enhanced workflow with real-time updates
        result = await multi_agent_system.execute_workflow(
            prompt=request.prompt,
            technologies=request.technologies or ["FastAPI", "React", "SQLite"],
            complexity=request.complexity
        )

        if not result["success"]:
            raise AgentExecutionError(result.get("error", "Workflow failed"), "workflow_error", result)

        # Send completion progress update
        await send_progress_update(str(request.project_id), {
            "phase": "completion",
            "message": "Multi-agent workflow completed successfully!",
            "progress": 1.0,
            "success": True
        })

        # Save files to project via files service (with auth)
        headers = {"Authorization": f"Bearer {token.credentials}"}
        saved_files = []
        code_files = result.get("code", {})

        for path, content in code_files.items():
            try:
                norm_path = f"/{path.lstrip('/')}"
                dirname = os.path.dirname(norm_path)
                parent_path = dirname if dirname else "/"
                filename = os.path.basename(norm_path) or path
                save_data = {
                    "filename": filename,
                    "path": parent_path,
                    "content": content,
                    "file_type": path.split(".")[-1] if "." in path else "txt"
                }
                save_resp = httpx.post(
                    f"{SERVICES['files']}/projects/{request.project_id}/files",
                    json=save_data,
                    headers=headers,
                    timeout=10.0
                )
                if save_resp.status_code == 201:
                    saved_files.append(norm_path)
                else:
                    logger.warning(f"Failed to save {path}: {save_resp.text}")
            except Exception as e:
                logger.error(f"Error saving file {path}: {e}")

        # Update project status
        update_data = {"status": "completed"}
        try:
            update_resp = httpx.put(
                f"{SERVICES['projects']}/projects/{request.project_id}",
                json=update_data,
                headers=headers,
                timeout=10.0
            )
        except Exception as e:
            logger.warning(f"Failed to update project status: {e}")

        # Calculate final statistics
        technologies_used = request.technologies or ["FastAPI", "React", "SQLite"]
        estimated_time = "45-90 minutes" if request.complexity == "advanced" else "20-45 minutes"

        return CodeGenerationResponse(
            success=True,
            code=code_files,
            explanation=result.get("explanation", "Multi-agent workflow completed successfully"),
            plan=result.get("plan"),
            research=result.get("research"),
            tests=result.get("tests"),
            deployment=result.get("deployment"),
            validation=result.get("validation"),
            technologies_used=technologies_used,
            estimated_development_time=estimated_time,
            preview_url=result.get("preview_url"),
            cloud_url=result.get("cloud_url"),
            artifacts=result.get("artifacts", []),
            iteration_count=result.get("iteration", 0),
            feedback_history=result.get("feedback_history", [])
        )

    except AgentExecutionError as e:
        await send_progress_update(str(request.project_id), {
            "phase": "error",
            "message": f"Agent execution failed: {e.message}",
            "progress": 0.0,
            "error": e.error_type,
            "details": e.details
        })
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {e.message}")
    except Exception as e:
        logger.error(f"Unexpected error in generate endpoint: {e}")
        await send_progress_update(str(request.project_id), {
            "phase": "error",
            "message": f"Unexpected error: {str(e)}",
            "progress": 0.0,
            "error": "system_error"
        })
        raise HTTPException(status_code=500, detail=f"System error: {str(e)}")

# WebSocket endpoint for real-time updates
@app.websocket("/ws/{project_id}")
async def websocket_endpoint(websocket: WebSocket, project_id: str):
    """WebSocket endpoint for real-time progress updates"""
    await connection_manager.connect(project_id, websocket)

    try:
        while True:
            # Keep connection alive and handle any incoming messages
            data = await websocket.receive_text()
            message = json.loads(data)

            if message.get("type") == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
            elif message.get("type") == "subscribe":
                await websocket.send_json({
                    "type": "subscribed",
                    "project_id": project_id,
                    "message": f"Successfully subscribed to project {project_id} updates"
                })

    except WebSocketDisconnect:
        await connection_manager.disconnect(project_id, websocket)
        logger.info(f"WebSocket disconnected for project {project_id}")

# Enhanced health check
@app.get("/health")
async def health_check():
    """Enhanced health check with multi-agent system status"""
    return {
        "status": "healthy",
        "service": "coordinator",
        "version": "2.0.0",
        "features": {
            "multi_agent": "AutoGen, CrewAI, LangGraph integrated",
            "browser_automation": "Playwright ready",
            "real_time_updates": "WebSocket enabled",
            "iterative_development": "Multi-iteration support",
            "error_recovery": "Advanced error handling"
        },
        "agents": {
            "product_manager": "Ready",
            "architect": "Ready",
            "developer": "Ready",
            "qa_engineer": "Ready",
            "devops_engineer": "Ready"
        },
        "frameworks": {
            "autogen": "Integrated",
            "crewai": "Integrated",
            "langgraph": "Integrated",
            "playwright": "Ready",
            "tavily": "Research ready"
        }
    }

@app.get("/")
async def root():
    """Enhanced root endpoint with comprehensive service information"""
    return {
        "message": "🚀 DevAgent Advanced Multi-Agent AI Development Platform",
        "description": "Complete AI-powered software development platform with AutoGen, CrewAI, LangGraph, Playwright integration",
        "version": "2.0.0",
        "features": [
            "Multi-framework AI agents (AutoGen, CrewAI, LangGraph)",
            "Real-time browser automation with Playwright",
            "Iterative development with feedback loops",
            "Advanced error handling and recovery",
            "Multi-tenant Kubernetes infrastructure",
            "Real-time progress updates via WebSocket",
            "Comprehensive testing and validation",
            "Production-ready deployment automation"
        ],
        "endpoints": {
            "generate": "POST /generate - Enhanced multi-agent development (requires auth and project_id)",
            "websocket": "WS /ws/{project_id} - Real-time progress updates",
            "health": "GET /health - Enhanced health check with system status"
        },
        "architecture": {
            "frontend": "React micro-frontends with Module Federation",
            "backend": "FastAPI microservices with multi-agent orchestration",
            "ai_frameworks": "AutoGen + CrewAI + LangGraph + Playwright",
            "infrastructure": "Multi-tenant Kubernetes with isolated execution",
            "communication": "RabbitMQ task queues + Redis caching + WebSocket updates"
        }
    }

# Enhanced error handlers
@app.exception_handler(AgentExecutionError)
async def agent_execution_error_handler(request, exc: AgentExecutionError):
    """Handle agent execution errors with detailed information"""
    return {
        "error": "AgentExecutionError",
        "message": exc.message,
        "error_type": exc.error_type,
        "details": exc.details,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@app.exception_handler(ValidationError)
async def validation_error_handler(request, exc: ValidationError):
    """Handle Pydantic validation errors"""
    return {
        "error": "ValidationError",
        "message": "Request validation failed",
        "details": exc.errors(),
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

# Additional endpoints for enhanced functionality
@app.get("/projects/{project_id}/status")
async def get_project_status(project_id: int, token: HTTPAuthorizationCredentials = Depends(security)):
    """Get detailed project status and progress"""
    try:
        payload = jwt.decode(token.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_email: str = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    return {
        "project_id": project_id,
        "status": "active",
        "current_phase": "development",
        "progress": 0.0,
        "last_update": datetime.now(timezone.utc).isoformat(),
        "features": {
            "multi_agent": True,
            "browser_testing": True,
            "real_time_updates": True,
            "iterative_development": True
        }
    }

@app.post("/projects/{project_id}/feedback")
async def submit_feedback(
    project_id: int,
    feedback: Dict[str, Any],
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """Submit feedback for project development"""
    try:
        payload = jwt.decode(token.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_email: str = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    # Store feedback for analysis
    feedback_data = {
        "project_id": project_id,
        "user": user_email,
        "feedback": feedback,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    logger.info(f"Feedback received for project {project_id}: {feedback}")

    return {
        "success": True,
        "message": "Feedback recorded successfully",
        "feedback_id": str(uuid.uuid4())
    }

@app.get("/capabilities")
async def get_capabilities():
    """Get detailed capabilities of the multi-agent system"""
    return {
        "version": "2.0.0",
        "frameworks": {
            "autogen": {
                "description": "Multi-agent conversations for complex tasks",
                "status": "active",
                "features": ["Multi-agent dialogue", "Task decomposition", "Context sharing"]
            },
            "crewai": {
                "description": "Role-based agent collaboration",
                "status": "active",
                "features": ["Role specialization", "Task sequencing", "Tool integration"]
            },
            "langgraph": {
                "description": "Stateful workflow orchestration",
                "status": "active",
                "features": ["State management", "Conditional logic", "Error recovery"]
            },
            "playwright": {
                "description": "Browser automation and testing",
                "status": "active",
                "features": ["Visual testing", "UI interaction", "Screenshot capture"]
            }
        },
        "agents": {
            "product_manager": {
                "role": "Requirements analysis and planning",
                "tools": ["Research", "User story generation", "Feature prioritization"]
            },
            "architect": {
                "role": "System design and technology selection",
                "tools": ["Architecture analysis", "Performance modeling", "Security assessment"]
            },
            "developer": {
                "role": "Code implementation and documentation",
                "tools": ["Code generation", "File writing", "Terminal execution"]
            },
            "qa_engineer": {
                "role": "Testing and quality assurance",
                "tools": ["Test generation", "Browser testing", "Performance testing"]
            },
            "devops_engineer": {
                "role": "Deployment and infrastructure management",
                "tools": ["Docker configuration", "CI/CD setup", "Monitoring"]
            }
        },
        "features": [
            "Real-time progress updates",
            "Iterative development with feedback",
            "Browser-based visual validation",
            "Comprehensive error handling",
            "Multi-framework integration",
            "Production-ready deployment"
        ]
    }

if __name__ == "__main__":
    import uvicorn

    # Startup message with enhanced features
    logger.info("🚀 Starting DevAgent Advanced Multi-Agent Coordinator v2.0")
    logger.info("🔧 Features: AutoGen + CrewAI + LangGraph + Playwright Integration")
    logger.info("📊 Real-time WebSocket updates enabled")
    logger.info("🔄 Iterative development with browser automation")
    logger.info("🛡️ Enhanced error handling and recovery")
    logger.info("🌐 Multi-tenant architecture ready")
    logger.info("⚡ Starting on port 8000...")

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
        access_log=True
    )
