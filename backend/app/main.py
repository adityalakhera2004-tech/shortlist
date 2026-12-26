import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.errors import AppError
from app.observability import RequestContextMiddleware, configure_logging, log_fields
from app.routes import health, jobs, samples, screening
from app.services.semantic import get_engine_manager
from app.services.text_processing import init_nlp
from app.static_site import mount_spa

configure_logging(settings.log_format, settings.log_level)
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    log.info(
        "starting",
        extra=log_fields(
            version=settings.version,
            backend=settings.semantic_backend,
            max_files=settings.max_files,
            max_request_mb=settings.max_request_mb,
            max_concurrent_batches=settings.max_concurrent_batches,
        ),
    )
    init_nlp()
    # Loading MiniLM takes a few seconds (longer on first download); do it in the
    # background so the API is reachable immediately. /api/health reports progress.
    get_engine_manager().warm_up_in_background()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
# Added last so it runs first: every response, including CORS rejections and 413s, gets a request ID.
app.add_middleware(RequestContextMiddleware)


def _error(status: int, code: str, message: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}}, headers=headers)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return _error(exc.status_code, exc.code, exc.message, exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(p) for p in first.get("loc", []) if p not in ("body", "query"))
    message = first.get("msg", "Invalid request")
    if first.get("type") == "missing":
        message = f"Missing required field: {field}"
    elif field:
        message = f"{field}: {message}"
    return _error(422, "invalid_request", message)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    return _error(exc.status_code, "http_error", str(exc.detail))


@app.exception_handler(Exception)
async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled error", exc_info=exc)
    return _error(500, "internal_error", "Unexpected server error. Check the API logs with this request's ID.")


for router in (health.router, jobs.router, samples.router, screening.router):
    app.include_router(router, prefix="/api")


if settings.static_dir:
    mount_spa(app, settings.static_dir)
else:

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {"name": settings.app_name, "docs": "/api/docs", "health": "/api/health"}
