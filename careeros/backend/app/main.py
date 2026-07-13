from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .core.config import settings
from .core.logging import setup_logging, logger
from .api.endpoints import router as api_router
from .api.search import router as search_router
from .api.automation import router as automation_router
from .db.init import init_db

setup_logging(settings.log_level)
logger.info("Starting CareerOS Backend Service")

FRONTEND_INDEX = Path(__file__).resolve().parent.parent.parent / "frontend" / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database schema")
    await init_db()
    yield
    logger.info("Shutting down CareerOS Backend Service")


app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")
app.include_router(search_router, prefix="/api/v1")
app.include_router(automation_router, prefix="/api/v1")

_frontend_dir = Path(__file__).resolve().parent.parent.parent / "frontend"
if _frontend_dir.exists():
    app.mount("/frontend", StaticFiles(directory=str(_frontend_dir), html=True), name="frontend")

_screenshots_dir = Path("screenshots")
_screenshots_dir.mkdir(parents=True, exist_ok=True)
app.mount("/screenshots", StaticFiles(directory=str(_screenshots_dir)), name="screenshots")


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}


@app.get("/")
async def index():
    if FRONTEND_INDEX.exists():
        return FileResponse(str(FRONTEND_INDEX))
    return {"status": "ok", "app": settings.app_name, "frontend": "not found"}


@app.get("/search")
async def search_page():
    if FRONTEND_INDEX.exists():
        return FileResponse(str(FRONTEND_INDEX))
    return {"status": "ok", "frontend": "not found"}
