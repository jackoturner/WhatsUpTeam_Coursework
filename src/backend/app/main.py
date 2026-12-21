import logging
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.controllers.admin import router as admin_router
from app.controllers.auth import router as auth_router
from app.controllers.files import router as files_router
from app.controllers.external import router as external_router
from app.controllers.messaging import router as messaging_router
from app.controllers.reporting import router as reporting_router
from app.controllers.ws import router as ws_router
from app.database import get_db

logger = logging.getLogger(__name__)

app = FastAPI(
    title="WhatsUpTeam API",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.include_router(auth_router, prefix="/api")
app.include_router(files_router, prefix="/api")
app.include_router(messaging_router, prefix="/api")
app.include_router(reporting_router, prefix="/api")
app.include_router(ws_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(external_router, prefix="/api")


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    if request.url.path.rstrip("/") == "/api/auth/register":
        return JSONResponse(
            status_code=422,
            content={"detail": "Check the organisation name, administrator details and password."},
        )
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Database operation failed", exc_info=exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database is temporarily unavailable."},
    )


@app.get("/api/health", tags=["health"])
def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
