import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from templates import templates

log = logging.getLogger("uvicorn.error")

TITLES = {
    400: "That request was not valid",
    401: "Please log in",
    403: "Access denied",
    404: "Page not found",
    405: "Action not allowed",
    500: "Something went wrong",
}
DEFAULT_MESSAGES = {
    400: "Some information was missing or invalid. Go back and check the form.",
    401: "You need to log in to see this page.",
    403: "Your account does not have permission to do that.",
    404: "That page or record does not exist, or it is not available to you.",
    405: "That action is not allowed on this page.",
    500: "An unexpected error occurred on our side. Nothing was changed on this page.",
}


def render(request: Request, code: int, message: str | None = None):
    return templates.TemplateResponse(
        request, "error.html",
        {"code": code,
         "title": TITLES.get(code, "Error"),
         "message": message or DEFAULT_MESSAGES.get(code, "Please try again.")},
        status_code=code,
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(request: Request, exc: StarletteHTTPException):

        if exc.status_code < 400:
            return await http_exception_handler(request, exc)

        detail = exc.detail if isinstance(exc.detail, str) else None
        if detail == HTTPStatus(exc.status_code).phrase:
            detail = None
        return render(request, exc.status_code, detail)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError):
        return render(request, 400)

    @app.exception_handler(Exception)
    async def on_unexpected_error(request: Request, exc: Exception):
        log.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return render(request, 500)