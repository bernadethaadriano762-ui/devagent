import sys
import os

# Add parent directory to path for imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from fastapi import FastAPI, Depends, HTTPException, status, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from typing import List, Optional, Dict, Any
import json
from datetime import datetime

from database.database import get_db
from database.models import UserSettings, User, Project, ProjectCollaborator

# Import auth dependencies
from auth.auth_dependencies import require_auth

app = FastAPI(title="DevAgent Settings Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Default settings templates
DEFAULT_USER_SETTINGS = {
    "theme": "light",
    "editor_font_size": 14,
    "editor_font_family": "monospace",
    "auto_save": True,
    "notifications_json": '{"email": true, "browser": true, "marketing": false}',
    "keyboard_shortcuts_json": '{"save": "Ctrl+S", "find": "Ctrl+F", "replace": "Ctrl+H"}',
    "workspace_layout": "split",
    "language": "en",
    "timezone": "UTC",
    "date_format": "MM/dd/yyyy"
}

DEFAULT_PROJECT_SETTINGS = {
    "theme": "light",
    "layout": "split",
    "auto_save": True,
    "collaborators_can_edit": True,
    "allow_public_access": False,
    "backup_frequency": "daily",
    "version_control": True
}

# ========================================================================
# HELPER FUNCTIONS
# ========================================================================

def check_project_access(user_id: int, project_id: int, required_roles: List[str] = ["viewer"]) -> bool:
    """Check if user has access to a project with required role"""
    from database.models import ProjectCollaborator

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

def create_default_user_settings(user_id: int, db: Session) -> UserSettings:
    """Create default user settings"""
    settings = UserSettings(
        user_id=user_id,
        **DEFAULT_USER_SETTINGS,
        notifications_json=json.dumps(DEFAULT_USER_SETTINGS["notifications_json"]),
        keyboard_shortcuts_json=json.dumps(DEFAULT_USER_SETTINGS["keyboard_shortcuts_json"])
    )
    db.add(settings)
    db.commit()
    db.refresh(settings)
    return settings

def validate_user_settings(settings_data: Dict[str, Any]) -> Dict[str, Any]:
    """Validate user settings data"""
    validated = {}

    # Theme validation
    if 'theme' in settings_data:
        if settings_data['theme'] not in ['light', 'dark', 'auto']:
            raise HTTPException(status_code=400, detail="Invalid theme value")
        validated['theme'] = settings_data['theme']

    # Font size validation
    if 'editor_font_size' in settings_data:
        font_size = settings_data['editor_font_size']
        if not isinstance(font_size, int) or font_size < 10 or font_size > 24:
            raise HTTPException(status_code=400, detail="Font size must be between 10 and 24")
        validated['editor_font_size'] = font_size

    # Auto-save validation
    if 'auto_save' in settings_data:
        validated['auto_save'] = bool(settings_data['auto_save'])

    # Workspace layout validation
    if 'workspace_layout' in settings_data:
        if settings_data['workspace_layout'] not in ['tabs', 'split', 'grid']:
            raise HTTPException(status_code=400, detail="Invalid workspace layout")
        validated['workspace_layout'] = settings_data['workspace_layout']

    # Language validation
    if 'language' in settings_data:
        validated['language'] = settings_data['language']  # Could add validation list

    # Timezone validation
    if 'timezone' in settings_data:
        validated['timezone'] = settings_data['timezone']  # Could add timezone validation

    return validated

# ========================================================================
# USER SETTINGS OPERATIONS
# ========================================================================

@app.get("/users/settings", response_model=Dict[str, Any])
def get_user_settings(
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get user settings"""
    settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()

    if not settings:
        settings = create_default_user_settings(user_id, db)

    return {
        "user_id": settings.user_id,
        "theme": settings.theme,
        "editor_font_size": settings.editor_font_size,
        "editor_font_family": settings.editor_font_family,
        "auto_save": settings.auto_save,
        "notifications": json.loads(settings.notifications_json),
        "keyboard_shortcuts": json.loads(settings.keyboard_shortcuts_json),
        "workspace_layout": settings.workspace_layout,
        "language": getattr(settings, 'language', DEFAULT_USER_SETTINGS['language']),
        "timezone": getattr(settings, 'timezone', DEFAULT_USER_SETTINGS['timezone']),
        "date_format": getattr(settings, 'date_format', DEFAULT_USER_SETTINGS['date_format']),
        "created_at": settings.created_at.isoformat(),
        "updated_at": settings.updated_at.isoformat()
    }

@app.put("/users/settings", response_model=Dict[str, Any])
async def update_user_settings(
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Update user settings"""
    data = await request.json()
    settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()

    if not settings:
        settings = create_default_user_settings(user_id, db)

    # Validate and update settings
    validated_data = validate_user_settings(data)

    for field, value in validated_data.items():
        if field in ['notifications', 'keyboard_shortcuts']:
            # Handle JSON fields
            json_field = f"{field}_json"
            setattr(settings, json_field, json.dumps(value))
        else:
            setattr(settings, field, value)

    # Handle additional fields that aren't in the model but can be stored in notifications_json
    additional_settings = {}
    if 'language' in data:
        additional_settings['language'] = data['language']
    if 'timezone' in data:
        additional_settings['timezone'] = data['timezone']
    if 'date_format' in data:
        additional_settings['date_format'] = data['date_format']

    if additional_settings:
        current_notifications = json.loads(settings.notifications_json)
        current_notifications.update(additional_settings)
        settings.notifications_json = json.dumps(current_notifications)

    settings.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(settings)

    return {
        "message": "User settings updated successfully",
        "settings": {
            "user_id": settings.user_id,
            "theme": settings.theme,
            "editor_font_size": settings.editor_font_size,
            "editor_font_family": settings.editor_font_family,
            "auto_save": settings.auto_save,
            "notifications": json.loads(settings.notifications_json),
            "keyboard_shortcuts": json.loads(settings.keyboard_shortcuts_json),
            "workspace_layout": settings.workspace_layout,
            "language": additional_settings.get('language', DEFAULT_USER_SETTINGS['language']),
            "timezone": additional_settings.get('timezone', DEFAULT_USER_SETTINGS['timezone']),
            "date_format": additional_settings.get('date_format', DEFAULT_USER_SETTINGS['date_format'])
        }
    }

@app.delete("/users/settings")
def delete_user_settings(
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Reset user settings to defaults"""
    settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()

    if settings:
        db.delete(settings)

    # Create new default settings
    new_settings = create_default_user_settings(user_id, db)

    return {
        "message": "User settings reset to defaults",
        "settings": {
            "user_id": new_settings.user_id,
            "theme": new_settings.theme,
            "auto_save": new_settings.auto_save,
            "editor_font_size": new_settings.editor_font_size
        }
    }

@app.post("/users/settings/preferences")
async def update_notification_preferences(
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Update specific notification preferences"""
    data = await request.json()

    settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    if not settings:
        settings = create_default_user_settings(user_id, db)

    # Update specific notification preferences
    current_notifications = json.loads(settings.notifications_json)

    for key, value in data.items():
        if isinstance(value, bool):
            current_notifications[key] = value

    settings.notifications_json = json.dumps(current_notifications)
    settings.updated_at = datetime.utcnow()
    db.commit()

    return {
        "message": "Notification preferences updated",
        "notifications": current_notifications
    }

@app.post("/users/settings/keyboard-shortcuts")
async def update_keyboard_shortcuts(
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Update keyboard shortcuts"""
    data = await request.json()

    settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    if not settings:
        settings = create_default_user_settings(user_id, db)

    # Validate shortcuts format (should be key-value pairs)
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Keyboard shortcuts must be a dictionary")

    settings.keyboard_shortcuts_json = json.dumps(data)
    settings.updated_at = datetime.utcnow()
    db.commit()

    return {
        "message": "Keyboard shortcuts updated",
        "shortcuts": data
    }

# ========================================================================
# PROJECT SETTINGS OPERATIONS
# ========================================================================

@app.get("/projects/{project_id}/settings", response_model=Dict[str, Any])
def get_project_settings(
    project_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get project settings"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if project.owner_id != user_id and not check_project_access(user_id, project_id, ["admin"]):
        raise HTTPException(status_code=403, detail="Access denied")

    settings = json.loads(project.settings_json) if project.settings_json else DEFAULT_PROJECT_SETTINGS.copy()

    return {
        "project_id": project_id,
        "project_name": project.name,
        "settings": settings,
        "owner": {
            "id": project.owner.id,
            "email": project.owner.email
        }
    }

@app.put("/projects/{project_id}/settings", response_model=Dict[str, Any])
async def update_project_settings(
    project_id: int,
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Update project settings (owner/admin only)"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if project.owner_id != user_id and not check_project_access(user_id, project_id, ["admin"]):
        raise HTTPException(status_code=403, detail="Access denied - only owner or admin can update settings")

    data = await request.json()

    # Get current settings
    current_settings = json.loads(project.settings_json) if project.settings_json else DEFAULT_PROJECT_SETTINGS.copy()

    # Update with new data
    for key, value in data.items():
        if key in DEFAULT_PROJECT_SETTINGS:
            current_settings[key] = value

    # Validate theme
    if 'theme' in data:
        if data['theme'] not in ['light', 'dark', 'auto']:
            raise HTTPException(status_code=400, detail="Invalid theme value")

    # Validate layout
    if 'layout' in data:
        if data['layout'] not in ['tabs', 'split', 'grid']:
            raise HTTPException(status_code=400, detail="Invalid layout value")

    project.settings_json = json.dumps(current_settings)
    project.updated_at = datetime.utcnow()
    db.commit()

    return {
        "message": "Project settings updated successfully",
        "project_id": project_id,
        "settings": current_settings
    }

@app.post("/projects/{project_id}/settings/reset")
def reset_project_settings(
    project_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Reset project settings to defaults"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if project.owner_id != user_id and not check_project_access(user_id, project_id, ["admin"]):
        raise HTTPException(status_code=403, detail="Access denied")

    project.settings_json = json.dumps(DEFAULT_PROJECT_SETTINGS.copy())
    project.updated_at = datetime.utcnow()
    db.commit()

    return {
        "message": "Project settings reset to defaults",
        "settings": DEFAULT_PROJECT_SETTINGS.copy()
    }

# ========================================================================
# ANALYTICS & PREFERENCES
# ========================================================================

@app.get("/users/analytics")
def get_user_analytics(
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get user usage analytics"""
    # Count user's projects
    project_count = db.query(func.count(Project.id)).filter(
        Project.owner_id == user_id
    ).scalar()

    # Count projects where user is collaborator
    collaborator_count = db.query(func.count(ProjectCollaborator.id)).filter(
        ProjectCollaborator.user_id == user_id
    ).scalar()

    # Count files created by user
    from database.models import ProjectFile
    files_created = db.query(func.count(ProjectFile.id)).filter(
        ProjectFile.project_id.in_(
            db.query(Project.id).filter(
                db.or_(
                    Project.owner_id == user_id,
                    Project.id.in_(
                        db.query(ProjectCollaborator.project_id).filter(
                            ProjectCollaborator.user_id == user_id
                        )
                    )
                )
            )
        )
    ).scalar()

    # Recent activity (last 30 days)
    from datetime import datetime, timedelta
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)

    recent_projects = db.query(func.count(Project.id)).filter(
        Project.owner_id == user_id,
        Project.created_at >= thirty_days_ago
    ).scalar()

    return {
        "user_id": user_id,
        "total_projects": project_count,
        "collaborator_on": collaborator_count,
        "total_files": files_created,
        "recent_projects": recent_projects,
        "analytics_period": "30 days"
    }

@app.get("/settings/defaults")
def get_default_settings():
    """Get default settings templates"""
    return {
        "user_defaults": DEFAULT_USER_SETTINGS,
        "project_defaults": DEFAULT_PROJECT_SETTINGS
    }

@app.get("/settings/themes")
def get_available_themes():
    """Get available themes"""
    return {
        "themes": [
            {
                "key": "light",
                "name": "Light",
                "description": "Classic light theme"
            },
            {
                "key": "dark",
                "name": "Dark",
                "description": "Easy on the eyes dark theme"
            },
            {
                "key": "auto",
                "name": "Auto",
                "description": "Follows system theme"
            }
        ]
    }

@app.get("/settings/layouts")
def get_available_layouts():
    """Get available workspace layouts"""
    return {
        "layouts": [
            {
                "key": "tabs",
                "name": "Tabbed",
                "description": "Traditional tabbed interface"
            },
            {
                "key": "split",
                "name": "Split View",
                "description": "Side-by-side editor and preview (Lovable.ai style)"
            },
            {
                "key": "grid",
                "name": "Grid Layout",
                "description": "Multi-panel grid layout"
            }
        ]
    }

@app.get("/settings/languages")
def get_available_languages():
    """Get available languages"""
    return {
        "languages": [
            {"code": "en", "name": "English"},
            {"code": "es", "name": "Español"},
            {"code": "fr", "name": "Français"},
            {"code": "de", "name": "Deutsch"},
            {"code": "ja", "name": "日本語"}
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)
