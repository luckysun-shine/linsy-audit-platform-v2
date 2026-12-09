from __future__ import annotations

import re
import time
from uuid import uuid4

from flask import Flask, g, request


SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def register_request_tracing(app: Flask) -> None:
    @app.before_request
    def start_request_trace() -> None:
        supplied = request.headers.get("X-Request-ID", "")
        g.trace_id = supplied if SAFE_REQUEST_ID.fullmatch(supplied) else uuid4().hex
        g.request_started_at = time.perf_counter()

    @app.after_request
    def finish_request_trace(response):
        elapsed = (time.perf_counter() - g.request_started_at) * 1000
        response.headers["X-Request-ID"] = g.trace_id
        response.headers["X-Response-Time-Ms"] = f"{elapsed:.2f}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.path.startswith("/api/sync"):
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
            response.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
        else:
            response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        app.logger.info(
            "%s %s %s %.2fms trace=%s",
            request.method,
            request.path,
            response.status_code,
            elapsed,
            g.trace_id,
        )
        return response
