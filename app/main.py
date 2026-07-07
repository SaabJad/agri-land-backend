import asyncio
import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import init_db, close_db
from app.api.v1 import api_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


def _warm_classifiers():
    """Load ML model weights into memory so the first real request doesn't pay the cold-start penalty."""
    try:
        from ml_models.agri_ai_system.models.classification.hybrid_symptom_classifier import get_symptom_classifier
        get_symptom_classifier()
        logger.info("Symptom classifier warmed up")
    except Exception as exc:
        logger.warning("Could not warm symptom classifier: %s", exc)
    try:
        from ml_models.agri_ai_system.models.classification.insect_classifier import get_insect_classifier
        get_insect_classifier()
        logger.info("Insect classifier warmed up")
    except Exception as exc:
        logger.warning("Could not warm insect classifier: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Startup
    print("Starting agri-land")
    print(f"Database: {settings.POSTGRES_DB}")
    print(f" Debug: {settings.DEBUG}")

    # Initialize database tables (dev only)
    if settings.DEBUG:
        await init_db()
        print(" Database tables initialized")

    # Pre-load ML classifiers in a thread so the event loop stays unblocked
    await asyncio.get_event_loop().run_in_executor(None, _warm_classifiers)

    yield

    # Shutdown
    print("Shutting down...")
    await close_db()
    print(" Database connections closed")


# Create FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
    #agri-land
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Transcript", "X-Session-Id"],
)
#   Root Endpoints  

@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint - API information.
    """
    return {
        "message": "Welcome to Agri-Land!!",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["Root"])
async def health_check():
    """Health check — also reports current RSS memory so OOM risk is visible at a glance."""
    mem_info = {}
    try:
        import psutil, os
        proc = psutil.Process(os.getpid())
        rss_mb = proc.memory_info().rss / 1024 / 1024
        mem_info = {
            "rss_mb": round(rss_mb, 1),
            "warning": rss_mb > 420,  # True when within ~90 MB of Railway free-tier limit
        }
    except Exception:
        pass

    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "debug": settings.DEBUG,
        **mem_info,
    }


# Include API Routes  

app.include_router(api_router, prefix="/api/v1")


#  Error Handlers 

@app.exception_handler(404)
async def not_found_handler(request, exc):
    """Custom 404 handler"""
    return JSONResponse(
        status_code=404,
        content={
            "error": "Not Found",
            "message": "The requested resource was not found",
            "path": str(request.url),
        },
    )


#  Development Info  

if __name__ == "__main__":
    import uvicorn

    print(f"Swagger UI: http://localhost:8000/docs")
    print(f" ReDoc: http://localhost:8000/redoc")
    print(f" Health Check: http://localhost:8000/health")
 
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
