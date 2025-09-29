#!/usr/bin/env python3
import sys
import os
import sqlite3
from pathlib import Path

def init_database():
    """Initialize DevAgent database with all required tables"""
    db_path = Path('.') / 'devagent.db'
    if db_path.exists():
        print("Database already exists. Skipping initialization.")
        return

    # Create database tables with proper schema
    conn = sqlite3.connect(str(db_path))

    # Users table
    conn.execute('''
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            full_name VARCHAR(100),
            email_verified BOOLEAN DEFAULT FALSE,
            verification_token VARCHAR(100),
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # User settings table
    conn.execute('''
        CREATE TABLE user_settings (
            user_id INTEGER PRIMARY KEY,
            theme VARCHAR(20) DEFAULT 'light',
            editor_font_size INTEGER DEFAULT 14,
            editor_font_family VARCHAR(50) DEFAULT 'Monaco',
            auto_save BOOLEAN DEFAULT TRUE,
            notifications_json TEXT DEFAULT '{}',
            keyboard_shortcuts_json TEXT DEFAULT '{}',
            workspace_layout VARCHAR(20) DEFAULT 'split',
            language VARCHAR(10) DEFAULT 'en',
            timezone VARCHAR(50) DEFAULT 'UTC',
            date_format VARCHAR(20) DEFAULT 'MM/dd/yyyy',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # Projects table
    conn.execute('''
        CREATE TABLE projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            description TEXT,
            owner_id INTEGER NOT NULL,
            template_id INTEGER,
            status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('draft', 'active', 'archived')),
            settings_json TEXT DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (owner_id) REFERENCES users(id),
            FOREIGN KEY (template_id) REFERENCES templates(id)
        )
    ''')

    # Templates table
    conn.execute('''
        CREATE TABLE templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(100) NOT NULL,
            description TEXT,
            category VARCHAR(20) NOT NULL CHECK (category IN ('web', 'mobile', 'api', 'desktop')),
            framework VARCHAR(50),
            preview_image_url VARCHAR(255),
            structure_json TEXT NOT NULL,
            dependencies_json TEXT DEFAULT '{}',
            is_public BOOLEAN DEFAULT TRUE,
            created_by INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users(id)
        )
    ''')

    # Project files table (simplified version)
    conn.execute('''
        CREATE TABLE project_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            path VARCHAR(500) NOT NULL,
            content TEXT,
            file_type VARCHAR(50),
            is_generated BOOLEAN DEFAULT FALSE,
            version INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id),
            UNIQUE(project_id, path)
        )
    ''')

    # Insert sample templates
    insert_sample_templates(conn)

    conn.commit()
    conn.close()

    print("✅ Database initialized successfully!")
    print("Tables created: users, user_settings, projects, templates, project_files")
    print("Sample templates inserted!")

def insert_sample_templates(conn):
    """Insert sample templates for demonstration"""
    sample_templates = [
        {
            'name': 'React Todo App',
            'description': 'A modern todo application built with React and TypeScript',
            'category': 'web',
            'framework': 'React',
            'structure_json': '{"src/App.tsx": "// Main App Component", "src/TodoList.tsx": "// Todo List Component", "package.json": "{\\"name\\": \\"react-todo\\", \\"version\\": \\"1.0.0\\"}"}',
            'dependencies_json': '{"react": "^18.0.0", "typescript": "^4.9.0"}',
            'created_by': None
        },
        {
            'name': 'Express API Server',
            'description': 'RESTful API server with Express.js and TypeScript',
            'category': 'api',
            'framework': 'Node.js',
            'structure_json': '{"server.ts": "// Express server setup", "routes/users.ts": "// User routes", "package.json": "{\\"name\\": \\"express-api\\", \\"version\\": \\"1.0.0\\"}"}',
            'dependencies_json': '{"express": "^4.18.0", "typescript": "^4.9.0", "@types/express": "^4.17.0"}',
            'created_by': None
        },
        {
            'name': 'Vue.js Dashboard',
            'description': 'Admin dashboard built with Vue.js 3 and Vuex',
            'category': 'web',
            'framework': 'Vue.js',
            'structure_json': '{"src/App.vue": "<template><div>Dashboard</div></template>", "src/store/index.js": "// Vuex store", "package.json": "{\\"name\\": \\"vue-dashboard\\", \\"version\\": \\"1.0.0\\"}"}',
            'dependencies_json': '{"vue": "^3.3.0", "vuex": "^4.1.0"}',
            'created_by': None
        }
    ]

    for template in sample_templates:
        conn.execute('''
            INSERT INTO templates (name, description, category, framework,
                                 structure_json, dependencies_json, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (template['name'], template['description'], template['category'],
              template['framework'], template['structure_json'],
              template['dependencies_json'], template['created_by']))

if __name__ == "__main__":
    init_database()
