from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional
import os
from pathlib import Path
import json
import shutil
from datetime import datetime
import logging
import subprocess
import tempfile
import zipfile
import io

app = FastAPI(title="DevAgent Files Service")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Storage for projects (in production, use database)
projects_files = {}  # {project_id: {path: content}}
projects_metadata = {}  # {project_id: metadata}

class FileData(BaseModel):
    filename: str
    path: str
    content: str
    file_type: str = "txt"

class ProjectMetadata(BaseModel):
    project_id: int
    name: str
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    status: str = "active"
    preview_url: Optional[str] = None

class FileStructure(BaseModel):
    name: str
    path: str
    type: str  # "file" or "directory"
    size: Optional[int] = None
    children: Optional[List['FileStructure']] = None

# Stub auth for now (integrate with auth service later)
def get_current_user(token: str = None):
    return "stub_user"  # Simple stub

# Helper functions
def create_project_workspace(project_id: int) -> str:
    """Create a workspace directory for the project"""
    workspace_path = f"/tmp/devagent_projects/{project_id}"
    os.makedirs(workspace_path, exist_ok=True)
    return workspace_path

def write_files_to_disk(project_id: int, files: Dict[str, str]) -> str:
    """Write project files to disk and return workspace path"""
    workspace_path = create_project_workspace(project_id)
    
    for file_path, content in files.items():
        full_path = os.path.join(workspace_path, file_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    return workspace_path

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "files", "version": "2.0.0"}

@app.get("/projects/{project_id}/files/structure")
async def get_project_structure(project_id: int):
    """Get project file structure"""
    if project_id not in projects_files:
        projects_files[project_id] = {}
    
    files = projects_files[project_id]
    structure = []
    
    # Build hierarchical structure
    for file_path in files.keys():
        parts = file_path.split('/')
        structure.append({
            "name": parts[-1],
            "path": file_path,
            "type": "file",
            "size": len(files[file_path])
        })
    
    return {
        "project_id": project_id,
        "files": structure,
        "total_files": len(files)
    }

@app.post("/projects/{project_id}/files")
async def save_file(project_id: int, file_data: FileData):
    """Save a file to the project"""
    if project_id not in projects_files:
        projects_files[project_id] = {}
        projects_metadata[project_id] = {
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "status": "active"
        }
    
    # Normalize path
    if file_data.path.startswith('/'):
        file_data.path = file_data.path[1:]
    
    full_path = os.path.join(file_data.path, file_data.filename).replace('\\', '/')
    if full_path.startswith('./'):
        full_path = full_path[2:]
    
    # Save file content
    projects_files[project_id][full_path] = file_data.content
    projects_metadata[project_id]["updated_at"] = datetime.now()
    
    logger.info(f"Saved file {full_path} for project {project_id}")
    
    return {
        "success": True, 
        "path": full_path, 
        "saved": True,
        "project_id": project_id
    }

@app.get("/projects/{project_id}/files/{file_path:path}")
async def get_file(project_id: int, file_path: str):
    """Get a specific file from the project"""
    if project_id not in projects_files:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if file_path not in projects_files[project_id]:
        raise HTTPException(status_code=404, detail="File not found")
    
    return {
        "path": file_path,
        "content": projects_files[project_id][file_path],
        "project_id": project_id
    }

@app.put("/projects/{project_id}/files/{file_path:path}")
async def update_file(project_id: int, file_path: str, file_data: FileData):
    """Update a file in the project"""
    if project_id not in projects_files:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if file_path not in projects_files[project_id]:
        raise HTTPException(status_code=404, detail="File not found")
    
    projects_files[project_id][file_path] = file_data.content
    projects_metadata[project_id]["updated_at"] = datetime.now()
    
    return {"success": True, "updated": True}

@app.post("/projects/{project_id}/build")
async def build_project(project_id: int):
    """Build the project (install dependencies, etc.)"""
    if project_id not in projects_files:
        raise HTTPException(status_code=404, detail="Project not found")
    
    try:
        # Write files to disk
        workspace_path = write_files_to_disk(project_id, projects_files[project_id])
        
        build_results = {
            "success": True,
            "workspace_path": workspace_path,
            "steps": []
        }
        
        # Check if it's a Node.js project
        if "package.json" in projects_files[project_id]:
            logger.info(f"Building Node.js project {project_id}")
            
            # Install dependencies
            npm_install = subprocess.run(
                ["npm", "install"],
                cwd=workspace_path,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            build_results["steps"].append({
                "step": "npm_install",
                "success": npm_install.returncode == 0,
                "output": npm_install.stdout,
                "error": npm_install.stderr
            })
            
            if npm_install.returncode == 0:
                # Build the project
                npm_build = subprocess.run(
                    ["npm", "run", "build"],
                    cwd=workspace_path,
                    capture_output=True,
                    text=True,
                    timeout=300
                )
                
                build_results["steps"].append({
                    "step": "npm_build",
                    "success": npm_build.returncode == 0,
                    "output": npm_build.stdout,
                    "error": npm_build.stderr
                })
        
        # Check if it's a Python project
        if "backend/requirements.txt" in projects_files[project_id]:
            logger.info(f"Setting up Python backend for project {project_id}")
            
            backend_path = os.path.join(workspace_path, "backend")
            
            # Install Python dependencies
            pip_install = subprocess.run(
                ["pip", "install", "-r", "requirements.txt"],
                cwd=backend_path,
                capture_output=True,
                text=True,
                timeout=300
            )
            
            build_results["steps"].append({
                "step": "pip_install",
                "success": pip_install.returncode == 0,
                "output": pip_install.stdout,
                "error": pip_install.stderr
            })
        
        return build_results
        
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Build process timed out",
            "workspace_path": workspace_path
        }
    except Exception as e:
        logger.error(f"Build failed for project {project_id}: {e}")
        return {
            "success": False,
            "error": str(e),
            "workspace_path": workspace_path if 'workspace_path' in locals() else None
        }

@app.post("/projects/{project_id}/run")
async def run_project(project_id: int):
    """Run the project and return preview URL"""
    if project_id not in projects_files:
        raise HTTPException(status_code=404, detail="Project not found")
    
    try:
        # Write files to disk
        workspace_path = write_files_to_disk(project_id, projects_files[project_id])
        
        # Start the application based on project type
        if "docker-compose.yml" in projects_files[project_id]:
            # Use Docker Compose
            logger.info(f"Starting project {project_id} with Docker Compose")
            
            # Use a specific port for this project
            port = 3000 + project_id
            
            # Update docker-compose to use specific port
            compose_content = projects_files[project_id]["docker-compose.yml"]
            compose_content = compose_content.replace("3001:8000", f"{port}:8000")
            
            with open(os.path.join(workspace_path, "docker-compose.yml"), 'w') as f:
                f.write(compose_content)
            
            # Start with docker-compose
            docker_process = subprocess.Popen(
                ["docker-compose", "up", "--build", "-d"],
                cwd=workspace_path,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            # Wait a bit for startup
            import time
            time.sleep(5)
            
            preview_url = f"http://localhost:{port}"
            
        else:
            # Fallback to direct execution
            port = 3000 + project_id
            preview_url = f"http://localhost:{port}"
        
        # Update project metadata
        projects_metadata[project_id]["preview_url"] = preview_url
        projects_metadata[project_id]["status"] = "running"
        
        return {
            "success": True,
            "preview_url": preview_url,
            "workspace_path": workspace_path,
            "port": port,
            "status": "running"
        }
        
    except Exception as e:
        logger.error(f"Failed to run project {project_id}: {e}")
        return {
            "success": False,
            "error": str(e),
            "workspace_path": workspace_path if 'workspace_path' in locals() else None
        }

@app.get("/projects/{project_id}/download")
async def download_project(project_id: int):
    """Download project as ZIP file"""
    if project_id not in projects_files:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Create ZIP file in memory
    zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for file_path, content in projects_files[project_id].items():
            zip_file.writestr(file_path, content)
    
    zip_buffer.seek(0)
    
    # Save to temporary file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.zip')
    temp_file.write(zip_buffer.getvalue())
    temp_file.close()
    
    return FileResponse(
        temp_file.name,
        media_type='application/zip',
        filename=f'project_{project_id}.zip'
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
