
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, LargeBinary
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()

class Prompt(Base):
    __tablename__ = "prompts"
    id = Column(Integer, primary_key=True, index=True)
    user_prompt = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=True)

    # Simplified relationship - readonly access to plan
    plan = relationship("Plan", backref="prompts", uselist=False)


class Plan(Base):
    __tablename__ = "plans"
    id = Column(Integer, primary_key=True, index=True)
    plan_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class CodeGeneration(Base):
    __tablename__ = "code_generations"
    id = Column(Integer, primary_key=True, index=True)
    code_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    plan_id = Column(Integer, ForeignKey("plans.id"), unique=True)
    plan = relationship("Plan", back_populates="code")
    test_id = Column(Integer, ForeignKey("test_results.id"))
    test = relationship("TestResult", back_populates="code")

class TestResult(Base):
    __tablename__ = "test_results"
    id = Column(Integer, primary_key=True, index=True)
    result_json = Column(Text, nullable=False)
    passed = Column(String(5), nullable=False)  # 'True' or 'False'
    created_at = Column(DateTime, default=datetime.utcnow)
    code_id = Column(Integer, ForeignKey("code_generations.id"), unique=True)
    code = relationship("CodeGeneration", back_populates="test")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    email_verified = Column(Boolean, default=False)
    verification_token = Column(String, nullable=True)
    reset_token = Column(String, nullable=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    avatar_url = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    projects_owned = relationship("Project", back_populates="owner")
    project_collaborations = relationship("ProjectCollaborator", back_populates="user")


# ==========================================
# PHASE 1B: PROJECT MANAGEMENT SYSTEM
# ==========================================

class Project(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    template_id = Column(Integer, ForeignKey("templates.id"), nullable=True)
    status = Column(String(20), default='active')  # 'draft', 'active', 'archived'
    settings_json = Column(Text, default='{}')  # Project-specific settings
    is_public = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    owner = relationship("User", back_populates="projects_owned")
    template = relationship("Template", back_populates="projects")
    collaborators = relationship("ProjectCollaborator", back_populates="project")
    files = relationship("ProjectFile", back_populates="project")
    sessions = relationship("UserSession", back_populates="project")
    execution_logs = relationship("ExecutionLog", back_populates="project")


class ProjectCollaborator(Base):
    __tablename__ = "project_collaborators"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role = Column(String(20), default='editor')  # 'viewer', 'editor', 'admin'
    invited_at = Column(DateTime, default=datetime.utcnow)
    joined_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    project = relationship("Project", back_populates="collaborators")
    user = relationship("User", back_populates="project_collaborations")

    __table_args__ = ({"schema": None},)


# ==========================================
# PHASE 1B: TEMPLATES LIBRARY SYSTEM
# ==========================================

class Template(Base):
    __tablename__ = "templates"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=False)  # 'web', 'mobile', 'api', 'desktop'
    framework = Column(String(50), nullable=True)  # 'react', 'vue', 'angular', etc.
    preview_image_url = Column(String(255), nullable=True)
    structure_json = Column(Text, nullable=False)  # Template file structure
    dependencies_json = Column(Text, default='{}')  # Required packages
    is_public = Column(Boolean, default=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    usage_count = Column(Integer, default=0)
    rating = Column(String(10), default='0')  # Average rating out of 5
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    creator = relationship("User", back_populates="created_templates")
    projects = relationship("Project", back_populates="template")
    tags = relationship("TemplateTag", back_populates="template")


class TemplateTag(Base):
    __tablename__ = "template_tags"
    template_id = Column(Integer, ForeignKey("templates.id"), primary_key=True)
    tag = Column(String(50), primary_key=True)

    # Relationships
    template = relationship("Template", back_populates="tags")


# ==========================================
# PHASE 1B: ENHANCED FILE MANAGEMENT
# ==========================================

class ProjectFile(Base):
    __tablename__ = "project_files"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    path = Column(String(500), nullable=False)  # File path within project
    filename = Column(String(255), nullable=False)
    content = Column(Text, nullable=True)  # File content (for text files)
    file_type = Column(String(50), nullable=True)  # 'js', 'tsx', 'py', 'json', 'md', etc.
    is_generated = Column(Boolean, default=False)  # True if AI-generated
    size_bytes = Column(Integer, default=0)
    version = Column(Integer, default=1)
    last_modified = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    project = relationship("Project", back_populates="files")
    versions = relationship("FileVersion", back_populates="file")

    __table_args__ = ({"schema": None},)


class FileVersion(Base):
    __tablename__ = "file_versions"
    id = Column(Integer, primary_key=True, index=True)
    file_id = Column(Integer, ForeignKey("project_files.id"), nullable=False)
    version = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    change_description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    file = relationship("ProjectFile", back_populates="versions")
    user = relationship("User", back_populates="file_changes")


# ==========================================
# PHASE 1B: USER SETTINGS & SESSIONS
# ==========================================

class UserSettings(Base):
    __tablename__ = "user_settings"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    theme = Column(String(20), default='light')  # 'light', 'dark', 'auto'
    editor_font_size = Column(Integer, default=14)
    editor_font_family = Column(String(50), default='monospace')
    auto_save = Column(Boolean, default=True)
    notifications_json = Column(Text, default='{}')  # Notification preferences
    keyboard_shortcuts_json = Column(Text, default='{}')  # Custom shortcuts
    workspace_layout = Column(String(20), default='split')  # 'tabs', 'split', 'grid'
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="settings")


class UserSession(Base):
    __tablename__ = "user_sessions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True)
    session_type = Column(String(20), default='workspace')  # 'editor', 'workspace', 'viewer'
    session_token = Column(String(255), nullable=True)  # For real-time updates
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    activities_json = Column(Text, default='[]')  # Track user actions
    duration_minutes = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="sessions")
    project = relationship("Project", back_populates="sessions")


# ==========================================
# PHASE 1B: HELP & DOCUMENTATION SYSTEM
# ==========================================

class HelpArticle(Base):
    __tablename__ = "help_articles"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    slug = Column(String(200), unique=True, nullable=False)
    content_markdown = Column(Text, nullable=False)
    excerpt = Column(String(300), nullable=True)  # Short preview text
    category = Column(String(50), nullable=False)  # 'getting-started', 'editor', 'templates', etc.
    tags = Column(String(500), nullable=True)  # comma-separated tags
    is_published = Column(Boolean, default=True)
    view_count = Column(Integer, default=0)
    helpful_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    feedback = relationship("HelpArticleFeedback", back_populates="article")


class HelpArticleFeedback(Base):
    __tablename__ = "help_article_feedback"
    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("help_articles.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Anonymous allowed
    rating = Column(Integer, nullable=True)  # 1-5 stars
    comment = Column(Text, nullable=True)
    is_helpful = Column(Boolean, nullable=True)
    page_url = Column(String(500), nullable=True)  # Where feedback was given
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    article = relationship("HelpArticle", back_populates="feedback")
    user = relationship("User", back_populates="help_feedback")


# ==========================================
# PHASE 5: EXECUTION LOGGING
# ==========================================

class ExecutionLog(Base):
    __tablename__ = "execution_logs"
    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    iteration = Column(Integer, default=1)
    agent_name = Column(String(50), nullable=False)  # e.g., "Observer", "Coder"
    output = Column(Text, nullable=True)  # logs/results
    screenshot = Column(LargeBinary, nullable=True)  # base64 or bytes from BrowserTest
    errors = Column(Text, nullable=True)  # JSON or str from Observer
    timestamp = Column(DateTime, default=datetime.utcnow)

    # Relationship
    project = relationship("Project", back_populates="execution_logs")


# ==========================================
# BACK-POPULATION OF RELATIONSHIPS
# ==========================================

# Add missing relationships to existing models
User.created_templates = relationship("Template", back_populates="creator")
User.settings = relationship("UserSettings", back_populates="user")
User.sessions = relationship("UserSession", back_populates="user")
User.file_changes = relationship("FileVersion", back_populates="user")
User.help_feedback = relationship("HelpArticleFeedback", back_populates="user")
