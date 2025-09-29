
from fastapi import FastAPI
from pydantic import BaseModel
import json

app = FastAPI(title="DevAgent Planner Agent")

class PromptRequest(BaseModel):
    prompt: str

@app.get("/")
async def root():
    return {"message": "DevAgent Planner Agent - Breaks down user prompts into plans"}

@app.post("/plan")
async def create_plan(request: PromptRequest):
    # Simple MVP logic: Break down prompt into steps (placeholder)
    plan = {
        "steps": [
            "Analyze requirements",
            "Design architecture",
            "Generate frontend code",
            "Generate backend code",
            "Test integration"
        ],
        "description": f"Planned steps for building: {request.prompt}"
    }
    return {"plan": plan}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
