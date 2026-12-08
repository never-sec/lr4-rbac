"""Точка входа FastAPI-приложения."""

import logging
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .config import get_settings
from .logging_conf import configure_logging, log_event
from .routers import auth, documents, roles_admin

settings = get_settings()
configure_logging()

logger = logging.getLogger("app.main")

app = FastAPI(
    title="ЛР4. Регистрация и ролевая модель доступа (RBAC)",
    description=(
        "Учебное приложение: регистрация пользователя, хранение пароля только в виде "
        "хэша Argon2id и разграничение доступа по ролям user / moderator / admin. "
        "Все проверки прав выполняются на backend."
    ),
    version=__version__,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(roles_admin.roles_router)
app.include_router(roles_admin.admin_router)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000, 1)
    log_event(
        logging.INFO,
        "http_request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=duration_ms,
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Возвращает понятные 422 и логирует только поля/сообщения, без сырых значений.

    Стандартный обработчик FastAPI кладёт вошедшее значение в поле ``input``,
    поэтому для пароля оно могло бы попасть в ответ и в лог. Здесь ``input``
    и ``ctx`` удаляются.
    """
    errors = []
    for error in exc.errors():
        errors.append(
            {
                "loc": [str(item) for item in error.get("loc", ())],
                "msg": error.get("msg", "Ошибка валидации"),
                "type": error.get("type", "value_error"),
            }
        )

    log_event(
        logging.WARNING,
        "validation_error",
        path=request.url.path,
        fields=",".join(error["loc"][-1] for error in errors if error["loc"]),
        messages=" | ".join(error["msg"] for error in errors),
    )
    return JSONResponse(
        status_code=422,
        content={
            "message": "Ошибка валидации данных",
            "detail": errors,
        },
    )


@app.get("/api/health", tags=["service"])
def health() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env, "version": __version__}
