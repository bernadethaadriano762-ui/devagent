from fastapi import FastAPI, Depends, HTTPException, status, Query, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from typing import List, Optional, Dict, Any
import json
import os
from datetime import datetime
from pathlib import Path

from ..database.database import get_db
from ..database.models import Template, TemplateTag, User, Project

# Import auth dependencies
from ..auth.auth_dependencies import require_auth

app = FastAPI(title="DevAgent Templates Service", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Template storage path
TEMPLATES_DIR = Path(__file__).parent / "templates_storage"
TEMPLATES_DIR.mkdir(exist_ok=True)

# ========================================================================
# HELPER FUNCTIONS
# ========================================================================

def get_template_with_access_check(template_id: int, user_id: int = None) -> Template:
    """Get template with optional access check for private templates"""
    with get_db() as db:
        template = db.query(Template).filter(Template.id == template_id).first()
        if not template:
            raise HTTPException(status_code=404, detail="Template not found")

        # If template is not public, check ownership
        if not template.is_public and user_id and template.created_by != user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        return template

def validate_template_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Validate template creation/update data"""
    name = data.get('name')
    category = data.get('category')
    framework = data.get('framework')

    if not name or not name.strip():
        raise HTTPException(status_code=400, detail="Template name is required")

    if len(name.strip()) > 100:
        raise HTTPException(status_code=400, detail="Template name too long (max 100 chars)")

    valid_categories = ['web', 'mobile', 'api', 'desktop']
    if not category or category not in valid_categories:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid category. Must be one of: {', '.join(valid_categories)}"
        )

    # Framework is optional but if provided should be valid
    valid_frameworks = [
        'react', 'vue', 'angular', 'svelte', 'nextjs', 'nuxtjs', 'express', 'flask', 'django',
        'electron', 'tauri', 'flutter', 'react-native', 'ionic', 'capacitor'
    ]

    if framework and framework not in valid_frameworks:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid framework. Must be one of: {', '.join(valid_frameworks)}"
        )

    return {
        'name': name.strip(),
        'category': category,
        'framework': framework,
        'description': data.get('description', '').strip()
    }

# ========================================================================
# TEMPLATE CRUD OPERATIONS
# ========================================================================

@app.get("/templates", response_model=List[Dict[str, Any]])
def list_templates(
    user_id: int = Depends(require_auth),
    category: Optional[str] = Query(None),
    framework: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: str = Query('usage_count', enum=['name', 'created_at', 'usage_count', 'rating']),
    sort_order: str = Query('desc', enum=['asc', 'desc']),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: Session = Depends(get_db)
):
    """List templates with filtering and sorting"""
    query = db.query(Template).filter(Template.is_public == True)  # Start with public templates

    # Add user's private templates
    query = query.union(
        db.query(Template).filter(
            Template.created_by == user_id,
            Template.is_public == False
        )
    )

    # Apply filters
    if category:
        query = query.filter(Template.category == category)

    if framework:
        query = query.filter(Template.framework == framework)

    if search:
        query = query.filter(Template.name.ilike(f"%{search}%"))

    # Apply sorting
    if sort_by == 'name':
        order_func = Template.name.asc() if sort_order == 'asc' else Template.name.desc()
    elif sort_by == 'created_at':
        order_func = Template.created_at.asc() if sort_order == 'asc' else Template.created_at.desc()
    elif sort_by == 'usage_count':
        order_func = Template.usage_count.asc() if sort_order == 'asc' else Template.usage_count.desc()
    elif sort_by == 'rating':
        order_func = func.cast(Template.rating, db.Integer).asc() if sort_order == 'asc' else func.cast(Template.rating, db.Integer).desc()
    else:
        order_func = desc(Template.usage_count)

    templates = query.order_by(order_func).offset(offset).limit(limit).all()

    result = []
    for template in templates:
        # Get creator info
        creator_info = None
        if template.creator:
            creator_info = {
                "id": template.creator.id,
                "email": template.creator.email,
                "first_name": template.creator.first_name,
                "last_name": template.creator.last_name
            }

        # Get tags
        tags = [tag.tag for tag in template.tags]

        result.append({
            "id": template.id,
            "name": template.name,
            "description": template.description,
            "category": template.category,
            "framework": template.framework,
            "preview_image_url": template.preview_image_url,
            "usage_count": template.usage_count,
            "rating": template.rating,
            "is_public": template.is_public,
            "tags": tags,
            "created_at": template.created_at.isoformat(),
            "updated_at": template.updated_at.isoformat(),
            "creator": creator_info
        })

    return result

@app.post("/templates", response_model=Dict[str, Any])
async def create_template(
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Create a new template"""
    data = await request.json()

    validated_data = validate_template_data(data)
    structure_json = data.get('structure_json', '{}')
    dependencies_json = data.get('dependencies_json', '{}')
    is_public = data.get('is_public', True)

    try:
        json.loads(structure_json)
        json.loads(dependencies_json)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON format")

    # Create template
    template = Template(
        **validated_data,
        structure_json=structure_json,
        dependencies_json=dependencies_json,
        is_public=is_public,
        created_by=user_id,
        usage_count=0,
        rating='0'
    )

    db.add(template)
    db.commit()
    db.refresh(template)

    # Add tags if provided
    tags = data.get('tags', [])
    if tags:
        for tag_name in tags:
            tag = TemplateTag(template_id=template.id, tag=tag_name)
            db.add(tag)
        db.commit()

    return {
        "id": template.id,
        "name": template.name,
        "description": template.description,
        "category": template.category,
        "framework": template.framework,
        "is_public": template.is_public,
        "created_at": template.created_at.isoformat(),
        "message": "Template created successfully"
    }

@app.get("/templates/{template_id}", response_model=Dict[str, Any])
def get_template(
    template_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get template details"""
    template = get_template_with_access_check(template_id, user_id)

    # Get tags
    tags = [tag.tag for tag in template.tags]

    # Get creator info
    creator_info = None
    if template.creator:
        creator_info = {
            "id": template.creator.id,
            "email": template.creator.email,
            "first_name": template.creator.first_name,
            "last_name": template.creator.last_name
        }

    # Get usage stats
    usage_count = db.query(Project).filter(Project.template_id == template_id).count()

    return {
        "id": template.id,
        "name": template.name,
        "description": template.description,
        "category": template.category,
        "framework": template.framework,
        "preview_image_url": template.preview_image_url,
        "structure_json": json.loads(template.structure_json),
        "dependencies_json": json.loads(template.dependencies_json),
        "usage_count": usage_count,
        "rating": template.rating,
        "is_public": template.is_public,
        "tags": tags,
        "created_at": template.created_at.isoformat(),
        "updated_at": template.updated_at.isoformat(),
        "creator": creator_info
    }

@app.put("/templates/{template_id}", response_model=Dict[str, Any])
async def update_template(
    template_id: int,
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Update template (owner only)"""
    template = db.query(Template).filter(
        Template.id == template_id,
        Template.created_by == user_id
    ).first()

    if not template:
        raise HTTPException(status_code=404, detail="Template not found or access denied")

    data = await request.json()
    validated_data = validate_template_data(data)

    # Update core fields
    for field, value in validated_data.items():
        setattr(template, field, value)

    # Update optional fields
    if 'structure_json' in data:
        try:
            json.loads(data['structure_json'])
            template.structure_json = data['structure_json']
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid structure_json format")

    if 'dependencies_json' in data:
        try:
            json.loads(data['dependencies_json'])
            template.dependencies_json = data['dependencies_json']
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid dependencies_json format")

    if 'is_public' in data:
        template.is_public = data['is_public']

    template.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(template)

    # Update tags if provided
    if 'tags' in data:
        # Remove existing tags
        db.query(TemplateTag).filter(TemplateTag.template_id == template_id).delete()

        # Add new tags
        for tag_name in data['tags']:
            tag = TemplateTag(template_id=template_id, tag=tag_name)
            db.add(tag)

        db.commit()

    return {
        "message": "Template updated successfully",
        "template": {
            "id": template.id,
            "name": template.name,
            "description": template.description,
            "category": template.category,
            "framework": template.framework,
            "is_public": template.is_public,
            "updated_at": template.updated_at.isoformat()
        }
    }

@app.delete("/templates/{template_id}")
def delete_template(
    template_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Delete template (owner only)"""
    template = db.query(Template).filter(
        Template.id == template_id,
        Template.created_by == user_id
    ).first()

    if not template:
        raise HTTPException(status_code=404, detail="Template not found or access denied")

    # Check if template is being used by any projects
    usage_count = db.query(Project).filter(Project.template_id == template_id).count()
    if usage_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete template. It is being used by {usage_count} project(s)"
        )

    # Delete associated tags
    db.query(TemplateTag).filter(TemplateTag.template_id == template_id).delete()

    # Delete template
    db.delete(template)
    db.commit()

    return {"message": "Template deleted successfully"}

@app.get("/templates/{template_id}/structure")
def get_template_structure(
    template_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get template file structure"""
    template = get_template_with_access_check(template_id, user_id)

    return {
        "template_id": template_id,
        "structure": json.loads(template.structure_json),
        "dependencies": json.loads(template.dependencies_json)
    }

@app.post("/templates/{template_id}/fork")
async def fork_template(
    template_id: int,
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Create a copy of a template"""
    original_template = get_template_with_access_check(template_id, user_id)
    data = await request.json()

    new_name = data.get('name', f"{original_template.name} (Copy)")
    description = data.get('description', original_template.description)
    is_public = data.get('is_public', False)  # Forked templates default to private

    # Create forked template
    forked_template = Template(
        name=new_name,
        description=description,
        category=original_template.category,
        framework=original_template.framework,
        structure_json=original_template.structure_json,
        dependencies_json=original_template.dependencies_json,
        is_public=is_public,
        created_by=user_id,
        usage_count=0,
        rating='0'
    )

    db.add(forked_template)
    db.commit()
    db.refresh(forked_template)

    # Copy tags
    for tag in original_template.tags:
        forked_tag = TemplateTag(template_id=forked_template.id, tag=tag.tag)
        db.add(forked_tag)

    db.commit()

    return {
        "message": "Template forked successfully",
        "template": {
            "id": forked_template.id,
            "name": forked_template.name,
            "description": forked_template.description,
            "category": forked_template.category,
            "is_public": forked_template.is_public,
            "created_at": forked_template.created_at.isoformat()
        }
    }

@app.get("/templates/search")
def search_templates(
    query: str = Query(..., min_length=2, max_length=100),
    category: Optional[str] = Query(None),
    framework: Optional[str] = Query(None),
    limit: int = Query(10, le=50),
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Search templates by name, description, and tags"""
    search_query = f"%{query}%"

    # Search in template names and descriptions
    templates_query = db.query(Template).filter(
        db.and_(
            Template.is_public == True,  # Public templates
            db.or_(
                Template.name.ilike(search_query),
                Template.description.ilike(search_query)
            )
        )
    )

    # Include user's private templates
    private_query = db.query(Template).filter(
        Template.created_by == user_id,
        Template.is_public == False,
        db.or_(
            Template.name.ilike(search_query),
            Template.description.ilike(search_query)
        )
    )

    templates_query = templates_query.union(private_query)

    # Search by tags
    tagged_templates = db.query(Template).join(TemplateTag).filter(
        db.and_(
            TemplateTag.tag.ilike(search_query),
            Template.is_public == True
        )
    )

    tagged_private = db.query(Template).join(TemplateTag).filter(
        db.and_(
            TemplateTag.tag.ilike(search_query),
            Template.created_by == user_id,
            Template.is_public == False
        )
    )

    templates_query = templates_query.union(tagged_templates).union(tagged_private)

    # Apply additional filters
    if category:
        templates_query = templates_query.filter(Template.category == category)
    if framework:
        templates_query = templates_query.filter(Template.framework == framework)

    templates = templates_query.limit(limit).all()

    results = []
    for template in templates:
        # Get tags
        tags = [tag.tag for tag in template.tags]

        results.append({
            "id": template.id,
            "name": template.name,
            "description": template.description,
            "category": template.category,
            "framework": template.framework,
            "usage_count": template.usage_count,
            "rating": template.rating,
            "tags": tags,
            "created_at": template.created_at.isoformat()
        })

    return {"query": query, "results": results, "total": len(results)}

@app.get("/templates/categories")
def get_template_categories():
    """Get available template categories"""
    return {
        "categories": [
            {"key": "web", "name": "Web App", "description": "React, Vue, Angular applications"},
            {"key": "mobile", "name": "Mobile App", "description": "React Native, Flutter, Ionic"},
            {"key": "api", "name": "API", "description": "REST, GraphQL APIs"},
            {"key": "desktop", "name": "Desktop App", "description": "Electron, Tauri applications"}
        ]
    }

@app.get("/templates/frameworks")
def get_template_frameworks():
    """Get available frameworks"""
    return {
        "frameworks": [
            {"key": "react", "name": "React", "category": "web"},
            {"key": "vue", "name": "Vue.js", "category": "web"},
            {"key": "angular", "name": "Angular", "category": "web"},
            {"key": "svelte", "name": "Svelte", "category": "web"},
            {"key": "nextjs", "name": "Next.js", "category": "web"},
            {"key": "express", "name": "Express.js", "category": "api"},
            {"key": "flask", "name": "Flask", "category": "api"},
            {"key": "django", "name": "Django", "category": "api"},
            {"key": "electron", "name": "Electron", "category": "desktop"},
            {"key": "react-native", "name": "React Native", "category": "mobile"}
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
