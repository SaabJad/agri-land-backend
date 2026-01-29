from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import init_db, close_db
from app.api.v1 import api_router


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

    ## Features for week 1
    - Farm management (CRUD)
    - Plot management (CRUD)
    - Database integration (PostgreSQL)
    - API documentation (Swagger UI)
    
    #Features to impement later 
    -  User authentication (Week 2)
    -  Voice interaction (Week 7)
    - AI recommendations (Week 9)
    - 3D simulation (Week 5)
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS_LIST,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
    """
    Health check endpoint.
    
    verify the API is running.
    Returns 200 OK if healthy.
    """
    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "debug": settings.DEBUG,
    }


# Include API Routes  

app.include_router(api_router, prefix="/api/v1")


#  Error Handlers 

@app.exception_handler(404)
async def not_found_handler(request, exc):
    """Custom 404 handler"""
    return {
        "error": "Not Found",
        "message": "The requested resource was not found",
        "path": str(request.url),
    }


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
