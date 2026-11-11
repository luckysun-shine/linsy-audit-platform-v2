from __future__ import annotations

from typing import Any

from flask import Flask, current_app, request
from werkzeug.exceptions import HTTPException

from app.common.response import failure


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        return failure(error.code, error.message, error.status_code, error.details)

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        if not request.path.startswith("/api/"):
            return error
        code = error.name.upper().replace(" ", "_")
        return failure(code, error.description, error.code or 500)

    @app.errorhandler(Exception)
    def handle_unknown_error(error: Exception):
        current_app.logger.exception("Unhandled API error")
        details = str(error) if current_app.testing else None
        return failure("INTERNAL_SERVER_ERROR", "服务暂时不可用，请稍后重试", 500, details)

