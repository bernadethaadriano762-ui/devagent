"""
Agent Execution Service
Main FastAPI application for managing AI agent executions
"""

import os
import logging
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn

from backend.coordinator.services.agent_execution.api.routes import router as execution_router
from backend.coordinator.services.agent_execution.controllers.pod_manager import pod_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Lifespan context manager
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""

    logger.info("Starting Agent Execution Service...")

    # Start background tasks
    cleanup_task = asyncio.create_task(cleanup_worker())
    pod_watcher_task = asyncio.create_task(pod_manager.watch_pod_events())

    logger.info("Agent Execution Service started successfully")

    yield

    # Shutdown
    logger.info("Shutting down Agent Execution Service...")

    cleanup_task.cancel()
    pod_watcher_task.cancel()

    try:
        await cleanup_task
        await pod_watcher_task
    except asyncio.CancelledError:
        pass

    logger.info("Agent Execution Service shut down")

# Create FastAPI app
app = FastAPI(
    title="DevAgent Agent Execution Service",
    description="Kubernetes-native AI agent execution management",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add routes
app.include_router(execution_router)

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": str(exc) if os.getenv('DEBUG', 'false').lower() == 'true' else "An error occurred"
        }
    )

# Health check endpoint
@app.get("/health")
async def health_check():
    """Basic health check"""
    return {
        "status": "healthy",
        "service": "agent-execution",
        "version": "1.0.0"
    }

# Metrics endpoint for Prometheus
@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    # This would integrate with prometheus_client for actual metrics
    return {"message": "Metrics endpoint - integrate with prometheus_client"}

async def cleanup_worker():
    """Background worker for cleanup tasks"""

    while True:
        try:
            # Clean up completed executions older than 24 hours
            cleaned = await pod_manager.cleanup_completed_executions(max_age_hours=24)

            if cleaned > 0:
                logger.info(f"Cleaned up {cleaned} completed executions")

        except Exception as e:
            logger.error(f"Error in cleanup worker: {e}")

        # Run cleanup every hour
        await asyncio.sleep(3600)

if __name__ == "__main__":
    # Development server
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8001)),
        reload=os.getenv("DEBUG", "false").lower() == "true",
        log_level="info"
    )