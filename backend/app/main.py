import json
import logging
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.api import (
    admin,
    ai_consent,
    ai_gateway,
    applications,
    auth,
    career_gap,
    career_goals,
    career_plan,
    documents,
    insights,
    interview_simulation,
    jobs,
    mfa,
    profile,
    radar,
    searches,
)
from app.config import settings
from app.db import SessionLocal
from app.models import WorkerHeartbeat, now
from app.services.health import expected_revision

log = logging.getLogger("careeros")
logging.basicConfig(level=logging.INFO, format="%(message)s")


@asynccontextmanager
async def lifespan(app):
    settings().validate_production()
    yield


app = FastAPI(
    title="CareerOS API",
    version="1.1.0",
    lifespan=lifespan,
    docs_url="/api/docs" if settings().environment != "production" else None,
)
origins = {s.strip() for s in settings().allowed_origins.split(",")} | {settings().app_origin}
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def observe(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    started = time.monotonic()
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin and origin not in origins:
        return JSONResponse(
            {"detail": "Origem não autorizada.", "request_id": request_id}, status_code=403
        )
    try:
        length = int(request.headers.get("content-length", "0"))
    except ValueError:
        return JSONResponse({"detail": "Content-Length inválido."}, status_code=400)
    if length > (settings().upload_max_mb + 1) * 1024 * 1024:
        return JSONResponse({"detail": "Requisição excedeu o limite de tamanho."}, status_code=413)
    try:
        response = await call_next(request)
    except Exception as exc:
        log.error(
            json.dumps(
                {
                    "event": "request_failed",
                    "request_id": request_id,
                    "error_type": type(exc).__name__,
                }
            )
        )
        response = JSONResponse(
            {
                "detail": "Não foi possível concluir. Tente novamente e informe o código de atendimento se persistir.",
                "request_id": request_id,
            },
            status_code=500,
        )
    response.headers["X-Request-ID"] = request_id
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    log.info(
        json.dumps(
            {
                "event": "request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.monotonic() - started) * 1000),
            }
        )
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        {
            "detail": "Revise os campos informados.",
            "errors": [
                {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
                for e in exc.errors()
            ],
        },
        status_code=422,
    )


@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse(
        {"detail": "Registro duplicado ou alterado simultaneamente. Atualize e tente novamente."},
        status_code=409,
    )


@app.get("/api/health")
def health():
    """Liveness probe - simple check that the application is running."""
    return {"status": "ok"}


@app.get("/api/ready")
def ready():
    """Readiness probe - checks if the application can serve traffic.
    Verifies: database connectivity, migrations up to date, worker heartbeat recent, disk space > 10%."""
    try:
        with SessionLocal() as db:
            # Check database connectivity
            db.execute(text("SELECT 1"))
            # Check migrations are up to date
            revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            if revision != expected_revision():
                raise RuntimeError("Migrations pending")
            # Check worker heartbeat is recent (< 5 minutes)
            heartbeat = db.scalar(
                select(WorkerHeartbeat.id).order_by(WorkerHeartbeat.updated_at.desc())
            )
            if not heartbeat:
                raise RuntimeError("No worker heartbeat")
            hb = db.get(WorkerHeartbeat, heartbeat)
            if not hb or hb.updated_at < now() - timedelta(minutes=5):
                raise RuntimeError("Worker heartbeat stale")

        # Check disk space > 10%
        total, used, free = shutil.disk_usage(".")
        if free / total < 0.1:
            raise RuntimeError("Low disk space")

        return {
            "status": "ready",
            "database": "ok",
            "migrations": "ok",
            "worker": "ok",
            "disk": "ok",
        }
    except Exception as e:
        return JSONResponse(
            {"status": "not ready", "detail": str(e)},
            status_code=503,
        )


for router in (
    auth.router,
    mfa.router,
    profile.router,
    documents.router,
    jobs.router,
    applications.router,
    insights.router,
    searches.router,
    career_goals.router,
    career_gap.router,
    career_plan.router,
    interview_simulation.router,
    radar.router,
    admin.router,
    ai_consent.router,
    ai_gateway.router,
):
    app.include_router(router, prefix="/api")
