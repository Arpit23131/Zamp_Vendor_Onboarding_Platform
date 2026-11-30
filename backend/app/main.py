"""VendorAboard FastAPI application entrypoint."""
from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routes import (
    audit,
    auth,
    dashboard,
    notifications,
    processing,
    review,
    settings as settings_routes,
    submissions,
    users,
    vendors,
)
from app.core.config import settings
from app.database.init_db import init_db
from app.database.session import SessionLocal

logging.basicConfig(
    level=logging.INFO if not settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("vendoraboard")

app = FastAPI(
    title="VendorAboard API",
    description=(
        "AI-assisted vendor onboarding, document verification and approval automation. "
        "Deterministic validation and decisioning with optional LLM-assisted extraction."
    ),
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging(request: Request, call_next):
    request_id = uuid.uuid4().hex[:12]
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:  # noqa: BLE001
        logger.exception("Unhandled error [%s] %s %s", request_id, request.method, request.url.path)
        raise
    duration = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "%s %s -> %s (%.0f ms) [%s]",
        request.method,
        request.url.path,
        response.status_code,
        duration,
        request_id,
    )
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred. Please try again or contact support."},
    )


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    if settings.seed_demo_data:
        from app.database.session import SessionLocal
        from app.services.demo_data import repair_demo_documents, seed_demo_data

        db = SessionLocal()
        try:
            outcome = seed_demo_data(db, only_if_empty=True)
            logger.info("Demo seed outcome: %s", outcome)
            repair = repair_demo_documents(db)
            if repair.get("repaired"):
                logger.info("Demo document repair: %s", repair)
        except Exception:  # noqa: BLE001 - demo seeding must not stop the API
            logger.exception("Demo data seeding failed")
        finally:
            db.close()
    logger.info(
        "VendorAboard started (env=%s, db=%s, email=%s, storage=%s, ocr=%s)",
        settings.environment,
        "sqlite" if settings.is_sqlite else "postgresql",
        settings.email_provider,
        settings.storage_provider,
        settings.ocr_enabled,
    )


@app.get("/api/health", tags=["Health"])
def health():
    db_ok = True
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "unavailable",
        "environment": settings.environment,
        "email_provider": settings.email_provider,
        "llm_enabled": bool(settings.llm_api_key),
        "ocr_enabled": settings.ocr_enabled,
        "version": "1.0.0",
    }


for router in (
    auth.router,
    users.router,
    vendors.router,
    submissions.router,
    processing.router,
    review.router,
    audit.router,
    notifications.router,
    dashboard.router,
    settings_routes.router,
):
    app.include_router(router)
