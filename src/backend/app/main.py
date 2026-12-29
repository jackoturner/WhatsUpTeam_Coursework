import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.audit_middleware import SecurityAuditMiddleware
from app.controllers.admin import router as admin_router
from app.controllers.auth import router as auth_router
from app.controllers.files import router as files_router
from app.controllers.external import router as external_router
from app.controllers.messaging import router as messaging_router
from app.controllers.reporting import router as reporting_router
from app.controllers.ws import router as ws_router
from app.database import get_db
from app.prune_security_records import prune_daily

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    worker = None
    if os.environ.get("SECURITY_RECORD_PURGE_ENABLED", "false").lower() == "true":
        worker = asyncio.create_task(prune_daily())
    try:
        yield
    finally:
        if worker is not None:
            worker.cancel()
            with suppress(asyncio.CancelledError):
                await worker


def api_docs_urls() -> dict[str, str | None]:
    """Publish the API documentation only where it is explicitly enabled."""
    enabled = os.environ.get("API_DOCS_ENABLED", "false").lower() == "true"
    return {
        "docs_url": "/api/docs" if enabled else None,
        "openapi_url": "/api/openapi.json" if enabled else None,
    }


app = FastAPI(
    title="WhatsUpTeam API",
    redoc_url=None,
    **api_docs_urls(),
    lifespan=lifespan,
)
app.add_middleware(SecurityAuditMiddleware)
app.include_router(auth_router, prefix="/api")
app.include_router(files_router, prefix="/api")
app.include_router(messaging_router, prefix="/api")
app.include_router(reporting_router, prefix="/api")
app.include_router(ws_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(external_router, prefix="/api")


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    if request.url.path.startswith("/api/auth/") and request.method != "GET":
        return JSONResponse(
            status_code=422,
            content={"detail": (
                "Check the organisation name, work email and business registration details."
                if request.url.path.rstrip("/") == "/api/auth/register"
                else "Check the account details and try again."
            )},
        )
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Database operation failed (%s)", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database is temporarily unavailable."},
    )


@app.get("/api/health", tags=["health"])
def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
