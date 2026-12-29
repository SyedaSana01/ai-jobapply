"""AI JobApply FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth_routes import router as auth_router
from app.api.core_routes import router as core_router
from app.api.tracker_routes import router as tracker_router
from app.api.test_portal import router as test_portal_router
from app.core.config import get_settings
from app.db.database import init_db
from app.services.scheduler import start_scheduler, stop_scheduler

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    init_db()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="AI JobApply API",
    description="Real-time AI-powered Job Discovery, Matching, Compliant Application Automation & Persistent Excel Tracker",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(core_router)
app.include_router(tracker_router)
app.include_router(test_portal_router)


from pathlib import Path
from fastapi.staticfiles import StaticFiles

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.app_name,
        "database": "postgresql" if "postgresql" in settings.database_url else "sqlite",
        "excel_tracker": settings.excel_filename,
        "live_public_portals": ["remoteok", "himalayas", "other"],
        "llm_configured": bool(settings.openai_api_key or settings.gemini_api_key),
        "smtp_configured": bool(settings.smtp_host and settings.smtp_user),
    }


_FRONTEND_OUT = Path(__file__).resolve().parents[2] / "frontend" / "out"
if _FRONTEND_OUT.is_dir():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_OUT), html=True), name="frontend")
