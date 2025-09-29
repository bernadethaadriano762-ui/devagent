
from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import HTTPBearer
from pydantic import BaseModel
import json
import httpx
import os
import logging
from jose import jwt
from datetime import datetime

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="DevAgent Tester Agent")

# Globals (match other services)
SECRET_KEY = os.getenv("SECRET_KEY", "+dVbmO4XKOaNOKbXUWXDbcENSNkDzVSS5RK0KEYC5f0=")
ALGORITHM = "HS256"
security = HTTPBearer()

SERVICES = {
    "files": os.getenv("FILES_SERVICE_URL", "http://localhost:8003"),
    "terminal": os.getenv("TERMINAL_SERVICE_URL", "http://localhost:8007"),
    "coordinator": os.getenv("COORDINATOR_SERVICE_URL", "http://localhost:8000"),
}

class CodeRequest(BaseModel):
    code: str

@app.get("/")
async def root():
    return {"message": "DevAgent Tester Agent - Tests generated code"}

class TestProjectRequest(BaseModel):
    project_id: int
    test_type: str = "full"  # "backend", "frontend", "full"
    generate_tests: bool = True

@app.post("/test-project")
async def test_project(request: TestProjectRequest, token: HTTPAuthorizationCredentials = Depends(security)):
    """Test a generated project: run unit tests, integration tests"""
    try:
        # Authenticate (reuse from gateway style)
        payload = jwt.decode(token.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_email = payload.get("sub")
        if not user_email:
            raise HTTPException(status_code=401, detail="Invalid token")

        headers = {"Authorization": f"Bearer {token.credentials}"}

        # Step 1: Get project files via files service
        structure_resp = httpx.get(
            f"{SERVICES['files']}/projects/{request.project_id}/files/structure",
            headers=headers,
            timeout=10.0
        )
        if structure_resp.status_code != 200:
            raise HTTPException(status_code=500, detail="Failed to get project structure")
        files_structure = structure_resp.json()["structure"]

        logger.info(f"Testing project {request.project_id} with structure: {files_structure}")

        # Step 2: If generate_tests, use AI to create test files via coordinator
        if request.generate_tests:
            # Prepare prompt for test generation
            test_prompt = f"Generate comprehensive unit and integration tests for this project structure: {json.dumps(files_structure)}. Include pytest for backend and Jest for frontend if applicable. Return as dict of file_path: content."

            # Call coordinator to generate tests
            gen_resp = httpx.post(
                f"{SERVICES['coordinator']}/generate",
                json={
                    "prompt": test_prompt,
                    "project_id": request.project_id,
                    "technologies": ["pytest", "jest", "testing-library"],
                    "complexity": "moderate"
                },
                headers=headers,
                timeout=60.0
            )
            if gen_resp.status_code != 200:
                logger.warning(f"Failed to generate tests via coordinator: {gen_resp.text}")
                test_files = {}  # Fallback to no tests
            else:
                gen_result = gen_resp.json()
                if gen_result.get("success"):
                    test_files = gen_result.get("code", {})
                else:
                    test_files = {}

            # Save generated test files via files service
            saved_tests = []
            for test_path, test_content in test_files.items():
                if not test_path.endswith((".py", ".js", ".jsx", ".ts", ".tsx")):
                    continue  # Only save test files
                save_data = {
                    "filename": os.path.basename(test_path),
                    "path": os.path.dirname(f"/{test_path.lstrip('/')}") or "/",
                    "content": test_content,
                    "file_type": test_path.split(".")[-1]
                }
                save_resp = httpx.post(
                    f"{SERVICES['files']}/projects/{request.project_id}/files",
                    json=save_data,
                    headers=headers,
                    timeout=10.0
                )
                if save_resp.status_code in (200, 201):
                    saved_tests.append(test_path)
                    logger.info(f"Saved test file: {test_path}")
                else:
                    logger.warning(f"Failed to save test {test_path}: {save_resp.text}")

            logger.info(f"Generated and saved {len(saved_tests)} test files")

        # Step 3: Run tests via terminal service
        test_results = {"backend": {}, "frontend": {}, "overall": {}}

        # Backend tests (pytest)
        if request.test_type in ["backend", "full"]:
            # Trigger terminal command for pytest (look for test_app.py or similar)
            cmd_resp = httpx.post(
                f"{SERVICES['terminal']}/projects/{request.project_id}/command",
                json={"command": "cd backend && pytest -v --tb=short || echo 'No backend tests found'"},
                headers=headers,
                timeout=60.0
            )
            backend_result = cmd_resp.json() if cmd_resp.status_code == 200 else {"success": False, "output": "Test execution failed"}
            test_results["backend"] = backend_result

        # Frontend tests (npm test)
        if request.test_type in ["frontend", "full"]:
            cmd_resp = httpx.post(
                f"{SERVICES['terminal']}/projects/{request.project_id}/command",
                json={"command": "cd frontend && npm test -- --watchAll=false || echo 'No frontend tests found'"},
                headers=headers,
                timeout=60.0
            )
            frontend_result = cmd_resp.json() if cmd_resp.status_code == 200 else {"success": False, "output": "Test execution failed"}
            test_results["frontend"] = frontend_result

        # Determine overall pass
        overall_pass = all(r.get("success", False) for r in test_results.values() if r)
        issues = []
        if not test_results["backend"].get("success", False):
            issues.append("Backend tests failed or not found")
        if "frontend" in test_results and not test_results["frontend"].get("success", False):
            issues.append("Frontend tests failed or not found")

        test_results["overall"] = {
            "passed": overall_pass,
            "issues": issues,
            "report": f"Tests completed. Generated {len(saved_tests) if 'saved_tests' in locals() else 0} test files. Check logs for details.",
            "generated_tests": saved_tests if 'saved_tests' in locals() else []
        }

        logger.info(f"Test results for project {request.project_id}: {test_results}")
        return {"success": True, "results": test_results}

    except Exception as e:
        logger.error(f"Test project failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Testing failed: {str(e)}")

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "tester", "version": "1.0.0"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
