from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List
import os
from pathlib import Path
import json
import shutil
from datetime import datetime
import logging

app = FastAPI(title="DevAgent Files Service")

# In-memory storage for simplicity (use DB in production)
projects_files = {}  # {project_id: {path: content}}

class FileData(BaseModel):
    filename: str
    path: str
    content: str
    file_type: str = "txt"

# Stub auth for now (integrate with auth service later)
def get_current_user(token: str = None):
    return "stub_user"  # Simple stub

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "files", "version": "1.0.0"}

@app.get("/projects/{project_id}/files/structure")
async def get_project_structure(project_id: int):
    if project_id not in projects_files:
        projects_files[project_id] = {}
    structure = {
        "project_id": project_id,
        "files": list(projects_files[project_id].keys()),
        "structure": {f for f in projects_files[project_id].keys()}
    }
    return {"structure": structure}

@app.post("/projects/{project_id}/files")
async def save_file(project_id: int, file_data: FileData):
    if project_id not in projects_files:
        projects_files[project_id] = {}
    full_path = os.path.join(str(project_id), file_data.path, file_data.filename)
    # Simulate file system with dict
    projects_files[project_id][full_path] = file_data.content
    return {"success": True, "path": full_path, "saved": True}

@app.get("/files/{path:path}")
async def get_file(path: str):
    # Find project_id from path or stub
    for pid, files in projects_files.items():
        if path in files:
            return {"path": path, "content": files[path]}
    raise HTTPException(status_code=404, detail="File not found")

@app.put("/files/{path:path}")
async def update_file(path: str, file_data: FileData):
    # Find and update
    for pid, files in projects_files.items():
        if path in files:
            files[path] = file_data.content
            return {"success": True}
    raise HTTPException(status_code=404, detail="File not found")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
