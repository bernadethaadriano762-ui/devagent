from fastapi import FastAPI, Depends, HTTPException, status, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_
from typing import List, Optional, Dict, Any
import json
import uuid
from datetime import datetime, timedelta

from backend.database.database import get_db
from backend.database.models import (
    Project, ProjectCollaborator, User, Template, ProjectFile, UserSession
)

# Import auth dependencies
from backend.auth.auth_dependencies import get_current_user, require_auth

app = FastAPI(title="DevAgent Projects Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ========================================================================
# HELPER FUNCTIONS
# ========================================================================

def check_project_access(user_id: int, project_id: int, required_roles: List[str] = ["viewer"]) -> bool:
    """Check if user has access to a project with required role"""
    with get_db() as db:
        # Check if user is owner
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            return False

        if project.owner_id == user_id:
            return True

        # Check if user is collaborator with required role
        collaborator = db.query(ProjectCollaborator).filter(
            ProjectCollaborator.project_id == project_id,
            ProjectCollaborator.user_id == user_id,
            ProjectCollaborator.role.in_(required_roles)
        ).first()

        return collaborator is not None

def get_project_with_access_check(user_id: int, project_id: int, required_roles: List[str] = ["viewer"]) -> Project:
    """Get project with access validation"""
    with get_db() as db:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        if project.owner_id != user_id:
            collaborator = db.query(ProjectCollaborator).filter(
                ProjectCollaborator.project_id == project_id,
                ProjectCollaborator.user_id == user_id,
                ProjectCollaborator.role.in_(required_roles)
            ).first()
            if not collaborator:
                raise HTTPException(status_code=403, detail="Access denied")

        return project

# ========================================================================
# PROJECT CRUD OPERATIONS
# ========================================================================

@app.get("/projects", response_model=List[Dict[str, Any]])
def list_projects(
    user_id: int = Depends(require_auth),
    search: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: Session = Depends(get_db)
):
    """List user's projects with filtering"""
    query = db.query(Project).filter(
        or_(
            Project.owner_id == user_id,
            Project.id.in_(
                db.query(ProjectCollaborator.project_id).filter(
                    ProjectCollaborator.user_id == user_id
                )
            )
        )
    )

    if search:
        query = query.filter(Project.name.ilike(f"%{search}%"))

    if status:
        query = query.filter(Project.status == status)

    projects = query.order_by(desc(Project.updated_at)).offset(offset).limit(limit).all()

    result = []
    for project in projects:
        collaborator_count = db.query(ProjectCollaborator).filter(
            ProjectCollaborator.project_id == project.id
        ).count()

        file_count = db.query(ProjectFile).filter(
            ProjectFile.project_id == project.id
        ).count()

        result.append({
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "status": project.status,
            "is_public": project.is_public,
            "created_at": project.created_at.isoformat(),
            "updated_at": project.updated_at.isoformat(),
            "collaborator_count": collaborator_count,
            "file_count": file_count,
            "owner": {
                "id": project.owner.id,
                "email": project.owner.email,
                "first_name": project.owner.first_name,
                "last_name": project.owner.last_name,
                "avatar_url": project.owner.avatar_url
            },
            "template": {
                "id": project.template.id,
                "name": project.template.name
            } if project.template else None
        })

    return result

@app.post("/projects", response_model=Dict[str, Any])
async def create_project(
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Create a new project"""
    data = await request.json()

    name = data.get('name')
    description = data.get('description', '')
    template_id = data.get('template_id')
    is_public = data.get('is_public', False)

    if not name or not name.strip():
        raise HTTPException(status_code=400, detail="Project name is required")

    if len(name.strip()) > 100:
        raise HTTPException(status_code=400, detail="Project name too long (max 100 chars)")

    # Validate template if provided
    if template_id:
        template = db.query(Template).filter(Template.id == template_id).first()
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")

    # Create project
    project = Project(
        name=name.strip(),
        description=description.strip() if description else None,
        owner_id=user_id,
        template_id=template_id,
        status='active',
        is_public=is_public,
        settings_json='{"theme": "light", "layout": "split"}'
    )

    db.add(project)
    db.commit()
    db.refresh(project)

    # Create initial session tracking
    session = UserSession(
        user_id=user_id,
        project_id=project.id,
        session_type='workspace',
        activities_json='["project_created"]'
    )
    db.add(session)
    db.commit()

    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "is_public": project.is_public,
        "created_at": project.created_at.isoformat(),
        "owner": {
            "id": project.owner.id,
            "email": project.owner.email,
            "first_name": project.owner.first_name,
            "last_name": project.owner.last_name
        },
        "template": {
            "id": project.template.id,
            "name": project.template.name
        } if project.template else None
    }

@app.get("/projects/{project_id}", response_model=Dict[str, Any])
def get_project(
    project_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get project details"""
    project = get_project_with_access_check(user_id, project_id)

    # Get collaborators
    collaborators = db.query(ProjectCollaborator).filter(
        ProjectCollaborator.project_id == project_id
    ).all()

    collaborator_data = []
    for collab in collaborators:
        collaborator_data.append({
            "id": collab.user.id,
            "email": collab.user.email,
            "first_name": collab.user.first_name,
            "last_name": collab.user.last_name,
            "avatar_url": collab.user.avatar_url,
            "role": collab.role,
            "joined_at": collab.joined_at.isoformat() if collab.joined_at else None
        })

    # Get project stats
    file_count = db.query(ProjectFile).filter(
        ProjectFile.project_id == project_id
    ).count()

    response = {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "is_public": project.is_public,
        "settings": json.loads(project.settings_json),
        "created_at": project.created_at.isoformat(),
        "updated_at": project.updated_at.isoformat(),
        "owner": {
            "id": project.owner.id,
            "email": project.owner.email,
            "first_name": project.owner.first_name,
            "last_name": project.owner.last_name,
            "avatar_url": project.owner.avatar_url
        },
        "template": {
            "id": project.template.id,
            "name": project.template.name
        } if project.template else None,
        "collaborators": collaborator_data,
        "stats": {
            "file_count": file_count,
            "collaborator_count": len(collaborators)
        }
    }

    return response

@app.put("/projects/{project_id}", response_model=Dict[str, Any])
async def update_project(
    project_id: int,
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Update project details"""
    data = await request.json()

    project = get_project_with_access_check(user_id, project_id, ["editor", "admin"])

    # Only allow owners to update project settings
    if project.owner_id != user_id and data.get('settings') is not None:
        raise HTTPException(status_code=403, detail="Only project owner can update settings")

    # Update allowed fields
    updateable_fields = ['name', 'description', 'status', 'is_public']
    for field in updateable_fields:
        if field in data:
            setattr(project, field, data[field])

    if 'settings' in data:
        project.settings_json = json.dumps(data['settings'])

    project.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(project)

    return {"message": "Project updated successfully", "project": {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "status": project.status,
        "is_public": project.is_public,
        "updated_at": project.updated_at.isoformat()
    }}

@app.delete("/projects/{project_id}")
def delete_project(
    project_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Delete a project (owner only)"""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.owner_id == user_id
    ).first()

    if not project:
        raise HTTPException(status_code=404, detail="Project not found or access denied")

    # Soft delete by setting status to 'archived'
    project.status = 'archived'
    project.updated_at = datetime.utcnow()
    db.commit()

    return {"message": "Project archived successfully"}

@app.post("/projects/{project_id}/collaborators", response_model=Dict[str, Any])
async def add_collaborator(
    project_id: int,
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Add collaborator to project"""
    data = await request.json()

    collaborator_email = data.get('email')
    role = data.get('role', 'editor')

    if not collaborator_email:
        raise HTTPException(status_code=400, detail="Collaborator email is required")

    if role not in ['viewer', 'editor', 'admin']:
        raise HTTPException(status_code=400, detail="Invalid role")

    # Check if user owns project or is admin
    project = get_project_with_access_check(user_id, project_id, ["admin"])

    # Find user by email
    collaborator_user = db.query(User).filter(User.email == collaborator_email).first()
    if not collaborator_user:
        raise HTTPException(status_code=404, detail="User not found")

    # Check if already collaborator
    existing = db.query(ProjectCollaborator).filter(
        ProjectCollaborator.project_id == project_id,
        ProjectCollaborator.user_id == collaborator_user.id
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="User is already a collaborator")

    # Add collaborator
    collaborator = ProjectCollaborator(
        project_id=project_id,
        user_id=collaborator_user.id,
        role=role
    )

    db.add(collaborator)
    db.commit()
    db.refresh(collaborator)

    return {
        "message": "Collaborator added successfully",
        "collaborator": {
            "id": collaborator_user.id,
            "email": collaborator_user.email,
            "first_name": collaborator_user.first_name,
            "last_name": collaborator_user.last_name,
            "role": role,
            "joined_at": collaborator.joined_at.isoformat() if collaborator.joined_at else None
        }
    }

@app.delete("/projects/{project_id}/collaborators/{user_id}")
def remove_collaborator(
    project_id: int,
    collaborator_user_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Remove collaborator from project"""
    # Check if user owns project or is admin
    project = get_project_with_access_check(user_id, project_id, ["admin"])

    # User can't remove themselves
    if collaborator_user_id == user_id and project.owner_id == user_id:
        raise HTTPException(status_code=400, detail="Cannot remove project owner")

    # Find and remove collaborator
    collaborator = db.query(ProjectCollaborator).filter(
        ProjectCollaborator.project_id == project_id,
        ProjectCollaborator.user_id == collaborator_user_id
    ).first()

    if not collaborator:
        raise HTTPException(status_code=404, detail="Collaborator not found")

    db.delete(collaborator)
    db.commit()

    return {"message": "Collaborator removed successfully"}

@app.post("/projects/{project_id}/clone", response_model=Dict[str, Any])
async def clone_project(
    project_id: int,
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Clone a project"""
    data = await request.json()

    new_name = data.get('name')
    if not new_name:
        raise HTTPException(status_code=400, detail="New project name is required")

    # Get original project with access check
    original_project = get_project_with_access_check(user_id, project_id)

    # Create clone
    cloned_project = Project(
        name=new_name,
        description=original_project.description,
        owner_id=user_id,
        template_id=original_project.template_id,
        status='active',
        is_public=False,
        settings_json=original_project.settings_json
    )

    db.add(cloned_project)
    db.commit()
    db.refresh(cloned_project)

    # Clone files (basic structure)
    original_files = db.query(ProjectFile).filter(
        ProjectFile.project_id == project_id
    ).all()

    for original_file in original_files:
        cloned_file = ProjectFile(
            project_id=cloned_project.id,
            path=original_file.path,
            filename=original_file.filename,
            content=original_file.content,
            file_type=original_file.file_type,
            is_generated=False  # Mark as manually copied
        )
        db.add(cloned_file)

    db.commit()

    return {
        "message": "Project cloned successfully",
        "project": {
            "id": cloned_project.id,
            "name": cloned_project.name,
            "description": cloned_project.description,
            "created_at": cloned_project.created_at.isoformat()
        }
    }

@app.get("/projects/{project_id}/analytics")
def get_project_analytics(
    project_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get project analytics"""
    project = get_project_with_access_check(user_id, project_id, ["viewer"])

    # Calculate analytics
    total_files = db.query(ProjectFile).filter(
        ProjectFile.project_id == project_id
    ).count()

    total_sessions = db.query(UserSession).filter(
        UserSession.project_id == project_id
    ).count()

    unique_users = db.query(UserSession.user_id).filter(
        UserSession.project_id == project_id
    ).distinct().count()

    return {
        "project_id": project_id,
        "total_files": total_files,
        "total_sessions": total_sessions,
        "unique_users": unique_users,
        "created_at": project.created_at.isoformat(),
        "last_updated": project.updated_at.isoformat()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
