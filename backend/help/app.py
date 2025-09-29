from fastapi import FastAPI, Depends, HTTPException, status, Query, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, text
from typing import List, Optional, Dict, Any
import json
from datetime import datetime

from ..database.database import get_db
from ..database.models import HelpArticle, HelpArticleFeedback, User

# Import auth dependencies
from ..auth.auth_dependencies import require_auth

app = FastAPI(title="DevAgent Help Service", version="1.0.0")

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

def get_help_article_with_access_check(article_id: int, check_published: bool = True) -> HelpArticle:
    """Get help article with access control"""
    with get_db() as db:
        article = db.query(HelpArticle).filter(HelpArticle.id == article_id).first()
        if not article:
            raise HTTPException(status_code=404, detail="Help article not found")

        if check_published and not article.is_published:
            raise HTTPException(status_code=404, detail="Help article not found")

        return article

def create_help_article_from_data(data: Dict[str, Any], user_id: int = None, db: Session = None) -> HelpArticle:
    """Create help article from validated data"""
    if not db:
        db = get_db()

    # Validate required fields
    title = data.get('title', '').strip()
    if not title:
        raise HTTPException(status_code=400, detail="Article title is required")

    if len(title) > 200:
        raise HTTPException(status_code=400, detail="Title too long (max 200 chars)")

    slug = data.get('slug', title.lower().replace(' ', '-').replace('_', '-'))
    if not slug or len(slug) > 200:
        raise HTTPException(status_code=400, detail="Invalid slug")

    content = data.get('content_markdown', '').strip()
    if not content:
        raise HTTPException(status_code=400, detail="Article content is required")

    category = data.get('category', '').strip()
    if not category:
        raise HTTPException(status_code=400, detail="Article category is required")

    # Create article
    article = HelpArticle(
        title=title,
        slug=slug,
        content_markdown=content,
        excerpt=data.get('excerpt', content[:300] + '...' if len(content) > 300 else content),
        category=category,
        tags=data.get('tags', '').strip(),
        is_published=data.get('is_published', True)
    )

    db.add(article)
    db.commit()
    db.refresh(article)

    return article

def check_admin_access(user_id: int) -> bool:
    """Check if user has admin access to help system"""
    # For now, all authenticated users can create/modify help articles
    # In production, this would check user roles
    return True

# ========================================================================
# HELP ARTICLES OPERATIONS
# ========================================================================

@app.get("/articles", response_model=List[Dict[str, Any]])
def list_help_articles(
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None, max_length=100),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: Session = Depends(get_db)
):
    """List help articles with filtering"""
    query = db.query(HelpArticle).filter(HelpArticle.is_published == True)

    if category:
        query = query.filter(HelpArticle.category == category)

    if search:
        search_term = f"%{search}%"
        query = query.filter(
            db.or_(
                HelpArticle.title.ilike(search_term),
                HelpArticle.content_markdown.ilike(search_term),
                HelpArticle.tags.ilike(search_term)
            )
        )

    articles = query.order_by(desc(HelpArticle.view_count), desc(HelpArticle.created_at)).offset(offset).limit(limit).all()

    result = []
    for article in articles:
        result.append({
            "id": article.id,
            "title": article.title,
            "slug": article.slug,
            "excerpt": article.excerpt,
            "category": article.category,
            "tags": article.tags.split(',') if article.tags else [],
            "view_count": article.view_count,
            "helpful_count": article.helpful_count,
            "created_at": article.created_at.isoformat(),
            "updated_at": article.updated_at.isoformat()
        })

    return result

@app.get("/articles/search")
def search_help_articles(
    query: str = Query(..., min_length=2, max_length=100),
    category: Optional[str] = Query(None),
    limit: int = Query(20, le=50),
    db: Session = Depends(get_db)
):
    """Advanced search in help articles"""
    search_term = f"%{query}%"

    # Search in titles, content, and tags
    title_search = db.query(HelpArticle).filter(
        HelpArticle.title.ilike(search_term),
        HelpArticle.is_published == True
    )

    content_search = db.query(HelpArticle).filter(
        HelpArticle.content_markdown.ilike(search_term),
        HelpArticle.is_published == True
    )

    tag_search = db.query(HelpArticle).filter(
        HelpArticle.tags.ilike(search_term),
        HelpArticle.is_published == True
    )

    # Combine and deduplicate results
    all_results = title_search.union(content_search).union(tag_search)

    if category:
        all_results = all_results.filter(HelpArticle.category == category)

    articles = all_results.order_by(desc(HelpArticle.view_count)).limit(limit).all()

    results = []
    for article in articles:
        # Find the best matching snippet
        content_lower = article.content_markdown.lower()
        query_lower = query.lower()

        if query_lower in content_lower:
            start_idx = content_lower.find(query_lower)
            snippet_start = max(0, start_idx - 50)
            snippet_end = min(len(article.content_markdown), start_idx + len(query) + 50)
            snippet = article.content_markdown[snippet_start:snippet_end]
        else:
            snippet = article.excerpt

        results.append({
            "id": article.id,
            "title": article.title,
            "slug": article.slug,
            "excerpt": article.excerpt,
            "snippet": snippet,
            "category": article.category,
            "tags": article.tags.split(',') if article.tags else [],
            "view_count": article.view_count,
            "created_at": article.created_at.isoformat()
        })

    return {
        "query": query,
        "results": results,
        "total": len(results)
    }

@app.get("/articles/{slug}", response_model=Dict[str, Any])
def get_help_article(
    slug: str,
    user_id: Optional[int] = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get help article by slug"""
    article = db.query(HelpArticle).filter(
        HelpArticle.slug == slug,
        HelpArticle.is_published == True
    ).first()

    if not article:
        raise HTTPException(status_code=404, detail="Help article not found")

    # Increment view count
    article.view_count += 1
    db.commit()

    return {
        "id": article.id,
        "title": article.title,
        "slug": article.slug,
        "content_markdown": article.content_markdown,
        "excerpt": article.excerpt,
        "category": article.category,
        "tags": article.tags.split(',') if article.tags else [],
        "view_count": article.view_count,
        "helpful_count": article.helpful_count,
        "created_at": article.created_at.isoformat(),
        "updated_at": article.updated_at.isoformat()
    }

@app.post("/articles/{article_id}/feedback", response_model=Dict[str, Any])
async def submit_article_feedback(
    article_id: int,
    request: Request,
    user_id: Optional[int] = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Submit feedback for help article"""
    article = get_help_article_with_access_check(article_id)

    data = await request.json()

    rating = data.get('rating')
    comment = data.get('comment', '')
    is_helpful = data.get('is_helpful')
    page_url = data.get('page_url')

    # Validate rating
    if rating is not None and (rating < 1 or rating > 5):
        raise HTTPException(status_code=400, detail="Rating must be between 1 and 5")

    # Create feedback
    feedback = HelpArticleFeedback(
        article_id=article_id,
        user_id=user_id if user_id else None,
        rating=rating,
        comment=comment.strip() if comment else None,
        is_helpful=is_helpful,
        page_url=page_url
    )

    db.add(feedback)
    db.commit()
    db.refresh(feedback)

    # Update helpful count if rating is provided
    if is_helpful is True:
        article.helpful_count += 1
    elif is_helpful is False:
        article.helpful_count = max(0, article.helpful_count - 1)

    db.commit()

    return {
        "message": "Feedback submitted successfully",
        "feedback_id": feedback.id,
        "article_id": article_id,
        "rating": rating,
        "is_helpful": is_helpful
    }

# ========================================================================
# ADMIN HELP MANAGEMENT (Would be protected in production)
# ========================================================================

@app.post("/articles", response_model=Dict[str, Any])
async def create_help_article(
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Create new help article"""
    if not check_admin_access(user_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    data = await request.json()
    article = create_help_article_from_data(data, user_id, db)

    return {
        "message": "Help article created successfully",
        "article": {
            "id": article.id,
            "title": article.title,
            "slug": article.slug,
            "category": article.category,
            "is_published": article.is_published,
            "created_at": article.created_at.isoformat()
        }
    }

@app.put("/articles/{article_id}", response_model=Dict[str, Any])
async def update_help_article(
    article_id: int,
    request: Request,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Update help article"""
    if not check_admin_access(user_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    article = db.query(HelpArticle).filter(HelpArticle.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="Help article not found")

    data = await request.json()

    # Update allowed fields
    updateable_fields = ['title', 'content_markdown', 'category', 'tags', 'is_published']

    for field in updateable_fields:
        if field in data:
            if field == 'content_markdown':
                setattr(article, field, data[field].strip())
                # Update excerpt
                excerpt_length = 300
                content = data[field].strip()
                article.excerpt = content[:excerpt_length] + '...' if len(content) > excerpt_length else content
            else:
                setattr(article, field, data[field])

    article.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(article)

    return {
        "message": "Help article updated successfully",
        "article": {
            "id": article.id,
            "title": article.title,
            "slug": article.slug,
            "category": article.category,
            "is_published": article.is_published,
            "updated_at": article.updated_at.isoformat()
        }
    }

@app.delete("/articles/{article_id}")
def delete_help_article(
    article_id: int,
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Delete help article"""
    if not check_admin_access(user_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    article = db.query(HelpArticle).filter(HelpArticle.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="Help article not found")

    # Delete associated feedback
    db.query(HelpArticleFeedback).filter(HelpArticleFeedback.article_id == article_id).delete()

    # Delete article
    db.delete(article)
    db.commit()

    return {"message": "Help article deleted successfully"}

# ========================================================================
# HELP CATEGORIES AND ANALYTICS
# ========================================================================

@app.get("/categories")
def get_help_categories():
    """Get available help categories"""
    return {
        "categories": [
            {"key": "getting-started", "name": "Getting Started", "description": "Basic setup and introduction"},
            {"key": "editor", "name": "Code Editor", "description": "Using the integrated code editor"},
            {"key": "templates", "name": "Templates", "description": "Creating and using project templates"},
            {"key": "projects", "name": "Projects", "description": "Managing projects and collaboration"},
            {"key": "files", "name": "Files", "description": "File management and versioning"},
            {"key": "settings", "name": "Settings", "description": "Configuring user and project settings"},
            {"key": "troubleshooting", "name": "Troubleshooting", "description": "Common issues and solutions"},
            {"key": "api", "name": "API Reference", "description": "Technical API documentation"}
        ]
    }

@app.get("/analytics")
def get_help_analytics(
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get help system analytics"""
    if not check_admin_access(user_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    # Total articles count
    total_articles = db.query(func.count(HelpArticle.id)).filter(
        HelpArticle.is_published == True
    ).scalar()

    # Draft articles count
    draft_articles = db.query(func.count(HelpArticle.id)).filter(
        HelpArticle.is_published == False
    ).scalar()

    # Total feedback count
    total_feedback = db.query(func.count(HelpArticleFeedback.id)).scalar()

    # Average rating
    avg_rating = db.query(func.avg(HelpArticleFeedback.rating)).filter(
        HelpArticleFeedback.rating.isnot(None)
    ).scalar()

    # Top viewed articles
    top_viewed = db.query(HelpArticle).filter(
        HelpArticle.is_published == True
    ).order_by(desc(HelpArticle.view_count)).limit(5).all()

    top_viewed_data = []
    for article in top_viewed:
        top_viewed_data.append({
            "id": article.id,
            "title": article.title,
            "slug": article.slug,
            "view_count": article.view_count,
            "helpful_count": article.helpful_count
        })

    # Recent feedback
    recent_feedback = db.query(HelpArticleFeedback).order_by(
        desc(HelpArticleFeedback.created_at)
    ).limit(10).all()

    recent_feedback_data = []
    for feedback in recent_feedback:
        recent_feedback_data.append({
            "id": feedback.id,
            "article_id": feedback.article_id,
            "article_title": feedback.article.title if feedback.article else "Unknown",
            "rating": feedback.rating,
            "is_helpful": feedback.is_helpful,
            "comment": feedback.comment[:100] + "..." if feedback.comment and len(feedback.comment) > 100 else feedback.comment,
            "created_at": feedback.created_at.isoformat()
        })

    return {
        "overview": {
            "total_articles": total_articles,
            "draft_articles": draft_articles,
            "total_feedback": total_feedback,
            "average_rating": float(avg_rating) if avg_rating else None
        },
        "top_viewed_articles": top_viewed_data,
        "recent_feedback": recent_feedback_data
    }

@app.get("/articles/{article_id}/feedback")
def get_article_feedback(
    article_id: int,
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    user_id: int = Depends(require_auth),
    db: Session = Depends(get_db)
):
    """Get feedback for specific article"""
    if not check_admin_access(user_id):
        raise HTTPException(status_code=403, detail="Admin access required")

    article = get_help_article_with_access_check(article_id, check_published=False)

    feedback = db.query(HelpArticleFeedback).filter(
        HelpArticleFeedback.article_id == article_id
    ).order_by(desc(HelpArticleFeedback.created_at)).offset(offset).limit(limit).all()

    feedback_data = []
    for fb in feedback:
        feedback_data.append({
            "id": fb.id,
            "rating": fb.rating,
            "comment": fb.comment,
            "is_helpful": fb.is_helpful,
            "page_url": fb.page_url,
            "user": {
                "id": fb.user.id,
                "email": fb.user.email
            } if fb.user else None,
            "created_at": fb.created_at.isoformat()
        })

    # Rating statistics
    ratings_count = db.query(
        HelpArticleFeedback.rating,
        func.count(HelpArticleFeedback.id)
    ).filter(
        HelpArticleFeedback.article_id == article_id,
        HelpArticleFeedback.rating.isnot(None)
    ).group_by(HelpArticleFeedback.rating).all()

    ratings_stats = {str(rating): count for rating, count in ratings_count}

    return {
        "article": {
            "id": article.id,
            "title": article.title,
            "category": article.category
        },
        "feedback": feedback_data,
        "ratings": ratings_stats
    }

@app.get("/quick-start")
def get_quick_start_guides():
    """Get quick start guides for new users"""
    return {
        "guides": [
            {
                "title": "Welcome to DevAgent",
                "description": "Get started with your first AI-powered development project",
                "slug": "welcome-to-devagent",
                "estimated_time": "5 minutes"
            },
            {
                "title": "Creating Your First Project",
                "description": "Learn how to create and configure your first project",
                "slug": "creating-your-first-project",
                "estimated_time": "3 minutes"
            },
            {
                "title": "Using the Code Editor",
                "description": "Master the integrated Lovable.ai-style code editor",
                "slug": "using-the-code-editor",
                "estimated_time": "10 minutes"
            },
            {
                "title": "Working with Templates",
                "description": "Explore and use pre-built project templates",
                "slug": "working-with-templates",
                "estimated_time": "5 minutes"
            }
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
