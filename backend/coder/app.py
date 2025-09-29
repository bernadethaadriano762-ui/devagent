
from fastapi import FastAPI
from pydantic import BaseModel
import json

app = FastAPI(title="DevAgent Coder Agent")

class PlanRequest(BaseModel):
    plan: str

@app.get("/")
async def root():
    return {"message": "DevAgent Coder Agent - Generates code based on plans"}

@app.post("/generate-code")
async def generate_code(request: PlanRequest):
    # Simple MVP logic: Generate mock code for full-stack app
    mock_code = {
        "frontend": """
import React from 'react';
function App() {
  return <div>Hello from DevAgent generated frontend!</div>;
}
export default App;
""",
        "backend": """
from flask import Flask
app = Flask(__name__)
@app.route('/')
def hello():
    return 'Hello from DevAgent generated backend!'
if __name__ == '__main__':
    app.run()
"""
    }
    return {"code": mock_code}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
