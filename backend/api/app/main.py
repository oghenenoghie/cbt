from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.accounts.router import router as accounts_router
from app.ai.router import router as ai_router
from app.attempts.staff import router as attempts_staff_router
from app.attempts.student import router as attempts_student_router
from app.auth.dependencies import CSRF_HEADER
from app.auth.router import router as auth_router
from app.core.config import get_settings
from app.core.headers import SecurityHeadersMiddleware
from app.db.session import SessionLocal
from app.documents.router import router as documents_router
from app.exams.router import router as exams_router
from app.integrations import webhooks
from app.integrations.manage import router as integrations_admin_router
from app.integrations.public import router as integration_api_router
from app.integrations.router import router as integrations_router
from app.integrations.webhook_admin import router as webhooks_admin_router
from app.offline.router import admin_router as devices_admin_router
from app.offline.router import device_router as devices_router
from app.offline.router import exam_router as offline_exam_router
from app.offline.router import public_router as offline_public_router
from app.questions.passages import router as passages_router
from app.questions.router import router as questions_router
from app.results.marking import router as marking_router
from app.results.staff import router as results_staff_router
from app.results.student import router as results_student_router
from app.school.assignments import router as school_assignments_router
from app.school.calendar import router as school_calendar_router
from app.school.class_lists import router as class_lists_router
from app.school.classes import router as school_classes_router
from app.school.departments import router as school_departments_router
from app.school.enrolments import router as school_enrolments_router
from app.school.me import router as me_router
from app.school.profile import router as school_profile_router
from app.school.subjects import router as school_subjects_router

settings = get_settings()

@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Webhooks (ADR 0008): with WEBHOOK_DELIVERY=inline the API process sends due deliveries
    # itself; with "worker", `python -m app.worker` does.
    stop = None
    if settings.webhook_delivery == "inline":
        stop = webhooks.start_background(SessionLocal)
    yield
    if stop is not None:
        stop.set()


# The interactive docs describe every route, so outside development they are off unless
# API_DOCS_ENABLED=true.
docs_enabled = (
    settings.api_docs_enabled
    if settings.api_docs_enabled is not None
    else settings.environment in ("development", "test")
)

app = FastAPI(
    lifespan=lifespan,
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Shared API for the web and Windows desktop CBT applications. "
        "AI-generated assessment content must be grounded in approved school materials."
    ),
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", CSRF_HEADER],
)


app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(accounts_router, prefix=settings.api_v1_prefix)
app.include_router(school_calendar_router, prefix=settings.api_v1_prefix)
app.include_router(school_classes_router, prefix=settings.api_v1_prefix)
app.include_router(school_subjects_router, prefix=settings.api_v1_prefix)
app.include_router(school_departments_router, prefix=settings.api_v1_prefix)
app.include_router(school_profile_router, prefix=settings.api_v1_prefix)
app.include_router(school_enrolments_router, prefix=settings.api_v1_prefix)
app.include_router(class_lists_router, prefix=settings.api_v1_prefix)
app.include_router(school_assignments_router, prefix=settings.api_v1_prefix)
app.include_router(me_router, prefix=settings.api_v1_prefix)
app.include_router(questions_router, prefix=settings.api_v1_prefix)
app.include_router(passages_router, prefix=settings.api_v1_prefix)
app.include_router(documents_router, prefix=settings.api_v1_prefix)
app.include_router(ai_router, prefix=settings.api_v1_prefix)
app.include_router(exams_router, prefix=settings.api_v1_prefix)
app.include_router(attempts_staff_router, prefix=settings.api_v1_prefix)
app.include_router(attempts_student_router, prefix=settings.api_v1_prefix)
app.include_router(results_staff_router, prefix=settings.api_v1_prefix)
app.include_router(marking_router, prefix=settings.api_v1_prefix)
app.include_router(devices_admin_router, prefix=settings.api_v1_prefix)
app.include_router(devices_router, prefix=settings.api_v1_prefix)
app.include_router(offline_exam_router, prefix=settings.api_v1_prefix)
app.include_router(offline_public_router, prefix=settings.api_v1_prefix)
app.include_router(results_student_router, prefix=settings.api_v1_prefix)
app.include_router(integrations_router, prefix=settings.api_v1_prefix)
app.include_router(webhooks_admin_router, prefix=settings.api_v1_prefix)
app.include_router(integrations_admin_router, prefix=settings.api_v1_prefix)
app.include_router(integration_api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["operations"])
async def health_check() -> dict[str, str]:
    """Lightweight liveness endpoint; does not expose secrets or infrastructure details."""
    return {
        "status": "ok",
        "service": "intelligent-cbt-api",
        "version": settings.app_version,
    }


@app.get("/", tags=["operations"])
async def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "docs": "/docs",
        "health": "/health",
    }
