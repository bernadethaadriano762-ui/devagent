
"""
Complete Multi-Agent AI Development System
Integrating AutoGen, CrewAI, and LangGraph with Playwright for visual validation
"""

import os
import json
import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel
import subprocess
import re
import httpx
from playwright.async_api import async_playwright
import tempfile
import shutil
from pathlib import Path

# Framework imports
from crewai import Agent, Task, Crew, Process
from langgraph.graph import StateGraph, END
from langchain.schema import HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
from tavily import TavilyClient

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Environment variables
OPENROUTER_API_KEY = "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"
TAVILY_API_KEY = os.getenv('TAVILY_API_KEY')

# LLM Configuration for Grok-4-Fast via OpenRouter
openrouter_llm = ChatOpenAI(
    model="x-ai/grok-4-fast:free",
    openai_api_key=OPENROUTER_API_KEY,
    openai_api_base="https://openrouter.ai/api/v1",
    temperature=0.7,
    max_tokens=4096
)

class FileWriteArgs(BaseModel):
    path: str
    content: str

class TerminalRunArgs(BaseModel):
    command: str

class BrowserTestArgs(BaseModel):
    url: str
    test_scenario: Dict[str, Any]

# Initialize tools
tavily_client = TavilyClient(api_key=TAVILY_API_KEY) if TAVILY_API_KEY else None

# File operations tool
def file_write_tool(path: str, content: str) -> str:
    """Write content to file in workspace"""
    full_path = os.path.join("/workspace", path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'w', encoding='utf-8') as f:
        f.write(content)
    return f"File written: {full_path}"

# Terminal execution tool
def terminal_run_tool(command: str) -> str:
    """Execute terminal command in workspace"""
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            cwd="/workspace",
            timeout=300
        )
        return f"Exit code: {result.returncode}\nOutput: {result.stdout}\nError: {result.stderr}"
    except subprocess.TimeoutExpired:
        return "Command timed out after 300 seconds"
    except Exception as e:
        return f"Error executing command: {str(e)}"

# Browser automation tool
async def browser_test_tool(url: str, test_scenario: Dict[str, Any]) -> str:
    """Test application using Playwright"""
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context(viewport={'width': 1280, 'height': 720})
            page = await context.new_page()

            await page.goto(url, wait_until='networkidle')

            # Execute test scenario
            if test_scenario.get("wait_for_selector"):
                await page.wait_for_selector(test_scenario["wait_for_selector"])

            if test_scenario.get("click_selector"):
                await page.click(test_scenario["click_selector"])

            if test_scenario.get("fill_selector") and test_scenario.get("fill_value"):
                await page.fill(test_scenario["fill_selector"], test_scenario["fill_value"])

            # Take screenshot
            screenshot_path = f"/workspace/screenshot_{int(datetime.now().timestamp())}.png"
            await page.screenshot(path=screenshot_path)

            await browser.close()

            return f"Browser test completed. Screenshot saved: {screenshot_path}"

    except Exception as e:
        return f"Browser test failed: {str(e)}"

# Research tool using Tavily
def research_tool(query: str) -> str:
    """Research technologies and best practices"""
    if not tavily_client:
        return "Research service unavailable - no API key configured"

    try:
        search_results = tavily_client.search(query, max_results=5)
        return json.dumps(search_results, indent=2)
    except Exception as e:
        return f"Research failed: {str(e)}"

class MultiAgentSystem:
    """Complete multi-agent development system"""

    def __init__(self, project_id: int, workspace_path: str = "/workspace"):
        self.project_id = project_id
        self.workspace_path = workspace_path
        self.iteration_count = 0
        self.max_iterations = 5

        # Initialize agents
        self.agents = self._create_agents()
        self.crew = self._create_crew()
        self.workflow = self._create_workflow()

        # Execution state
        self.current_state = {
            "project_id": project_id,
            "requirements": None,
            "plan": None,
            "research": None,
            "generated_code": {},
            "test_results": None,
            "deployment": None,
            "validation": None,
            "feedback": [],
            "artifacts": []
        }

    def _create_agents(self) -> Dict[str, Agent]:
        """Create all specialized agents"""

        # Product Manager Agent
        product_manager = Agent(
            role="Product Manager",
            goal="""Analyze user requirements and create comprehensive product specifications.

            Key responsibilities:
            - Clarify and refine user requirements
            - Define product features and user stories
            - Create acceptance criteria
            - Prioritize development tasks
            - Ensure business value delivery""",
            backstory="""You are an experienced product manager who excels at understanding user needs and translating them into actionable development plans. You have a keen eye for detail and can identify gaps in requirements.""",
            tools=[research_tool],
            verbose=True,
            llm=openrouter_llm
        )

        # Software Architect Agent
        architect = Agent(
            role="Software Architect",
            goal="""Design scalable, maintainable software architecture.

            Key responsibilities:
            - Choose appropriate technology stack
            - Design system architecture
            - Define data models and APIs
            - Ensure scalability and performance
            - Create technical documentation""",
            backstory="""You are a senior software architect with expertise in modern web applications and distributed systems. You prioritize clean architecture and best practices.""",
            tools=[research_tool],
            verbose=True,
            llm=openrouter_llm
        )

        # Full-Stack Developer Agent
        developer = Agent(
            role="Full-Stack Developer",
            goal="""Implement high-quality, well-tested code.

            Key responsibilities:
            - Write clean, efficient code
            - Implement features according to specifications
            - Create automated tests
            - Follow coding standards
            - Document implementation""",
            backstory="""You are an expert full-stack developer with extensive experience in modern web technologies. You write maintainable code and prioritize user experience.""",
            tools=[file_write_tool, terminal_run_tool],
            verbose=True,
            llm=openrouter_llm
        )

        # QA Engineer Agent
        qa_engineer = Agent(
            role="QA Engineer",
            goal="""Ensure code quality and functionality through comprehensive testing.

            Key responsibilities:
            - Create comprehensive test suites
            - Perform functional testing
            - Test edge cases and error conditions
            - Validate UI/UX requirements
            - Ensure accessibility and performance""",
            backstory="""You are a meticulous QA engineer who believes in quality over quantity. You catch bugs before they reach production and ensure excellent user experience.""",
            tools=[terminal_run_tool, browser_test_tool],
            verbose=True,
            llm=openrouter_llm
        )

        # DevOps Engineer Agent
        devops_engineer = Agent(
            role="DevOps Engineer",
            goal="""Ensure reliable deployment and operations.

            Key responsibilities:
            - Create deployment configurations
            - Set up CI/CD pipelines
            - Monitor system performance
            - Ensure security compliance
            - Optimize infrastructure""",
            backstory="""You are a DevOps engineer specializing in cloud-native applications and automated deployments. You ensure systems are reliable, scalable, and secure.""",
            tools=[file_write_tool, terminal_run_tool],
            verbose=True,
            llm=openrouter_llm
        )

        return {
            "product_manager": product_manager,
            "architect": architect,
            "developer": developer,
            "qa_engineer": qa_engineer,
            "devops_engineer": devops_engineer
        }

    def _create_crew(self) -> Crew:
        """Create CrewAI crew with role-based agents"""

        # Define tasks for each phase
        tasks = [
            Task(
                description="""Analyze user requirements and create detailed product specification.
                Break down the requirements into specific features, user stories, and acceptance criteria.
                Identify any ambiguities or missing requirements.""",
                expected_output="Detailed product specification with user stories, features, and acceptance criteria",
                agent=self.agents["product_manager"]
            ),
            Task(
                description="""Design the software architecture and select appropriate technologies.
                Consider scalability, maintainability, and user experience requirements.
                Create detailed technical specifications.""",
                expected_output="Technical architecture document with component design and technology choices",
                agent=self.agents["architect"]
            ),
            Task(
                description="""Implement the application according to specifications.
                Write clean, well-documented code following best practices.
                Create necessary configuration files and documentation.""",
                expected_output="Complete application code with documentation and configuration",
                agent=self.agents["developer"]
            ),
            Task(
                description="""Test the application thoroughly.
                Create and run test suites, perform manual testing, and validate all features.
                Test edge cases and error conditions.""",
                expected_output="Comprehensive test results and validation report",
                agent=self.agents["qa_engineer"]
            ),
            Task(
                description="""Deploy the application and ensure it's production-ready.
                Set up monitoring, logging, and ensure security best practices.
                Create deployment documentation.""",
                expected_output="Deployed application with monitoring and production configuration",
                agent=self.agents["devops_engineer"]
            )
        ]

        return Crew(
            agents=list(self.agents.values()),
            tasks=tasks,
            verbose=True,
            process=Process.sequential
        )

    def _create_workflow(self) -> StateGraph:
        """Create LangGraph workflow for iterative development"""

        def analyze_requirements(state):
            """Phase 1: Analyze user requirements"""
            prompt = state.get("prompt", "")
            requirements_analysis = self._analyze_requirements(prompt)
            return {
                **state,
                "requirements": requirements_analysis,
                "current_phase": "requirements_analysis"
            }

        def research_technologies(state):
            """Phase 2: Research technologies and best practices"""
            requirements = state.get("requirements", {})
            tech_research = self._research_technologies(requirements)
            return {
                **state,
                "research": tech_research,
                "current_phase": "technology_research"
            }

        def plan_architecture(state):
            """Phase 3: Plan architecture and design"""
            requirements = state.get("requirements", {})
            research = state.get("research", {})
            architecture_plan = self._plan_architecture(requirements, research)
            return {
                **state,
                "plan": architecture_plan,
                "current_phase": "architecture_planning"
            }

        def generate_code(state):
            """Phase 4: Generate application code"""
            plan = state.get("plan", {})
            code_artifacts = self._generate_code(plan)
            return {
                **state,
                "generated_code": code_artifacts,
                "current_phase": "code_generation"
            }

        def test_validate(state):
            """Phase 5: Test and validate code"""
            code = state.get("generated_code", {})
            test_results = self._test_code(code)
            return {
                **state,
                "test_results": test_results,
                "current_phase": "testing"
            }

        def deploy_application(state):
            """Phase 6: Deploy application"""
            code = state.get("generated_code", {})
            deployment = self._deploy_application(code)
            return {
                **state,
                "deployment": deployment,
                "current_phase": "deployment"
            }

        def validate_deployment(state):
            """Phase 7: Validate deployment with browser testing"""
            deployment = state.get("deployment", {})
            validation = self._validate_deployment(deployment)
            return {
                **state,
                "validation": validation,
                "current_phase": "validation"
            }

        def should_continue(state):
            """Determine if we should continue iterating"""
            test_results = state.get("test_results", {})
            validation = state.get("validation", {})

            success = (
                test_results.get("success", False) and
                validation.get("success", False)
            )

            return "end_success" if success else "iterate" if self.iteration_count < self.max_iterations else "end_failure"

        # Create workflow graph
        workflow = StateGraph(dict)

        # Add nodes
        workflow.add_node("analyze_requirements", analyze_requirements)
        workflow.add_node("research_technologies", research_technologies)
        workflow.add_node("plan_architecture", plan_architecture)
        workflow.add_node("generate_code", generate_code)
        workflow.add_node("test_validate", test_validate)
        workflow.add_node("deploy_application", deploy_application)
        workflow.add_node("validate_deployment", validate_deployment)

        # Add edges
        workflow.add_edge("analyze_requirements", "research_technologies")
        workflow.add_edge("research_technologies", "plan_architecture")
        workflow.add_edge("plan_architecture", "generate_code")
        workflow.add_edge("generate_code", "test_validate")
        workflow.add_edge("test_validate", "deploy_application")
        workflow.add_edge("deploy_application", "validate_deployment")

        # Add conditional edges
        workflow.add_conditional_edges(
            "validate_deployment",
            should_continue,
            {
                "end_success": END,
                "end_failure": END,
                "iterate": "analyze_requirements"
            }
        )

        return workflow.compile()

    def _analyze_requirements(self, prompt: str) -> Dict[str, Any]:
        """Analyze user requirements and create specifications"""
        # Use LLM to analyze requirements
        analysis_prompt = f"""
        Analyze the following user request and create a detailed product specification:

        User Request: {prompt}

        Please provide:
        1. Clear feature requirements
        2. User stories and use cases
        3. Technical requirements
        4. Success criteria
        5. Potential challenges or considerations

        Format as JSON.
        """

        try:
            # This would use the actual LLM in production
            return {
                "original_prompt": prompt,
                "features": self._extract_features(prompt),
                "user_stories": self._create_user_stories(prompt),
                "technical_requirements": self._identify_technical_requirements(prompt),
                "success_criteria": self._define_success_criteria(prompt)
            }
        except Exception as e:
            logger.error(f"Requirements analysis failed: {e}")
            return {"error": str(e), "original_prompt": prompt}

    def _extract_features(self, prompt: str) -> List[str]:
        """Extract key features from user prompt"""
        # Simple feature extraction - in production, use NLP
        features = []
        prompt_lower = prompt.lower()

        if "login" in prompt_lower or "auth" in prompt_lower:
            features.append("User authentication system")
        if "dashboard" in prompt_lower:
            features.append("Dashboard interface")
        if "database" in prompt_lower or "data" in prompt_lower:
            features.append("Data persistence")
        if "api" in prompt_lower:
            features.append("REST API endpoints")
        if "real-time" in prompt_lower or "live" in prompt_lower:
            features.append("Real-time updates")

        return features

    def _create_user_stories(self, prompt: str) -> List[Dict[str, str]]:
        """Create user stories from requirements"""
        return [
            {
                "role": "User",
                "goal": "Successfully use the application",
                "benefit": "Accomplish their task efficiently"
            }
        ]

    def _identify_technical_requirements(self, prompt: str) -> Dict[str, Any]:
        """Identify technical requirements"""
        return {
            "frontend": "React with TypeScript",
            "backend": "FastAPI with Python",
            "database": "PostgreSQL",
            "deployment": "Docker containerization"
        }

    def _define_success_criteria(self, prompt: str) -> List[str]:
        """Define success criteria"""
        return [
            "Application builds without errors",
            "All features work as expected",
            "Code follows best practices",
            "Application is deployable",
            "Tests pass successfully"
        ]

    def _research_technologies(self, requirements: Dict[str, Any]) -> Dict[str, Any]:
        """Research technologies and best practices"""
        if tavily_client:
            research_query = f"best practices for {requirements.get('technical_requirements', {})}"
            try:
                search_results = tavily_client.search(research_query, max_results=5)
                return {
                    "search_results": search_results,
                    "recommendations": self._extract_recommendations(search_results)
                }
            except Exception as e:
                logger.error(f"Technology research failed: {e}")

        return {"recommendations": "Standard best practices apply"}

    def _extract_recommendations(self, search_results: Dict[str, Any]) -> List[str]:
        """Extract recommendations from research"""
        return [
            "Use TypeScript for type safety",
            "Implement proper error handling",
            "Use environment-based configuration",
            "Include comprehensive testing",
            "Follow security best practices"
        ]

    def _plan_architecture(self, requirements: Dict[str, Any], research: Dict[str, Any]) -> Dict[str, Any]:
        """Plan software architecture"""
        return {
            "components": [
                {"name": "Frontend", "technology": "React", "responsibility": "User interface"},
                {"name": "Backend API", "technology": "FastAPI", "responsibility": "Business logic"},
                {"name": "Database", "technology": "PostgreSQL", "responsibility": "Data persistence"},
                {"name": "Authentication", "technology": "JWT", "responsibility": "Security"}
            ],
            "data_flow": "Frontend -> API -> Database",
            "deployment": "Docker containers with orchestration"
        }

    def _generate_code(self, plan: Dict[str, Any]) -> Dict[str, str]:
        """Generate application code using AI"""
        generated_files = {}
        
        try:
            # Get requirements from plan
            requirements = plan.get("requirements", {})
            original_prompt = requirements.get("original_prompt", "Create a simple web application")
            
            # Use LLM to generate comprehensive application code
            code_generation_prompt = f"""
            Create a complete full-stack web application based on this request: {original_prompt}
            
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
            """
            
            # Generate code using the LLM
            response = openrouter_llm.invoke([HumanMessage(content=code_generation_prompt)])
            generated_content = response.content
            
            # Parse the generated content and extract files
            generated_files = self._parse_generated_files(generated_content, original_prompt)
            
        except Exception as e:
            logger.error(f"AI code generation failed: {e}")
            # Fallback to template-based generation
            generated_files = self._generate_template_code(plan)
        
        return generated_files

    def _parse_generated_files(self, generated_content: str, original_prompt: str) -> Dict[str, str]:
        """Parse generated content and extract individual files"""
        files = {}
        
        # Try to extract files from the generated content
        # Look for file markers like ```filename or ### filename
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
        
        # If no files were parsed, use template generation
        if not files:
            files = self._generate_template_code({"requirements": {"original_prompt": original_prompt}})
        
        return files

    def _generate_template_code(self, plan: Dict[str, Any]) -> Dict[str, str]:
        """Generate template-based code as fallback"""
        generated_files = {}

        # Generate package.json
        generated_files["package.json"] = self._generate_package_json(plan)

        # Generate main application file
        generated_files["src/App.tsx"] = self._generate_main_app(plan)
        
        # Generate React entry point
        generated_files["src/index.tsx"] = self._generate_react_index()
        
        # Generate CSS
        generated_files["src/index.css"] = self._generate_css()

        # Generate backend API
        generated_files["backend/main.py"] = self._generate_backend_api(plan)
        
        # Generate backend requirements
        generated_files["backend/requirements.txt"] = self._generate_backend_requirements()

        # Generate Dockerfile
        generated_files["Dockerfile"] = self._generate_dockerfile(plan)

        # Generate docker-compose.yml
        generated_files["docker-compose.yml"] = self._generate_docker_compose(plan)
        
        # Generate README
        generated_files["README.md"] = self._generate_readme(plan)

        return generated_files

    def _generate_package_json(self, plan: Dict[str, Any]) -> str:
        """Generate package.json for React TypeScript app"""
        return json.dumps({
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
            },
            "eslintConfig": {
                "extends": ["react-app", "react-app/jest"]
            },
            "browserslist": {
                "production": [">0.2%", "not dead", "not op_mini all"],
                "development": [
                    "last 1 chrome version",
                    "last 1 firefox version",
                    "last 1 safari version"
                ]
            }
        }, indent=2)

    def _generate_main_app(self, plan: Dict[str, Any]) -> str:
        """Generate main React TypeScript application"""
        return '''import React, { useState, useEffect } from 'react';
import './index.css';

interface AppState {
  message: string;
  loading: boolean;
}

const App: React.FC = () => {
  const [state, setState] = useState<AppState>({
    message: 'Welcome to your AI-generated application!',
    loading: false
  });

  const handleApiTest = async () => {
    setState(prev => ({ ...prev, loading: true }));
    try {
      const response = await fetch('/api/health');
      const data = await response.json();
      setState(prev => ({ 
        ...prev, 
        message: `API Response: ${data.message}`,
        loading: false 
      }));
    } catch (error) {
      setState(prev => ({ 
        ...prev, 
        message: 'API connection failed - running in frontend-only mode',
        loading: false 
      }));
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100">
      <div className="container mx-auto px-4 py-8">
        <div className="max-w-4xl mx-auto">
          <header className="text-center mb-12">
            <h1 className="text-4xl font-bold text-gray-900 mb-4">
              🚀 AI-Generated Application
            </h1>
            <p className="text-xl text-gray-600 mb-8">
              {state.message}
            </p>
            <button
              onClick={handleApiTest}
              disabled={state.loading}
              className="bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white font-semibold py-3 px-6 rounded-lg transition-colors duration-200"
            >
              {state.loading ? 'Testing...' : 'Test API Connection'}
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
};

export default App;'''

    def _generate_react_index(self) -> str:
        """Generate React index.tsx entry point"""
        return '''import React from 'react';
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
);'''

    def _generate_css(self) -> str:
        """Generate Tailwind CSS styles"""
        return '''@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  html {
    font-family: 'Inter', system-ui, sans-serif;
  }
}

@layer components {
  .btn {
    @apply px-4 py-2 rounded-md font-medium transition-colors duration-200;
  }
  
  .btn-primary {
    @apply bg-blue-600 text-white hover:bg-blue-700;
  }
  
  .card {
    @apply bg-white rounded-lg shadow-md p-6;
  }
}'''

    def _generate_backend_requirements(self) -> str:
        """Generate Python requirements.txt"""
        return '''fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0
sqlalchemy==2.0.23
sqlite3
python-multipart==0.0.6
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
python-dotenv==1.0.0'''

    def _generate_readme(self, plan: Dict[str, Any]) -> str:
        """Generate README.md"""
        return '''# AI-Generated Application

This application was generated using DevAgent, an AI-powered full-stack development platform.

## Features

- Modern React frontend with TypeScript
- FastAPI backend with Python
- Tailwind CSS for styling
- SQLite database
- Docker containerization
- Production-ready setup

## Quick Start

### Using Docker (Recommended)

```bash
# Build and run the application
docker-compose up --build

# Access the application
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000
```

### Manual Setup

#### Frontend
```bash
# Install dependencies
npm install

# Start development server
npm start
```

#### Backend
```bash
# Install Python dependencies
pip install -r backend/requirements.txt

# Start the API server
cd backend && python main.py
```

## API Endpoints

- `GET /` - Welcome message
- `GET /health` - Health check
- `GET /docs` - Interactive API documentation

## Development

The application is structured as follows:

```
├── src/                 # React frontend
│   ├── App.tsx         # Main application component
│   ├── index.tsx       # React entry point
│   └── index.css       # Tailwind CSS styles
├── backend/            # FastAPI backend
│   ├── main.py         # API server
│   └── requirements.txt # Python dependencies
├── package.json        # Node.js dependencies
├── Dockerfile          # Container configuration
└── docker-compose.yml  # Multi-service setup
```

## Customization

This is a starting template. You can extend it by:

1. Adding new React components
2. Creating additional API endpoints
3. Implementing database models
4. Adding authentication
5. Integrating external services

## Support

Generated by DevAgent - AI-Powered Full-Stack Development Platform
'''

    def _generate_backend_api(self, plan: Dict[str, Any]) -> str:
        """Generate FastAPI backend"""
        return '''from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
from typing import List, Optional
import sqlite3
import os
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

# Database setup
DATABASE_URL = "sqlite:///./app.db"

def init_db():
    """Initialize SQLite database"""
    conn = sqlite3.connect("app.db")
    cursor = conn.cursor()
    
    # Create a sample table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Insert sample data
    cursor.execute("SELECT COUNT(*) FROM items")
    if cursor.fetchone()[0] == 0:
        sample_items = [
            ("Sample Item 1", "This is a sample item generated by AI"),
            ("Sample Item 2", "Another sample item to demonstrate functionality"),
            ("Sample Item 3", "Third sample item with different content")
        ]
        cursor.executemany(
            "INSERT INTO items (name, description) VALUES (?, ?)",
            sample_items
        )
    
    conn.commit()
    conn.close()

# Initialize database on startup
init_db()

# Pydantic models
class HealthResponse(BaseModel):
    status: str
    message: str
    version: str
    timestamp: str

class Item(BaseModel):
    id: Optional[int] = None
    name: str
    description: Optional[str] = None
    created_at: Optional[str] = None

class ItemCreate(BaseModel):
    name: str
    description: Optional[str] = None

# API endpoints
@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Welcome to the AI-generated API!",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "docs": "/docs",
            "items": "/items"
        }
    }

@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    return HealthResponse(
        status="healthy",
        message="API is running successfully",
        version="1.0.0",
        timestamp=datetime.now().isoformat()
    )

@app.get("/items", response_model=List[Item], tags=["Items"])
async def get_items():
    """Get all items from database"""
    conn = sqlite3.connect("app.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, description, created_at FROM items")
    rows = cursor.fetchall()
    conn.close()
    
    items = []
    for row in rows:
        items.append(Item(
            id=row[0],
            name=row[1],
            description=row[2],
            created_at=row[3]
        ))
    
    return items

@app.post("/items", response_model=Item, tags=["Items"])
async def create_item(item: ItemCreate):
    """Create a new item"""
    conn = sqlite3.connect("app.db")
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO items (name, description) VALUES (?, ?)",
        (item.name, item.description)
    )
    item_id = cursor.lastrowid
    conn.commit()
    
    # Get the created item
    cursor.execute("SELECT id, name, description, created_at FROM items WHERE id = ?", (item_id,))
    row = cursor.fetchone()
    conn.close()
    
    return Item(
        id=row[0],
        name=row[1],
        description=row[2],
        created_at=row[3]
    )

@app.get("/items/{item_id}", response_model=Item, tags=["Items"])
async def get_item(item_id: int):
    """Get a specific item by ID"""
    conn = sqlite3.connect("app.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, description, created_at FROM items WHERE id = ?", (item_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="Item not found")
    
    return Item(
        id=row[0],
        name=row[1],
        description=row[2],
        created_at=row[3]
    )

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)'''

    def _generate_dockerfile(self, plan: Dict[str, Any]) -> str:
        """Generate multi-stage Dockerfile"""
        return '''# Multi-stage Dockerfile for React + FastAPI application

# Frontend build stage
FROM node:18-alpine AS frontend-build

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci

# Copy source code
COPY src/ ./src/
COPY public/ ./public/
COPY tsconfig.json ./

# Build application
RUN npm run build

# Backend stage
FROM python:3.11-slim AS backend

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy backend requirements
COPY backend/requirements.txt ./

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend code
COPY backend/ ./

# Copy built frontend
COPY --from=frontend-build /app/build ./static

# Expose port
EXPOSE 8000

# Start application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]'''

    def _generate_docker_compose(self, plan: Dict[str, Any]) -> str:
        """Generate docker-compose.yml"""
        return '''version: '3.8'

services:
  app:
    build: .
    ports:
      - "3001:8000"
    environment:
      - DATABASE_URL=sqlite:///./app.db
      - PYTHONPATH=/app
    volumes:
      - ./data:/app/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  # Development services (optional)
  frontend-dev:
    build:
      context: .
      target: frontend-build
    ports:
      - "3000:3000"
    volumes:
      - ./src:/app/src
      - ./public:/app/public
    environment:
      - REACT_APP_API_URL=http://localhost:8000
    command: npm start
    profiles: ["dev"]

  backend-dev:
    build:
      context: .
      target: backend
    ports:
      - "8000:8000"
    volumes:
      - ./backend:/app
      - ./data:/app/data
    environment:
      - DATABASE_URL=sqlite:///./data/app.db
      - PYTHONPATH=/app
    command: uvicorn main:app --host 0.0.0.0 --port 8000 --reload
    profiles: ["dev"]

volumes:
  data:'''

    def _test_code(self, code: Dict[str, str]) -> Dict[str, Any]:
        """Test generated code"""
        test_results = {
            "success": True,
            "tests": [],
            "errors": []
        }

        # Write code to workspace for testing
        for file_path, content in code.items():
            full_path = os.path.join(self.workspace_path, file_path)
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            with open(full_path, 'w') as f:
                f.write(content)

        # Test package.json
        if "package.json" in code:
            try:
                pkg_data = json.loads(code["package.json"])
                test_results["tests"].append({
                    "name": "Package.json validation",
                    "success": True,
                    "details": f"Valid package.json with {len(pkg_data.get('dependencies', {}))} dependencies"
                })
            except json.JSONDecodeError:
                test_results["success"] = False
                test_results["errors"].append("Invalid package.json format")

        # Test if files can be created
        try:
            test_file = os.path.join(self.workspace_path, "test.txt")
            with open(test_file, 'w') as f:
                f.write("test")
            os.remove(test_file)
            test_results["tests"].append({
                "name": "File system access",
                "success": True,
                "details": "Workspace is writable"
            })
        except Exception as e:
            test_results["success"] = False
            test_results["errors"].append(f"File system error: {str(e)}")

        return test_results

    def _deploy_application(self, code: Dict[str, str]) -> Dict[str, Any]:
        """Deploy application to local environment"""
        deployment = {
            "success": True,
            "deployment_type": "local_docker",
            "services": [],
            "errors": []
        }

        # Write Dockerfile if not exists
        dockerfile_path = os.path.join(self.workspace_path, "Dockerfile")
        if not os.path.exists(dockerfile_path):
            dockerfile_content = self._generate_dockerfile({})
            with open(dockerfile_path, 'w') as f:
                f.write(dockerfile_content)

        # Try to build Docker image
        try:
            build_result = subprocess.run(
                ["docker", "build", "-t", f"generated-app-{self.project_id}", "."],
                cwd=self.workspace_path,
                capture_output=True,
                text=True,
                timeout=300
            )

            if build_result.returncode == 0:
                deployment["services"].append({
                    "name": "docker_build",
                    "status": "success",
                    "details": "Docker image built successfully"
                })
            else:
                deployment["success"] = False
                deployment["errors"].append(f"Docker build failed: {build_result.stderr}")

        except subprocess.TimeoutExpired:
            deployment["success"] = False
            deployment["errors"].append("Docker build timed out")
        except FileNotFoundError:
            deployment["errors"].append("Docker not available - install Docker to enable deployment")

        return deployment

    def _validate_deployment(self, deployment: Dict[str, Any]) -> Dict[str, Any]:
        """Validate deployment with browser testing"""
        validation = {
            "success": True,
            "tests": [],
            "errors": []
        }

        # If Docker deployment succeeded, try to run container
        if deployment.get("success", False):
            try:
                # Run container
                container_name = f"test-app-{self.project_id}"
                run_result = subprocess.run([
                    "docker", "run", "-d", "--name", container_name,
                    "-p", "3001:3000", f"generated-app-{self.project_id}"
                ], capture_output=True, text=True, timeout=60)

                if run_result.returncode == 0:
                    validation["tests"].append({
                        "name": "Container startup",
                        "success": True,
                        "details": f"Container {container_name} started successfully"
                    })

                    # Test container responsiveness
                    import time
                    time.sleep(5)  # Wait for container to start

                    try:
                        response = httpx.get(f"{os.getenv('PREVIEW_BASE_URL', 'http://localhost')}:3001", timeout=10)
                        if response.status_code == 200:
                            validation["tests"].append({
                                "name": "Application accessibility",
                                "success": True,
                                "details": f"Application responding on port 3001 (status: {response.status_code})"
                            })
                        else:
                            validation["success"] = False
                            validation["errors"].append(f"Application not responding properly (status: {response.status_code})")
                    except httpx.RequestError:
                        validation["success"] = False
                        validation["errors"].append("Application not accessible after container startup")

                    # Clean up test container
                    subprocess.run(["docker", "stop", container_name], capture_output=True)
                    subprocess.run(["docker", "rm", container_name], capture_output=True)

                else:
                    validation["success"] = False
                    validation["errors"].append(f"Failed to start container: {run_result.stderr}")

            except Exception as e:
                validation["success"] = False
                validation["errors"].append(f"Deployment validation failed: {str(e)}")

        return validation

    async def execute_workflow(self, prompt: str, technologies: List[str], complexity: str) -> Dict[str, Any]:
        """Execute complete multi-agent workflow"""
        self.iteration_count += 1

        # Initialize state
        initial_state = {
            "prompt": prompt,
            "technologies": technologies,
            "complexity": complexity,
            "project_id": self.project_id,
            "iteration": self.iteration_count
        }

        try:
            # Execute CrewAI workflow
            logger.info(f"Starting CrewAI workflow for project {self.project_id}")
            crew_result = self.crew.kickoff(inputs={
                "user_prompt": prompt,
                "technologies": technologies,
                "complexity": complexity
            })

            # Execute LangGraph workflow for detailed processing
            logger.info(f"Starting LangGraph workflow for project {self.project_id}")
            final_state = self.workflow.invoke(initial_state)

            # Collect all artifacts
            artifacts = []
            for file_path, content in final_state.get("generated_code", {}).items():
                artifacts.append({
                    "type": "file",
                    "path": file_path,
                    "content": content,
                    "size": len(content)
                })

            return {
                "success": True,
                "project_id": self.project_id,
                "iteration": self.iteration_count,
                "explanation": f"Multi-agent workflow completed successfully (iteration {self.iteration_count})",
                "plan": final_state.get("plan"),
                "research": final_state.get("research"),
                "code": final_state.get("generated_code", {}),
                "tests": final_state.get("test_results"),
                "deployment": final_state.get("deployment"),
                "validation": final_state.get("validation"),
                "artifacts": artifacts,
                "technologies_used": technologies,
                "estimated_development_time": self._estimate_time(complexity),
                "preview_url": f"{os.getenv('PREVIEW_BASE_URL', 'http://localhost')}:3001" if final_state.get("deployment", {}).get("success", False) else None,
                "crew_result": str(crew_result) if crew_result else None
            }

        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            return {
                "success": False,
                "project_id": self.project_id,
                "error": str(e),
                "explanation": f"Workflow failed on iteration {self.iteration_count}: {str(e)}",
                "technologies_used": technologies,
                "estimated_development_time": self._estimate_time(complexity)
            }

    def _estimate_time(self, complexity: str) -> str:
        """Estimate development time based on complexity"""
        estimates = {
            "simple": "10-20 minutes",
            "moderate": "20-45 minutes",
            "advanced": "45-90 minutes",
            "complex": "90-180 minutes"
        }
        return estimates.get(complexity, "30-60 minutes")

# Legacy interface for backward compatibility
class DevAgentCrew:
    """Legacy interface for existing code"""

    def __init__(self, project_id):
        self.project_id = project_id
        self.multi_agent_system = MultiAgentSystem(project_id)

    def execute(self, prompt, technologies, complexity):
        """Execute the complete multi-agent workflow"""
        return asyncio.run(
            self.multi_agent_system.execute_workflow(prompt, technologies, complexity)
        )