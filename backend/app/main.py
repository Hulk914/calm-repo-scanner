"""FastAPI gateway. Repository processing runs exclusively in RQ workers."""

import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.api.routers.health import router as health_router
from app.api.routers.scans import router as scans_router
from app.api.routers.events import router as events_router
from app.api.routers.questions import router as questions_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import initialize_database
from app.workers.recovery import reconcile_stale_scans


@asynccontextmanager
async def lifespan(application: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.prepare_storage()
    initialize_database()

    async def recover():
        while True:
            with suppress(Exception):
                await asyncio.to_thread(reconcile_stale_scans)
            await asyncio.sleep(30)

    recovery = asyncio.create_task(recover())
    yield
    recovery.cancel()
    with suppress(asyncio.CancelledError):
        await recovery


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(title="ArchLens", version="0.1.0", lifespan=lifespan,
                          description="Evidence-backed architecture intelligence and governance.")
    application.add_middleware(CORSMiddleware, allow_origins=settings.frontend_origins,
                               allow_credentials=False, allow_methods=["GET", "POST"],
                               allow_headers=["Content-Type"])
    application.include_router(health_router, prefix="/api/v1")
    application.include_router(events_router, prefix="/api/v1")
    application.include_router(scans_router, prefix="/api/v1")
    application.include_router(questions_router, prefix="/api/v1")

    @application.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": {"code": "INVALID_REQUEST",
            "message": "The request contains invalid fields", "details": [
                {"field": list(item["loc"]), "message": item["msg"]} for item in error.errors()]}})

    @application.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception) -> JSONResponse:
        # Provider/repository errors may contain secrets: return a category, never str(error).
        return JSONResponse(status_code=500, content={"error": {"code": "INTERNAL_ERROR",
                            "message": "The operation failed. Check the local service status."}})

    return application


app = create_app()
