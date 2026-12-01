
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import initialize_database
from app.api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application resources during startup."""

    await initialize_database()

    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "A research platform for experimenting with "
        "multi-agent intelligence."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# Allow the React frontend to communicate with the backend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register experiment API routes.
app.include_router(
    router,
    prefix="/api",
    tags=["Experiments"],
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to Collective Intelligence Lab",
        "status": "running",
        "version": settings.APP_VERSION,
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "backend": "operational",
    }
