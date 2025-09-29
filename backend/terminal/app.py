from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, List, Optional
import asyncio
import subprocess
import json
import httpx
import os
from pathlib import Path
from jose import JWTError, jwt
import logging

try:
    from docker import DockerClient
    from docker.errors import NotFound
    DOCKER_CLIENT = DockerClient
    DOCKER_NOT_FOUND = NotFound
except ImportError:
    DOCKER_CLIENT = None
    DOCKER_NOT_FOUND = None

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="DevAgent Terminal Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# JWT Configuration (match gateway)
SECRET_KEY = "+dVbmO4XKOaNOKbXUWXDbcENSNkDzVSS5RK0KEYC5f0="
ALGORITHM = "HS256"

class CommandRequest(BaseModel):
    command: str
    cwd: Optional[str] = None

class CommandHistory:
    def __init__(self):
        self.commands: List[Dict] = []
        self.max_history = 100

    def add(self, command: str, success: bool, output: str = ""):
        self.commands.append({
            "command": command,
            "success": success,
            "output": output[:500] if output else "",  # Truncate long output
            "timestamp": asyncio.get_event_loop().time()
        })
        if len(self.commands) > self.max_history:
            self.commands.pop(0)

    def get_recent(self, limit: int = 20) -> List[Dict]:
        return self.commands[-limit:]

class ProjectSession:
    def __init__(self, project_id: str):
        self.project_id = project_id
        self.working_dir = f"/tmp/devagent/workspaces/{project_id}"
        self.history = CommandHistory()
        self.active_processes: Dict[str, subprocess.Popen] = {}
        self.environment = os.environ.copy()
        self.headers = None

        # Docker setup
        self.client = None
        self.container = None
        self.docker_available = False
        self.container_working_dir = self.working_dir

        if DOCKER_CLIENT:
            try:
                self.client = DOCKER_CLIENT(base_url='unix://var/run/docker.sock')
                container_name = f"devagent-{self.project_id}"
                try:
                    self.container = self.client.containers.get(container_name)
                except Exception as get_err:
                    if DOCKER_NOT_FOUND and isinstance(get_err, DOCKER_NOT_FOUND):
                        self.container = self.client.containers.run(
                            image='ubuntu:22.04',
                            name=container_name,
                            volumes={'/tmp/devagent/workspaces': {'bind': '/workspace', 'mode': 'rw'}},
                            environment=self.environment,
                            detach=True,
                            auto_remove=False
                        )
                    else:
                        raise get_err
                self.docker_available = True
                self.container_working_dir = f"/workspace/{self.project_id}"
            except Exception as e:
                logger.warning(f"Docker not available: {e}. Falling back to host subprocess.")
                self.docker_available = False

        # Ensure workspace directory exists
        os.makedirs(self.working_dir, exist_ok=True)

        # Auto-detect and setup project environment
        self.detect_project_type()

    def detect_project_type(self):
        """Auto-detect project type and set environment"""
        if os.path.exists(os.path.join(self.working_dir, 'package.json')):
            self.project_type = 'node'
            self.environment['PATH'] = f"{self.working_dir}/node_modules/.bin:{self.environment['PATH']}"
        elif os.path.exists(os.path.join(self.working_dir, 'requirements.txt')) or os.path.exists(os.path.join(self.working_dir, 'pyproject.toml')):
            self.project_type = 'python'
        elif os.path.exists(os.path.join(self.working_dir, 'Cargo.toml')):
            self.project_type = 'rust'
        else:
            self.project_type = 'general'

    def get_setup_commands(self) -> List[str]:
        """Get auto-setup commands based on project type"""
        if self.project_type == 'node':
            return ['npm install', 'npm run build']
        elif self.project_type == 'python':
            return ['pip install -r requirements.txt', 'python manage.py migrate']
        elif self.project_type == 'rust':
            return ['cargo build', 'cargo test']
        return []

    async def start_container(self):
        if self.docker_available and self.container:
            if self.container.status != 'running':
                self.container.start()
                logger.info(f"Started container {self.container.name} for project {self.project_id}")
                await self.sync_from_db()

    def stop_container(self):
        if self.docker_available and self.container:
            if self.container.status == 'running':
                self.container.stop()
                logger.info(f"Stopped container {self.container.name} for project {self.project_id}")

    async def sync_from_db(self):
        if not self.headers or not self.docker_available:
            return
        base_url = "http://localhost:8003"
        async with httpx.AsyncClient() as client:
            client.headers.update(self.headers)
            try:
                resp = await client.get(f"{base_url}/projects/{self.project_id}/files/structure")
                if resp.status_code != 200:
                    raise ValueError("Failed to get structure")
                structure = resp.json()
                files = structure.get("files", [])
                loop = asyncio.get_running_loop()
                for path in files:
                    rel_path = path.lstrip("/")
                    dir_name = os.path.dirname(rel_path) if "/" in rel_path else ""
                    if dir_name:
                        await loop.run_in_executor(
                            None, lambda d=dir_name: self.container.exec_run(f"mkdir -p {d}", cwd="/workspace")
                        )
                    resp_content = await client.get(f"{base_url}/files/{path}")
                    if resp_content.status_code != 200:
                        continue
                    data = resp_content.json()
                    content = data.get("content", "")
                    def write_file():
                        return self.container.exec_run(
                            f"cat > {rel_path}", stdin=content.encode("utf-8"), cwd="/workspace"
                        )
                    await loop.run_in_executor(None, write_file)
                # Setup git
                def check_git():
                    return self.container.exec_run("test -d .git", cwd="/workspace")
                git_check = await loop.run_in_executor(None, check_git)
                if git_check[0] != 0:
                    await loop.run_in_executor(
                        None, lambda: self.container.exec_run("git init", cwd="/workspace")
                    )
                await loop.run_in_executor(
                    None, lambda: self.container.exec_run("git add -A", cwd="/workspace")
                )
                await loop.run_in_executor(
                    None, lambda: self.container.exec_run("touch .git", cwd="/workspace")
                )
            except Exception as e:
                logger.warning(f"Sync from DB failed for project {self.project_id}: {e}")

    async def sync_to_db(self):
        if not self.headers or not self.docker_available:
            return
        base_url = "http://localhost:8003"
        async with httpx.AsyncClient() as client:
            client.headers.update(self.headers)
            try:
                loop = asyncio.get_running_loop()
                cmd = r"find /workspace -type f -newer .git -print0 | xargs -0 git diff --name-only"
                def run_diff():
                    return self.container.exec_run(cmd, cwd="/workspace")
                res = await loop.run_in_executor(None, run_diff)
                if res[0] == 0:
                    output = res[1].decode("utf-8").strip()
                    modified_files = [f.strip() for f in output.splitlines() if f.strip()]
                    for rel_path in modified_files:
                        def cat_file():
                            return self.container.exec_run(f"cat {rel_path}", cwd="/workspace")
                        cat_res = await loop.run_in_executor(None, cat_file)
                        if cat_res[0] == 0:
                            content = cat_res[1].decode("utf-8")
                            put_url = f"{base_url}/projects/{self.project_id}/files/{rel_path}"
                            put_resp = await client.put(put_url, json={"content": content})
                            if put_resp.status_code not in (200, 201):
                                logger.warning(f"Failed to update {rel_path}")
                # Reset timestamp
                await loop.run_in_executor(
                    None, lambda: self.container.exec_run("touch .git", cwd="/workspace")
                )
            except Exception as e:
                logger.warning(f"Sync to DB failed for project {self.project_id}: {e}")

    async def execute_command(self, command: str, cwd: Optional[str] = None) -> Dict:
        """Execute a shell command asynchronously"""
        container_cwd = self.container_working_dir if self.docker_available else self.working_dir
        if cwd:
            container_cwd = os.path.join(container_cwd, cwd)
        working_dir = self.working_dir if not cwd else os.path.join(self.working_dir, cwd)
        os.makedirs(working_dir, exist_ok=True)  # Ensure host dir exists for fallback/detection

        if not self.docker_available:
            # Fallback to host subprocess
            try:
                process = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=working_dir,
                    env=self.environment,
                    shell=True
                )

                try:
                    stdout, stderr = await asyncio.wait_for(
                        process.communicate(),
                        timeout=30.0
                    )

                    stdout_text = stdout.decode('utf-8', errors='replace')
                    stderr_text = stderr.decode('utf-8', errors='replace')
                    success = process.returncode == 0

                    self.history.add(command, success, stdout_text + stderr_text)

                    if success and (">" in command or "write" in command.lower() or "save" in command.lower()):
                        await self.sync_to_db()

                    return {
                        "success": success,
                        "stdout": stdout_text,
                        "stderr": stderr_text,
                        "returncode": process.returncode
                    }

                except asyncio.TimeoutError:
                    process.terminate()
                    return {
                        "success": False,
                        "stdout": "",
                        "stderr": "Command timed out after 30 seconds",
                        "returncode": -1
                    }

            except Exception as e:
                logger.error(f"Subprocess execution failed: {e}")
                return {
                    "success": False,
                    "stdout": "",
                    "stderr": str(e),
                    "returncode": -1
                }
        else:
            # Docker execution
            try:
                full_command = f"{command} 2>&1"

                loop = asyncio.get_running_loop()
                exec_result = await loop.run_in_executor(
                    None,
                    lambda: self.container.exec_run(
                        full_command,
                        cwd=container_cwd,
                        env=self.environment,
                        stdout=True,
                        stderr=False,
                        privileged=False
                    )
                )

                exit_code, output = exec_result
                output_text = output.decode('utf-8', errors='replace') if output else ""
                success = exit_code == 0

                # Assign combined output
                if success:
                    stdout_text = output_text
                    stderr_text = ""
                else:
                    stdout_text = ""
                    stderr_text = output_text

                self.history.add(command, success, output_text)

                if success and (">" in command or "write" in command.lower() or "save" in command.lower()):
                    await self.sync_to_db()

                return {
                    "success": success,
                    "stdout": stdout_text,
                    "stderr": stderr_text,
                    "returncode": exit_code
                }

            except Exception as e:
                logger.error(f"Docker execution failed: {e}")
                return {
                    "success": False,
                    "stdout": "",
                    "stderr": f"Docker error: {str(e)}",
                    "returncode": -1
                }

# Global session manager
sessions: Dict[str, ProjectSession] = {}

def authenticate_websocket(token: str) -> Optional[str]:
    """Authenticate WebSocket connection"""
    try:
        if not token.startswith("Bearer "):
            return None
        token = token.split(" ")[1]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None

def get_project_session(project_id: str) -> ProjectSession:
    """Get or create project session"""
    if project_id not in sessions:
        sessions[project_id] = ProjectSession(project_id)
    return sessions[project_id]

@app.get("/")
async def root():
    return {"message": "DevAgent Terminal Service - Real-time command execution"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "terminal", "version": "1.0.0"}

@app.get("/projects/{project_id}/history")
async def get_command_history(project_id: str):
    """Get command history for project"""
    session = get_project_session(project_id)
    return {"history": session.history.get_recent()}

@app.post("/projects/{project_id}/setup")
async def setup_project(project_id: str):
    """Setup project environment with auto-detection"""
    session = get_project_session(project_id)
    await session.start_container()

    setup_commands = session.get_setup_commands()
    results = []

    for cmd in setup_commands:
        result = await session.execute_command(cmd)
        results.append({
            "command": cmd,
            "success": result["success"],
            "output": result["stdout"][:200] + "..." if len(result["stdout"]) > 200 else result["stdout"]
        })

    return {"project_type": session.project_type, "setup_results": results}

@app.websocket("/ws/{project_id}")
async def terminal_websocket(websocket: WebSocket, project_id: str):
    """WebSocket endpoint for real-time terminal communication"""
    await websocket.accept()

    # Authenticate connection
    auth_header = websocket.headers.get("authorization")
    if not auth_header or not authenticate_websocket(auth_header):
        await websocket.send_json({
            "type": "error",
            "message": "Authentication failed"
        })
        await websocket.close()
        return

    session = get_project_session(project_id)
    session.headers = {"Authorization": auth_header}

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            if message["type"] == "command":
                # Execute command
                result = await session.execute_command(
                    message["command"],
                    message.get("cwd")
                )

                # Send results back to client
                await websocket.send_json({
                    "type": "command_result",
                    "command": message["command"],
                    "success": result["success"],
                    "stdout": result["stdout"],
                    "stderr": result["stderr"],
                    "returncode": result["returncode"],
                    "timestamp": asyncio.get_event_loop().time()
                })

            elif message["type"] == "get_history":
                # Send command history
                await websocket.send_json({
                    "type": "history",
                    "history": session.history.get_recent(20)
                })

            elif message["type"] == "setup":
                # Auto-setup project
                await session.start_container()
                setup_commands = session.get_setup_commands()

                for cmd in setup_commands:
                    await websocket.send_json({
                        "type": "setup_command",
                        "command": cmd
                    })

                    result = await session.execute_command(cmd)

                    await websocket.send_json({
                        "type": "command_result",
                        "command": cmd,
                        "success": result["success"],
                        "stdout": result["stdout"],
                        "stderr": result["stderr"],
                        "returncode": result["returncode"]
                    })

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for project {project_id}")
        session.stop_container()
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e)
            })
        except:
            pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8007)
