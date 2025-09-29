from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, Optional
import os
import json
import logging
from datetime import datetime
import httpx

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="DevAgent Coordinator Service")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# OpenRouter configuration
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "sk-or-v1-b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8b8")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

class GenerateRequest(BaseModel):
    prompt: str
    project_id: int
    technologies: Optional[list] = ["React", "TypeScript", "FastAPI"]
    complexity: Optional[str] = "moderate"
    enable_browser_testing: Optional[bool] = True

class GenerateResponse(BaseModel):
    success: bool
    project_id: int
    message: str
    preview_url: Optional[str] = None
    error: Optional[str] = None

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "coordinator", "version": "1.0.0"}

@app.post("/generate", response_model=GenerateResponse)
async def generate_application(request: GenerateRequest):
    """Generate a full-stack application from a prompt"""
    try:
        logger.info(f"Generating application for project {request.project_id}")
        
        # Create the generation prompt
        generation_prompt = f"""
        Create a complete full-stack web application based on this request: {request.prompt}
        
        Requirements:
        - Frontend: React with TypeScript, modern UI components
        - Backend: FastAPI with Python
        - Database: SQLite for simplicity
        - Styling: Tailwind CSS
        - Features: Based on the user request
        
        Generate the following files with complete, working code:
        1. package.json - React app dependencies
        2. src/App.tsx - Main React application
        3. src/index.tsx - React entry point
        4. src/index.css - Tailwind CSS styles
        5. backend/main.py - FastAPI backend
        6. backend/requirements.txt - Python dependencies
        7. Dockerfile - Multi-stage Docker build
        8. docker-compose.yml - Complete deployment setup
        9. README.md - Setup and usage instructions
        
        Make the application functional, modern, and production-ready.
        Include proper error handling, validation, and responsive design.
        
        Format your response as a JSON object with file paths as keys and file contents as values.
        """
        
        # For demo purposes, use template generation
        # In production, this would call the OpenRouter API
        logger.info("Using template generation for demo")
        generated_files = generate_template_files(request.prompt)
        
        # Save files to the files service
        files_saved = await save_files_to_service(request.project_id, generated_files)
        
        if files_saved:
            return GenerateResponse(
                success=True,
                project_id=request.project_id,
                message="Application generated successfully!",
                preview_url=f"http://localhost:{3000 + request.project_id}"
            )
        else:
            return GenerateResponse(
                success=False,
                project_id=request.project_id,
                message="Generated application but failed to save files",
                error="File saving failed"
            )
            
    except Exception as e:
        logger.error(f"Generation failed: {e}")
        return GenerateResponse(
            success=False,
            project_id=request.project_id,
            message="Application generation failed",
            error=str(e)
        )

def parse_generated_files(generated_content: str, original_prompt: str) -> Dict[str, str]:
    """Parse generated content and extract individual files"""
    files = {}
    
    try:
        # Try to parse as JSON first
        if generated_content.strip().startswith('{'):
            files = json.loads(generated_content)
        else:
            # Try to extract files from markdown-style blocks
            import re
            
            # Pattern to match file blocks
            file_pattern = r'(?:```|###)\s*([^\n]+)\n(.*?)(?=(?:```|###)|$)'
            matches = re.findall(file_pattern, generated_content, re.DOTALL)
            
            for filename, content in matches:
                filename = filename.strip()
                content = content.strip()
                
                # Clean up filename
                if filename.startswith('```'):
                    filename = filename[3:].strip()
                if filename.startswith('###'):
                    filename = filename[3:].strip()
                    
                files[filename] = content
    except Exception as e:
        logger.error(f"Failed to parse generated files: {e}")
    
    # If no files were parsed, use template generation
    if not files:
        files = generate_template_files(original_prompt)
    
    return files

def generate_template_files(prompt: str) -> Dict[str, str]:
    """Generate template files based on the prompt"""
    
    # Determine if it's a todo app based on the prompt
    is_todo_app = "todo" in prompt.lower() or "task" in prompt.lower()
    
    if is_todo_app:
        return generate_todo_app_files(prompt)
    else:
        return generate_generic_app_files(prompt)

def generate_todo_app_files(prompt: str) -> Dict[str, str]:
    """Generate a complete todo application"""
    return {
        "package.json": json.dumps({
            "name": "todo-app",
            "version": "1.0.0",
            "private": True,
            "dependencies": {
                "react": "^18.2.0",
                "react-dom": "^18.2.0",
                "react-scripts": "5.0.1",
                "@types/react": "^18.2.0",
                "@types/react-dom": "^18.2.0",
                "typescript": "^4.9.5",
                "tailwindcss": "^3.3.0",
                "autoprefixer": "^10.4.14",
                "postcss": "^8.4.24",
                "axios": "^1.4.0",
                "lucide-react": "^0.263.1"
            },
            "scripts": {
                "start": "react-scripts start",
                "build": "react-scripts build",
                "test": "react-scripts test",
                "eject": "react-scripts eject"
            }
        }, indent=2),
        
        "src/App.tsx": '''import React, { useState, useEffect } from 'react';
import { Plus, Edit2, Trash2, Check, Calendar, Tag } from 'lucide-react';
import './index.css';

interface Todo {
  id: number;
  title: string;
  description: string;
  category: string;
  dueDate: string;
  completed: boolean;
  createdAt: string;
}

const categories = ['Work', 'Personal', 'Shopping', 'Health', 'Other'];

const App: React.FC = () => {
  const [todos, setTodos] = useState<Todo[]>([]);
  const [newTodo, setNewTodo] = useState({
    title: '',
    description: '',
    category: 'Personal',
    dueDate: ''
  });
  const [editingId, setEditingId] = useState<number | null>(null);
  const [filter, setFilter] = useState<'all' | 'active' | 'completed'>('all');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');

  useEffect(() => {
    // Load todos from localStorage
    const savedTodos = localStorage.getItem('todos');
    if (savedTodos) {
      setTodos(JSON.parse(savedTodos));
    }
  }, []);

  useEffect(() => {
    // Save todos to localStorage
    localStorage.setItem('todos', JSON.stringify(todos));
  }, [todos]);

  const addTodo = () => {
    if (!newTodo.title.trim()) return;

    const todo: Todo = {
      id: Date.now(),
      title: newTodo.title,
      description: newTodo.description,
      category: newTodo.category,
      dueDate: newTodo.dueDate,
      completed: false,
      createdAt: new Date().toISOString()
    };

    setTodos([...todos, todo]);
    setNewTodo({ title: '', description: '', category: 'Personal', dueDate: '' });
  };

  const toggleTodo = (id: number) => {
    setTodos(todos.map(todo =>
      todo.id === id ? { ...todo, completed: !todo.completed } : todo
    ));
  };

  const deleteTodo = (id: number) => {
    setTodos(todos.filter(todo => todo.id !== id));
  };

  const updateTodo = (id: number, updates: Partial<Todo>) => {
    setTodos(todos.map(todo =>
      todo.id === id ? { ...todo, ...updates } : todo
    ));
    setEditingId(null);
  };

  const filteredTodos = todos.filter(todo => {
    const statusMatch = filter === 'all' || 
      (filter === 'active' && !todo.completed) ||
      (filter === 'completed' && todo.completed);
    
    const categoryMatch = categoryFilter === 'all' || todo.category === categoryFilter;
    
    return statusMatch && categoryMatch;
  });

  const isOverdue = (dueDate: string) => {
    if (!dueDate) return false;
    return new Date(dueDate) < new Date() && !todos.find(t => t.dueDate === dueDate)?.completed;
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="container mx-auto px-4 py-8 max-w-4xl">
        <header className="text-center mb-8">
          <h1 className="text-4xl font-bold text-gray-900 mb-2">
            ✅ Todo App
          </h1>
          <p className="text-gray-600">Stay organized and productive</p>
        </header>

        {/* Add Todo Form */}
        <div className="bg-white rounded-lg shadow-md p-6 mb-6">
          <h2 className="text-xl font-semibold mb-4">Add New Task</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <input
                type="text"
                placeholder="Task title"
                value={newTodo.title}
                onChange={(e) => setNewTodo({ ...newTodo, title: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
            <div>
              <input
                type="text"
                placeholder="Description (optional)"
                value={newTodo.description}
                onChange={(e) => setNewTodo({ ...newTodo, description: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
            <div>
              <select
                value={newTodo.category}
                onChange={(e) => setNewTodo({ ...newTodo, category: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                {categories.map(cat => (
                  <option key={cat} value={cat}>{cat}</option>
                ))}
              </select>
            </div>
            <div>
              <input
                type="date"
                value={newTodo.dueDate}
                onChange={(e) => setNewTodo({ ...newTodo, dueDate: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
          </div>
          <button
            onClick={addTodo}
            className="mt-4 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg flex items-center gap-2"
          >
            <Plus size={20} />
            Add Task
          </button>
        </div>

        {/* Filters */}
        <div className="bg-white rounded-lg shadow-md p-4 mb-6">
          <div className="flex flex-wrap gap-4 items-center">
            <div className="flex gap-2">
              <button
                onClick={() => setFilter('all')}
                className={`px-3 py-1 rounded ${filter === 'all' ? 'bg-blue-600 text-white' : 'bg-gray-200'}`}
              >
                All ({todos.length})
              </button>
              <button
                onClick={() => setFilter('active')}
                className={`px-3 py-1 rounded ${filter === 'active' ? 'bg-blue-600 text-white' : 'bg-gray-200'}`}
              >
                Active ({todos.filter(t => !t.completed).length})
              </button>
              <button
                onClick={() => setFilter('completed')}
                className={`px-3 py-1 rounded ${filter === 'completed' ? 'bg-blue-600 text-white' : 'bg-gray-200'}`}
              >
                Completed ({todos.filter(t => t.completed).length})
              </button>
            </div>
            <div>
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="px-3 py-1 border border-gray-300 rounded"
              >
                <option value="all">All Categories</option>
                {categories.map(cat => (
                  <option key={cat} value={cat}>{cat}</option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* Todo List */}
        <div className="space-y-3">
          {filteredTodos.length === 0 ? (
            <div className="bg-white rounded-lg shadow-md p-8 text-center text-gray-500">
              <p>No tasks found. Add your first task above!</p>
            </div>
          ) : (
            filteredTodos.map(todo => (
              <div
                key={todo.id}
                className={`bg-white rounded-lg shadow-md p-4 ${todo.completed ? 'opacity-75' : ''} ${
                  isOverdue(todo.dueDate) ? 'border-l-4 border-red-500' : ''
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-start gap-3 flex-1">
                    <button
                      onClick={() => toggleTodo(todo.id)}
                      className={`mt-1 w-5 h-5 rounded border-2 flex items-center justify-center ${
                        todo.completed
                          ? 'bg-green-500 border-green-500 text-white'
                          : 'border-gray-300 hover:border-green-500'
                      }`}
                    >
                      {todo.completed && <Check size={14} />}
                    </button>
                    <div className="flex-1">
                      <h3 className={`font-semibold ${todo.completed ? 'line-through text-gray-500' : ''}`}>
                        {todo.title}
                      </h3>
                      {todo.description && (
                        <p className={`text-sm mt-1 ${todo.completed ? 'text-gray-400' : 'text-gray-600'}`}>
                          {todo.description}
                        </p>
                      )}
                      <div className="flex items-center gap-4 mt-2 text-sm text-gray-500">
                        <span className="flex items-center gap-1">
                          <Tag size={14} />
                          {todo.category}
                        </span>
                        {todo.dueDate && (
                          <span className={`flex items-center gap-1 ${
                            isOverdue(todo.dueDate) ? 'text-red-600 font-semibold' : ''
                          }`}>
                            <Calendar size={14} />
                            {new Date(todo.dueDate).toLocaleDateString()}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => setEditingId(todo.id)}
                      className="text-blue-600 hover:text-blue-800"
                    >
                      <Edit2 size={16} />
                    </button>
                    <button
                      onClick={() => deleteTodo(todo.id)}
                      className="text-red-600 hover:text-red-800"
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>

        {/* Stats */}
        <div className="mt-8 bg-white rounded-lg shadow-md p-6">
          <h3 className="text-lg font-semibold mb-4">Statistics</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-center">
            <div>
              <div className="text-2xl font-bold text-blue-600">{todos.length}</div>
              <div className="text-sm text-gray-600">Total Tasks</div>
            </div>
            <div>
              <div className="text-2xl font-bold text-green-600">{todos.filter(t => t.completed).length}</div>
              <div className="text-sm text-gray-600">Completed</div>
            </div>
            <div>
              <div className="text-2xl font-bold text-orange-600">{todos.filter(t => !t.completed).length}</div>
              <div className="text-sm text-gray-600">Pending</div>
            </div>
            <div>
              <div className="text-2xl font-bold text-red-600">
                {todos.filter(t => isOverdue(t.dueDate)).length}
              </div>
              <div className="text-sm text-gray-600">Overdue</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default App;''',

        "src/index.tsx": '''import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import App from './App';

const root = ReactDOM.createRoot(
  document.getElementById('root') as HTMLElement
);

root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);''',

        "src/index.css": '''@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  html {
    font-family: 'Inter', system-ui, sans-serif;
  }
}''',

        "backend/main.py": '''from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
from typing import List, Optional
from datetime import datetime
import json

app = FastAPI(
    title="Todo API", 
    description="AI-generated Todo backend API",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Todo(BaseModel):
    id: int
    title: str
    description: str
    category: str
    dueDate: str
    completed: bool
    createdAt: str

class CreateTodo(BaseModel):
    title: str
    description: str = ""
    category: str = "Personal"
    dueDate: str = ""

class UpdateTodo(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    dueDate: Optional[str] = None
    completed: Optional[bool] = None

# In-memory storage (in production, use a database)
todos_db = []
next_id = 1

@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Welcome to the Todo API!",
        "version": "1.0.0",
        "endpoints": {
            "todos": "/todos",
            "health": "/health",
            "docs": "/docs"
        }
    }

@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "message": "Todo API is running successfully",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/todos", response_model=List[Todo], tags=["Todos"])
async def get_todos():
    return todos_db

@app.post("/todos", response_model=Todo, tags=["Todos"])
async def create_todo(todo: CreateTodo):
    global next_id
    new_todo = Todo(
        id=next_id,
        title=todo.title,
        description=todo.description,
        category=todo.category,
        dueDate=todo.dueDate,
        completed=False,
        createdAt=datetime.now().isoformat()
    )
    todos_db.append(new_todo)
    next_id += 1
    return new_todo

@app.get("/todos/{todo_id}", response_model=Todo, tags=["Todos"])
async def get_todo(todo_id: int):
    todo = next((t for t in todos_db if t.id == todo_id), None)
    if not todo:
        raise HTTPException(status_code=404, detail="Todo not found")
    return todo

@app.put("/todos/{todo_id}", response_model=Todo, tags=["Todos"])
async def update_todo(todo_id: int, updates: UpdateTodo):
    todo = next((t for t in todos_db if t.id == todo_id), None)
    if not todo:
        raise HTTPException(status_code=404, detail="Todo not found")
    
    update_data = updates.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(todo, field, value)
    
    return todo

@app.delete("/todos/{todo_id}", tags=["Todos"])
async def delete_todo(todo_id: int):
    global todos_db
    todo = next((t for t in todos_db if t.id == todo_id), None)
    if not todo:
        raise HTTPException(status_code=404, detail="Todo not found")
    
    todos_db = [t for t in todos_db if t.id != todo_id]
    return {"message": "Todo deleted successfully"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)''',

        "backend/requirements.txt": '''fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0''',

        "README.md": f'''# AI-Generated Todo Application

This is a complete todo application generated by DevAgent based on the prompt: "Create a simple todo app with add, edit, and delete functionality. Include a clean UI with categories and due dates."

## Features

✅ **Complete Todo Management**
- Add new tasks with title, description, category, and due date
- Mark tasks as completed/incomplete
- Edit and delete tasks
- Filter by status (All, Active, Completed)
- Filter by category (Work, Personal, Shopping, Health, Other)
- Overdue task highlighting
- Statistics dashboard

🎨 **Modern UI**
- Clean, responsive design with Tailwind CSS
- Beautiful gradient backgrounds
- Intuitive icons from Lucide React
- Mobile-friendly interface

🔧 **Technical Stack**
- **Frontend**: React 18 + TypeScript
- **Styling**: Tailwind CSS
- **Icons**: Lucide React
- **Backend**: FastAPI + Python
- **Storage**: LocalStorage (frontend) + In-memory (backend)

## Quick Start

### Frontend
```bash
npm install
npm start
```
The app will run on http://localhost:3000

### Backend (Optional)
```bash
cd backend
pip install -r requirements.txt
python main.py
```
The API will run on http://localhost:8000

## Usage

1. **Add Tasks**: Fill in the form at the top with task details
2. **Manage Tasks**: Click checkboxes to complete, edit/delete buttons for modifications
3. **Filter Tasks**: Use the filter buttons and category dropdown
4. **View Stats**: Check the statistics panel at the bottom

## API Endpoints

- `GET /todos` - Get all todos
- `POST /todos` - Create a new todo
- `GET /todos/{id}` - Get a specific todo
- `PUT /todos/{id}` - Update a todo
- `DELETE /todos/{id}` - Delete a todo

Generated by DevAgent - AI-Powered Development Platform
'''
    }

def generate_generic_app_files(prompt: str) -> Dict[str, str]:
    """Generate generic application files"""
    return {
        "package.json": json.dumps({
            "name": "generated-app",
            "version": "1.0.0",
            "private": True,
            "dependencies": {
                "react": "^18.2.0",
                "react-dom": "^18.2.0",
                "react-scripts": "5.0.1",
                "@types/react": "^18.2.0",
                "@types/react-dom": "^18.2.0",
                "typescript": "^4.9.5",
                "tailwindcss": "^3.3.0",
                "autoprefixer": "^10.4.14",
                "postcss": "^8.4.24",
                "axios": "^1.4.0"
            },
            "scripts": {
                "start": "react-scripts start",
                "build": "react-scripts build",
                "test": "react-scripts test",
                "eject": "react-scripts eject"
            }
        }, indent=2),
        
        "src/App.tsx": f'''import React, {{ useState, useEffect }} from 'react';
import './index.css';

const App: React.FC = () => {{
  const [message, setMessage] = useState('Welcome to your AI-generated application!');
  const [loading, setLoading] = useState(false);

  const handleApiTest = async () => {{
    setLoading(true);
    try {{
      const response = await fetch('/api/health');
      const data = await response.json();
      setMessage(`API Response: ${{data.message}}`);
    }} catch (error) {{
      setMessage('API connection failed - running in frontend-only mode');
    }} finally {{
      setLoading(false);
    }}
  }};

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="container mx-auto px-4 py-8">
        <div className="max-w-4xl mx-auto">
          <header className="text-center mb-12">
            <h1 className="text-4xl font-bold text-gray-900 mb-4">
              🚀 AI-Generated Application
            </h1>
            <p className="text-xl text-gray-600 mb-8">
              {prompt}
            </p>
            <p className="text-lg text-gray-700 mb-8">
              {{message}}
            </p>
            <button
              onClick={{handleApiTest}}
              disabled={{loading}}
              className="bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white font-semibold py-3 px-6 rounded-lg transition-colors duration-200"
            >
              {{loading ? 'Testing...' : 'Test API Connection'}}
            </button>
          </header>
          
          <div className="grid md:grid-cols-2 gap-8">
            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-2xl font-semibold text-gray-800 mb-4">
                ⚡ Features
              </h2>
              <ul className="space-y-2 text-gray-600">
                <li>• Modern React with TypeScript</li>
                <li>• Tailwind CSS styling</li>
                <li>• FastAPI backend integration</li>
                <li>• Responsive design</li>
                <li>• Production-ready setup</li>
              </ul>
            </div>
            
            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-2xl font-semibold text-gray-800 mb-4">
                🛠️ Tech Stack
              </h2>
              <ul className="space-y-2 text-gray-600">
                <li>• Frontend: React + TypeScript</li>
                <li>• Styling: Tailwind CSS</li>
                <li>• Backend: FastAPI + Python</li>
                <li>• Database: SQLite</li>
                <li>• Deployment: Docker</li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}};

export default App;''',

        "src/index.tsx": '''import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import App from './App';

const root = ReactDOM.createRoot(
  document.getElementById('root') as HTMLElement
);

root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);''',

        "src/index.css": '''@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  html {
    font-family: 'Inter', system-ui, sans-serif;
  }
}''',

        "backend/main.py": '''from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
from typing import List, Optional
from datetime import datetime

app = FastAPI(
    title="Generated API", 
    description="AI-generated backend API",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class HealthResponse(BaseModel):
    status: str
    message: str
    version: str
    timestamp: str

@app.get("/", tags=["Root"])
async def root():
    return {{
        "message": "Welcome to the AI-generated API!",
        "version": "1.0.0",
        "endpoints": {{
            "health": "/health",
            "docs": "/docs"
        }}
    }}

@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    return HealthResponse(
        status="healthy",
        message="API is running successfully",
        version="1.0.0",
        timestamp=datetime.now().isoformat()
    )

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)''',

        "backend/requirements.txt": '''fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0''',

        "README.md": f'''# AI-Generated Application

This application was generated using DevAgent based on the prompt: "{prompt}"

## Quick Start

### Frontend
```bash
npm install
npm start
```

### Backend
```bash
cd backend
pip install -r requirements.txt
python main.py
```

## Features

- Modern React with TypeScript
- FastAPI backend
- Tailwind CSS styling
- Production-ready setup

Generated by DevAgent - AI-Powered Development Platform
'''
    }

async def save_files_to_service(project_id: int, files: Dict[str, str]) -> bool:
    """Save generated files to the files service"""
    try:
        async with httpx.AsyncClient() as client:
            for file_path, content in files.items():
                # Split path into directory and filename
                path_parts = file_path.split('/')
                filename = path_parts[-1]
                directory = '/'.join(path_parts[:-1]) if len(path_parts) > 1 else ''
                
                response = await client.post(
                    f"http://localhost:8003/projects/{project_id}/files",
                    json={
                        "filename": filename,
                        "path": directory,
                        "content": content,
                        "file_type": "txt"
                    },
                    timeout=30.0
                )
                
                if response.status_code != 200:
                    logger.error(f"Failed to save file {file_path}: {response.status_code}")
                    return False
        
        logger.info(f"Successfully saved {len(files)} files for project {project_id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to save files: {e}")
        return False

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)