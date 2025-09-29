import os
import re
import subprocess
from fastapi import FastAPI, Request, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
import httpx
import asyncio
import requests
import json
from typing import Dict, List, Set, Optional
from datetime import datetime

app = FastAPI(title="DevAgent API Gateway")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3002"],  # Add 3002 port
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SECRET_KEY = os.getenv("JWT_SECRET", "+dVbmO4XKOaNOKbXUWXDbcENSNkDzVSS5RK0KEYC5f0=")  # Secure JWT secret - must match auth service
ALGORITHM = "HS256"

security = HTTPBearer()

SERVICES = {
    "auth": "http://localhost:8004",
    "coordinator": "http://localhost:8000",

    # Phase 1B Production Services
    "projects": "http://localhost:8001",
    "templates": "http://localhost:8002",
    "files": "http://localhost:8003",
    "settings": "http://localhost:8005",
    "help": "http://localhost:8006",
    "terminal": "http://localhost:8007",
}

def authenticate_user(token: HTTPAuthorizationCredentials = Depends(security)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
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

async def proxy_request(service_url: str, request: Request):
    async with httpx.AsyncClient() as client:
        url = f"{service_url}{request.url.path}"
        if request.url.query:
            url += f"?{request.url.query}"
        body = await request.body()
        headers = {k: v for k, v in request.headers.items() if k.lower() not in ['host']}
        response = await client.request(
            method=request.method,
            url=url,
            content=body,
            headers=headers,
        )
        # Return the JSON content directly
        return response.json()

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "gateway", "version": "1.0.0"}

@app.api_route("/preview/{path:path}", methods=["GET"])
async def preview_proxy(request: Request, path: str):
    # Proxy preview requests to coordinator
    async with httpx.AsyncClient() as client:
        response = await client.get(f"http://localhost:8000/preview/{path}")
        return response.content

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
async def proxy(request: Request, path: str):
    # Public routes - no auth required
    if path.startswith("auth/") or path.startswith("preview/"):
        # Strip the service prefix for auth routes
        original_path = request.url.path
        if path.startswith("auth/"):
            # Remove /auth prefix: /auth/health → /health
            stripped_path = original_path.replace("/auth", "", 1) or "/"
            # Create new URL with stripped path
            base_url = f"{SERVICES['auth']}{stripped_path}"
            query = request.url.query
            if query:
                base_url += f"?{query}"
        else:
            base_url = f"{SERVICES['auth']}{original_path}"
            if request.url.query:
                base_url += f"?{request.url.query}"

        headers = {k: v for k, v in request.headers.items() if k.lower() not in ['host']}
        body = await request.body()

        async with httpx.AsyncClient() as client:
            response = await client.request(
                method=request.method,
                url=base_url,
                content=body,
                headers=headers,
            )
            return response.json()

    # Other service routes remain unchanged...

    # Protected routes require authentication
    credentials = request.headers.get("Authorization")
    if not credentials or not credentials.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authorization header missing")
    token = credentials.split(" ")[1]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    # Phase 1B Routing - Service-specific routes
    if path.startswith("projects/"):
        response = await proxy_request(SERVICES["projects"], request)
        return response
    elif path.startswith("templates/"):
        response = await proxy_request(SERVICES["templates"], request)
        return response
    elif path.startswith("files/") or path.startswith("upload/"):
        response = await proxy_request(SERVICES["files"], request)
        return response
    elif path.startswith("settings/"):
        response = await proxy_request(SERVICES["settings"], request)
        return response
    elif path.startswith("help/"):
        response = await proxy_request(SERVICES["help"], request)
        return response
    elif path.startswith("terminal/"):
        response = await proxy_request(SERVICES["terminal"], request)
        return response
    elif path.startswith("coordinator/"):
        # Route coordinator requests (AI generation)
        response = await proxy_request(SERVICES["coordinator"], request)
        return response

    # Legacy routes - Coordinator (AI generation) routes
    # This handles generate-app and other existing coordinator endpoints
    response = await proxy_request(SERVICES["coordinator"], request)
    return response

@app.get("/preview/health")
async def preview_health_check():
    """Check preview service health"""
    try:
        # Try to detect running ports (basic health check)
        import subprocess
        result = subprocess.run(['lsof', '-i', ':3000'], capture_output=True, text=True, timeout=5)
        available = result.returncode == 0
        return {
            "status": "healthy",
            "service": "preview",
            "port_detection_available": available
        }
    except Exception as e:
        return {
            "status": "healthy",
            "service": "preview",
            "port_detection_available": False,
            "error": str(e)
        }

@app.get("/preview/{project_id}/apps")
async def get_running_apps(project_id: str):
    """Get running applications for a project"""
    try:
        running_apps = []

        # Common development ports to check
        common_ports = [3000, 3001, 8000, 8001, 5173, 4000, 5000, 8080, 9090, 3002, 3003]

        import subprocess
        for port in common_ports:
            try:
                # Check if port is in use
                result = subprocess.run(
                    ['lsof', '-i', f':{port}'],
                    capture_output=True,
                    text=True,
                    timeout=2
                )

                if result.returncode == 0:
                    # Port is in use, check what application
                    lines = result.stdout.split('\n')
                    if len(lines) > 1:
                        running_apps.append({
                            "port": port,
                            "url": f"http://localhost:{port}",
                            "process": lines[1] if len(lines) > 1 else "Unknown",
                            "type": guess_app_type(port),
                            "status": "running"
                        })

            except subprocess.TimeoutExpired:
                continue
            except Exception as e:
                continue

        return {"running_apps": running_apps}

    except Exception as e:
        return {"error": f"Failed to detect running apps: {str(e)}", "running_apps": []}

def guess_app_type(port: int) -> str:
    """Guess application type based on port"""
    port_mappings = {
        3000: "React (Vite/CRA)",
        3001: "React (Vite second instance)",
        5173: "Vite Dev Server",
        8000: "FastAPI/Python",
        8001: "FastAPI/Python (second instance)",
        4000: "Next.js",
        5000: "Flask/Python",
        8080: "Generic/Node.js",
        9090: "Generic/Development"
    }
    return port_mappings.get(port, "Unknown")

def is_port_running(port: int) -> bool:
    """Check if a port is actively listening using lsof"""
    try:
        result = subprocess.run(
            ['lsof', '-i', f':{port}'],
            capture_output=True,
            text=True,
            timeout=2
        )
        return result.returncode == 0
    except Exception:
        return False

@app.get("/preview/proxy/{port}/{path:path}")
async def preview_proxy(port: int, path: str):
    """Proxy preview requests to running applications"""
    try:
        # Check if port is running
        if not is_port_running(port):
            return {
                "error": "Preview not available - port not running",
                "port": port,
                "status": "not_running"
            }

        target_url = f"http://localhost:{port}"
        if path and not path.startswith('/'):
            target_url += f"/{path}"

        async with httpx.AsyncClient() as client:
            response = await client.get(target_url, timeout=30.0)
            return response.text

    except Exception as e:
        return {
            "error": f"Failed to proxy preview: {str(e)}",
            "port": port,
            "target_url": f"http://localhost:{port}/{path}"
        }

# Real-time collaboration system
class CollaborationManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        self.user_presence: Dict[str, Dict[str, any]] = {}

    def add_connection(self, project_id: str, user_id: str, websocket: WebSocket):
        if project_id not in self.active_connections:
            self.active_connections[project_id] = set()

        self.active_connections[project_id].add(websocket)

        # Update user presence
        if project_id not in self.user_presence:
            self.user_presence[project_id] = {}

        self.user_presence[project_id][user_id] = {
            "online": True,
            "last_seen": datetime.utcnow().isoformat(),
            "cursor_position": None
        }

    def remove_connection(self, project_id: str, websocket: WebSocket, user_id: str):
        if project_id in self.active_connections:
            self.active_connections[project_id].discard(websocket)

        # Update user presence
        if project_id in self.user_presence and user_id in self.user_presence[project_id]:
            self.user_presence[project_id][user_id]["online"] = False
            self.user_presence[project_id][user_id]["last_seen"] = datetime.utcnow().isoformat()

        if len(self.active_connections[project_id]) == 0:
            # No more connections for this project
            del self.active_connections[project_id]

    async def broadcast_to_project(self, project_id: str, message: dict, exclude_websocket: WebSocket = None):
        if project_id in self.active_connections:
            for websocket in self.active_connections[project_id]:
                if websocket != exclude_websocket:
                    try:
                        await websocket.send_json(message)
                    except Exception as e:
                        print(f"Failed to send message: {e}")
                        self.active_connections[project_id].discard(websocket)

    async def handle_message(self, project_id: str, user_id: str, data: dict):
        message_type = data.get("type")

        if message_type == "cursor_move":
            # Update cursor position
            cursor_data = {
                "userId": user_id,
                "position": data.get("position"),
                "filePath": data.get("filePath"),
                "selection": data.get("selection")
            }

            # Store cursor position
            if project_id in self.user_presence and user_id in self.user_presence[project_id]:
                self.user_presence[project_id][user_id]["cursor_position"] = cursor_data

            # Broadcast cursor movement
            await self.broadcast_to_project(project_id, {
                "type": "cursor_move",
                "userId": user_id,
                "cursor": cursor_data,
                "timestamp": datetime.utcnow().isoformat()
            })

        elif message_type == "file_change":
            # Broadcast file changes
            await self.broadcast_to_project(project_id, {
                "type": "file_change",
                "userId": user_id,
                "filePath": data.get("filePath"),
                "changes": data.get("changes"),
                "timestamp": datetime.utcnow().isoformat()
            })

        elif message_type == "user_action":
            # Broadcast user actions (like joining, leaving)
            await self.broadcast_to_project(project_id, {
                "type": "user_action",
                "userId": user_id,
                "action": data.get("action"),
                "timestamp": datetime.utcnow().isoformat()
            })

        elif message_type == "chat_message":
            # Broadcast chat messages
            await self.broadcast_to_project(project_id, {
                "type": "chat_message",
                "userId": user_id,
                "message": data.get("message"),
                "timestamp": datetime.utcnow().isoformat()
            })

def authenticate_websocket_token(token: str) -> str:
    """Authenticate WebSocket with JWT token"""
    try:
        if not token.startswith("Bearer "):
            raise ValueError("Invalid token format")

        token_part = token.split(" ")[1]
        payload = jwt.decode(token_part, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise ValueError("Token missing user ID")

        return user_id
    except Exception as e:
        raise ValueError(f"Authentication failed: {e}")

# Global collaboration manager instance
collaboration_manager = CollaborationManager()

@app.websocket("/ws/collab/{project_id}")
async def collaboration_websocket(websocket: WebSocket, project_id: str):
    """Real-time collaboration WebSocket endpoint"""
    await websocket.accept()

    user_id = None

    try:
        # Authenticate user from first message
        data = await websocket.receive_text()
        auth_data = json.loads(data)

        if auth_data.get("type") != "authenticate" or "token" not in auth_data:
            await websocket.send_json({
                "type": "error",
                "message": "Authentication required"
            })
            await websocket.close()
            return

        try:
            user_id = authenticate_websocket_token(auth_data["token"])
        except ValueError as e:
            await websocket.send_json({
                "type": "error",
                "message": str(e)
            })
            await websocket.close()
            return

        # Add user to collaboration session
        collaboration_manager.add_connection(project_id, user_id, websocket)

        # Send user presence info
        if project_id in collaboration_manager.user_presence:
            await websocket.send_json({
                "type": "presence_update",
                "users": collaboration_manager.user_presence[project_id]
            })

        # Broadcast user joined
        await collaboration_manager.broadcast_to_project(project_id, {
            "type": "user_joined",
            "userId": user_id,
            "timestamp": datetime.utcnow().isoformat()
        }, exclude_websocket=websocket)

        # Handle incoming messages
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            await collaboration_manager.handle_message(project_id, user_id, message)

    except WebSocketDisconnect:
        if user_id and project_id:
            # Broadcast user left
            await collaboration_manager.broadcast_to_project(project_id, {
                "type": "user_left",
                "userId": user_id,
                "timestamp": datetime.utcnow().isoformat()
            })

            # Remove connection
            collaboration_manager.remove_connection(project_id, websocket, user_id)

    except Exception as e:
        print(f"WebSocket error: {e}")
        if user_id and project_id:
            collaboration_manager.remove_connection(project_id, websocket, user_id)

@app.get("/collaboration/{project_id}/presence")
async def get_project_presence(project_id: str):
    """Get user presence for a project"""
    return collaboration_manager.user_presence.get(project_id, {})

@app.post("/collaboration/{project_id}/invite")
async def invite_user_to_project(project_id: str, user_email: str):
    """Send invitation to collaborate on project"""
    # This would integrate with email service or notification system
    return {
        "success": True,
        "message": f"Invitation sent to {user_email} for project {project_id}"
    }



from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)

class BuildAppRequest(BaseModel):
    prompt: str
    technologies: List[str] = []
    complexity: str = "moderate"

class DeployAppRequest(BaseModel):
    cloud_provider: Optional[str] = "vercel"  # "vercel", "local", "k8s"
    api_token: Optional[str] = None  # e.g., Vercel token
    project_id: int

@app.post("/build-app", response_model=dict)
async def build_app_endpoint(
    request: BuildAppRequest,
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """Initiate full-stack app building from user prompt"""
    try:
        # Decode token to get user email
        payload = jwt.decode(token.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_email = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")

        # Step 1: Create new project via projects service
        project_data = {
            "name": f"AI App: {request.prompt[:30]}...",
            "description": f"Generated from prompt: {request.prompt}",
            "is_public": False
        }
        headers = {"Authorization": f"Bearer {token.credentials}"}
        project_resp = httpx.post(
            f"{SERVICES['projects']}/projects",
            json=project_data,
            headers=headers,
            timeout=10.0
        )
        if project_resp.status_code != 201:
            raise HTTPException(status_code=500, detail="Failed to create project")
        project = project_resp.json()
        project_id = project["id"]

        # Step 2: Generate code via coordinator
        gen_data = {
            "prompt": request.prompt,
            "project_type": "fullstack",
            "technologies": request.technologies or ["react", "fastapi", "sqlite"],
            "complexity": request.complexity
        }
        gen_resp = httpx.post(
            f"{SERVICES['coordinator']}/generate",
            json=gen_data,
            headers=headers,
            timeout=120.0
        )
        if gen_resp.status_code != 200:
            raise HTTPException(status_code=500, detail="Code generation failed")
        gen_result = gen_resp.json()
        if not gen_result.get("success"):
            raise HTTPException(status_code=500, detail="Code generation unsuccessful")

        generated_files = gen_result["code"]
        explanation = gen_result["explanation"]

        # Parse preview and cloud URLs from coordinator result
        preview_url = gen_result.get("preview_url", "Preview not available")
        cloud_url = gen_result.get("cloud_url")
        proxy_url = None
        if preview_url != "Preview not available":
            # Extract port from preview_url like "http://localhost:3000"
            port_match = re.search(r"http://localhost:(\d+)", preview_url)
            if port_match:
                port = int(port_match.group(1))
                proxy_url = f"/preview/proxy/{port}/{project_id}"

        # Step 3: Save generated files to project via files service
        saved_files = []
        for file_path, content in generated_files.items():
            # Normalize path for files service (e.g., backend/app.py -> /backend/app.py)
            norm_path = f"/{file_path.lstrip('/')}"
            dirname = os.path.dirname(norm_path)
            parent_path = dirname if dirname else "/"
            filename = os.path.basename(norm_path) or file_path
            save_data = {
                "filename": filename,
                "path": parent_path,
                "content": content,
                "file_type": file_path.split(".")[-1] if "." in file_path else "txt"
            }
            save_resp = httpx.post(
                f"{SERVICES['files']}/projects/{project_id}/files",
                json=save_data,
                headers=headers,
                timeout=10.0
            )
            if save_resp.status_code == 201:
                saved_files.append(norm_path)

        # Step 4: Build and launch via terminal service (install deps, start servers)
        # Trigger setup via terminal (actual execution would need WebSocket or polling)
        term_resp = httpx.post(
            f"{SERVICES['terminal']}/projects/{project_id}/setup",
            headers=headers,
            timeout=60.0
        )
        build_success = term_resp.status_code == 200

        # Step 5: Update project status
        update_data = {"status": "running" if build_success else "built"}
        update_resp = httpx.put(
            f"{SERVICES['projects']}/projects/{project_id}",
            json=update_data,
            headers=headers,
            timeout=10.0
        )

        return {
            "success": True,
            "project_id": project_id,
            "preview_url": proxy_url or preview_url,
            "cloud_url": cloud_url,
            "files_generated": len(generated_files),
            "files_saved": len(saved_files),
            "build_success": build_success,
            "explanation": explanation,
            "status": "running" if build_success else "built"
        }

    except Exception as e:
        logger.error(f"Build app failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Build process failed: {str(e)}")

@app.post("/deploy-app/{project_id}")
async def deploy_app_endpoint(
    project_id: int,
    request: DeployAppRequest,
    token: HTTPAuthorizationCredentials = Depends(security)
):
    """Deploy existing project to cloud or K8s (enhances /build-app flow)"""
    try:
        # Authenticate
        payload = jwt.decode(token.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_email = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")

        headers = {"Authorization": f"Bearer {token.credentials}"}

        # Fetch project to verify exists
        project_resp = httpx.get(
            f"{SERVICES['projects']}/projects/{project_id}",
            headers=headers,
            timeout=10.0
        )
        if project_resp.status_code != 200:
            raise HTTPException(status_code=404, detail="Project not found")

        # Call coordinator for deployment (pass deploy flag and cloud details)
        deploy_data = {
            "project_id": project_id,
            "cloud_provider": request.cloud_provider,
            "api_token": request.api_token or os.getenv("VERCEL_TOKEN"),
            "deploy_type": "cloud" if request.cloud_provider else "local"
        }
        deploy_resp = httpx.post(
            f"{SERVICES['coordinator']}/deploy",
            json=deploy_data,
            headers=headers,
            timeout=300.0  # Longer timeout for deploy
        )
        if deploy_resp.status_code != 200:
            raise HTTPException(status_code=500, detail="Deployment failed")
        deploy_result = deploy_resp.json()
        if not deploy_result.get("success"):
            raise HTTPException(status_code=500, detail=deploy_result.get("error", "Deployment unsuccessful"))

        # Update project status
        update_data = {
            "status": "deployed",
            "deployment_url": deploy_result.get("cloud_url"),
            "deployment_type": request.cloud_provider or "local"
        }
        update_resp = httpx.put(
            f"{SERVICES['projects']}/projects/{project_id}",
            json=update_data,
            headers=headers,
            timeout=10.0
        )

        return {
            "success": True,
            "project_id": project_id,
            "deployment": deploy_result,
            "cloud_url": deploy_result.get("cloud_url"),
            "local_port": deploy_result.get("preview_port"),
            "status": "deployed"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Deploy app failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Deployment process failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
