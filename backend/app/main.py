import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal, get_db
from app.features.auth.router import router as auth_router
from app.features.clients.router import router as clients_router, pm_router as project_managers_router
from app.features.departments.router import router as department_router, team_router
from app.features.audit import audit_router
from app.features.profile import profile_router, skill_requests_router
from app.features.projects import project_router
from app.features.employees import employee_router
from app.features.admin import admin_router
from app.features.notifications import notification_router
from app.features.support import support_router
from app.features.tasks import project_tasks_router, tasks_router
from app.features.client_portal import (
    client_portal_router,
    project_deliverables_router,
    project_visibility_router,
)
from app.features.leave import leave_router
from app.features.executive import executive_router
from app.features.jobs.router import router as jobs_router

logging.basicConfig(level=settings.LOG_LEVEL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Pre-warm connection pool on startup unless in testing environment
    if not settings.testing:
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception:
            pass
    yield


app = FastAPI(
    title="Workflow Management System for MNCs API",
    version="1.0.0",
    description="Enterprise workflow, project, and team management backend.",
    lifespan=lifespan,
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)

# CORS: only the configured frontend origins, with credentials so the HttpOnly refresh cookie is sent
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Total-Count"],
)


@app.middleware("http")
async def add_no_store_cache_headers(request: Request, call_next):
    """Prevent browsers/proxies from caching authenticated API payloads (D-12)."""
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store, no-cache, must-revalidate, private")
        response.headers.setdefault("Pragma", "no-cache")
        response.headers.setdefault("Expires", "0")
    return response

# Register feature routers
app.include_router(auth_router)
app.include_router(department_router)
app.include_router(team_router)
app.include_router(audit_router)
app.include_router(profile_router)
app.include_router(skill_requests_router)
app.include_router(project_router)
app.include_router(clients_router)
app.include_router(project_managers_router)
app.include_router(employee_router)
app.include_router(admin_router)
app.include_router(notification_router)
app.include_router(support_router)
app.include_router(tasks_router)
app.include_router(project_tasks_router)
app.include_router(client_portal_router)
app.include_router(project_visibility_router)
app.include_router(project_deliverables_router)
app.include_router(leave_router)
app.include_router(executive_router)
app.include_router(jobs_router)


@app.get("/", tags=["Root"])
def root():
    """Root endpoint welcoming users and directing to interactive documentation."""
    return {
        "message": "Welcome to Workflow Management System for MNCs API",
        "docs_url": app.docs_url,
        "health_url": "/health",
    }


@app.get("/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    """Service health check endpoint.
    Runs SELECT 1 and returns {"status":"healthy","db":"ok"}, or 503 with "db":"unreachable".
    """
    try:
        db.execute(text("SELECT 1"))
        return {"status": "healthy", "db": "ok"}
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "db": "unreachable"},
        )
