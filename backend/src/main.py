from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

import uvicorn
from backend.src.api.deps import get_analytics_event_sink
from backend.src.api.routes import (
    actions,
    audit_log,
    auth,
    banking_transactions,
    blocks,
    conversations,
    experiments,
    recommendations,
    users,
)
from backend.src.core.init_data import add_super_admin
from backend.src.core.paths import STATIC_DIR, UPLOADS_DIR, USER_PHOTOS_DIR
from backend.src.core.settings import settings
from backend.src.domain.exceptions import (
    ApiError,
    AppException,
    ErrorCode,
    FieldError,
    ValidationErrorResponse,
)
from backend.src.infra.database.session import async_session_maker, engine
from backend.src.infra.utils.hash_creator import HashCreator
from fastapi import APIRouter, FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

STATIC_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
USER_PHOTOS_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with async_session_maker() as session:
        await add_super_admin(HashCreator(), session)
    await get_analytics_event_sink().ensure_schema()
    yield


app = FastAPI(
    swagger_ui_init_oauth={},
    swagger_ui_parameters={"persistAuthorization": True},
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router, prefix="/auth", tags=["Auth"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(
    banking_transactions.router,
    prefix="/banking-transactions",
    tags=["Banking Transactions"],
)
api_router.include_router(
    recommendations.router, prefix="/recommendations", tags=["Recommendations"]
)
api_router.include_router(actions.router, prefix="/actions", tags=["Actions"])
api_router.include_router(conversations.router, prefix="/conversations", tags=["Conversations"])
api_router.include_router(blocks.router, prefix="/blocks", tags=["Blocks"])
api_router.include_router(experiments.router, prefix="/experiments", tags=["Experiments"])
api_router.include_router(audit_log.router, prefix="/audit", tags=["Audit"])
app.include_router(api_router)


@app.get("/health", tags=["Ops"])
async def health():
    return {"status": "ok"}


@app.get("/ready", tags=["Ops"])
async def ready():
    checks: dict[str, str] = {}

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as e:
        checks["postgres"] = f"unavailable: {e}"

    if settings.clickhouse_enabled:
        try:
            await get_analytics_event_sink().ensure_schema()
            checks["clickhouse"] = "ok"
        except Exception as e:
            checks["clickhouse"] = f"unavailable: {e}"

    all_ok = all(v == "ok" for v in checks.values())
    return JSONResponse(
        status_code=200 if all_ok else 503,
        content={"status": "ready" if all_ok else "not ready", "checks": checks},
    )


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    trace_id = uuid4()

    if exc.error_code == ErrorCode.VALIDATION_FAILED and exc.status_code == 422:
        field_errors = exc.details.get("fieldErrors") if exc.details else []
        error = ValidationErrorResponse(
            code=ErrorCode.VALIDATION_FAILED,
            message=exc.message,
            traceId=trace_id,
            timestamp=datetime.now(UTC),
            path=request.url.path,
            fieldErrors=[FieldError(**fe) for fe in field_errors],
        )
        return JSONResponse(status_code=422, content=jsonable_encoder(error))

    error = ApiError(
        code=exc.error_code,
        message=exc.message,
        traceId=trace_id,
        timestamp=datetime.now(UTC),
        path=request.url.path,
        details=exc.details,
    )

    return JSONResponse(status_code=exc.status_code, content=jsonable_encoder(error))


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    import traceback

    traceback.print_exc()
    error = ApiError(
        code=ErrorCode.INTERNAL_SERVER_ERROR,
        message="Внутренняя ошибка сервера",
        traceId=uuid4(),
        timestamp=datetime.now(UTC),
        path=request.url.path,
        details=None,
    )
    return JSONResponse(status_code=500, content=jsonable_encoder(error))


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    def bad_request_response(message: str) -> JSONResponse:
        error = ApiError(
            code=ErrorCode.BAD_REQUEST,
            message=message,
            traceId=uuid4(),
            timestamp=datetime.now(UTC),
            path=request.url.path,
            details=None,
        )
        return JSONResponse(status_code=400, content=jsonable_encoder(error))

    errors = exc.errors()
    error_types = {err.get("type", "") for err in errors}
    is_json_invalid = any(
        err_type.startswith("json_") or err_type == "value_error.jsondecode"
        for err_type in error_types
    )
    has_body_error = any("body" in err.get("loc", []) for err in errors)
    content_type = (request.headers.get("content-type") or "").lower()

    if is_json_invalid:
        return bad_request_response("Невалидный JSON")

    if has_body_error and content_type and not content_type.startswith("application/json"):
        return bad_request_response("Неподдерживаемый Content-Type")

    field_errors = []
    for err in errors:
        loc = ".".join(
            [str(part) for part in err.get("loc", []) if part not in ("body", "query", "path")]
        )
        field_errors.append(
            {
                "field": loc or "request",
                "issue": err.get("msg", "Invalid value"),
                "rejectedValue": err.get("input"),
            }
        )

    error = ValidationErrorResponse(
        code=ErrorCode.VALIDATION_FAILED,
        message="Некоторые поля не прошли валидацию",
        traceId=uuid4(),
        timestamp=datetime.now(UTC),
        path=request.url.path,
        fieldErrors=[FieldError(**fe) for fe in field_errors],
    )

    return JSONResponse(status_code=422, content=jsonable_encoder(error))


if __name__ == "__main__":
    host, port = settings.server_address.split(":")
    uvicorn.run(app, host=host, port=int(port))
