from __future__ import annotations

import gzip

from flask import Flask, request

from app.api.v2 import api_v2
from app.common.errors import register_error_handlers
from app.common.trace import register_request_tracing
from app.config import get_config
from app.commands import register_commands
from app.extensions import cors, db, jwt, migrate
from app.legacy_audit_tools import register_legacy_audit_tools
from app.sync_workspace import register_sync_workspace
from app.models import SysRevokedToken


def create_app(config_override: dict | None = None) -> Flask:
    """Create the V2 API application.

    The factory keeps test, development and production configuration isolated
    and gives migrated legacy capabilities a stable integration boundary.
    """

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(get_config())
    if config_override:
        app.config.update(config_override)

    app.config["APP_HOST"] = str(app.config.get("APP_HOST", "127.0.0.1"))
    app.config["APP_PORT"] = int(app.config.get("APP_PORT", 5001))
    app.config["DEBUG"] = bool(app.config.get("DEBUG", False))
    if str(app.config.get("SQLALCHEMY_DATABASE_URI", "")).startswith("sqlite"):
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}

    _validate_security_config(app)
    app.config["JSONIFY_PRETTYPRINT_REGULAR"] = False
    app.json.compact = True
    _init_extensions(app)
    register_request_tracing(app)
    _register_gzip(app)
    _register_security_headers(app)
    register_error_handlers(app)
    app.register_blueprint(api_v2, url_prefix="/api/v2")
    register_legacy_audit_tools(app)
    register_sync_workspace(app)
    from app.services.model_schedule import register_model_scheduler
    from app.services.ops_operation_executor import register_ops_operation_executor
    register_model_scheduler(app)
    register_ops_operation_executor(app)
    _register_jwt_handlers()
    register_commands(app)
    return app


def _init_extensions(app: Flask) -> None:
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-CSRF-TOKEN"],
        expose_headers=["X-Request-ID", "X-Response-Time-Ms"],
    )


def _register_jwt_handlers() -> None:
    from app.common.response import failure

    @jwt.token_in_blocklist_loader
    def is_revoked(_header, payload):
        jti = payload.get("jti")
        return bool(jti and db.session.get(SysRevokedToken, jti))

    @jwt.unauthorized_loader
    def missing_token(message):
        return failure("AUTH_REQUIRED", "请先登录", 401, message)

    @jwt.invalid_token_loader
    def invalid_token(message):
        return failure("INVALID_TOKEN", "登录凭证无效", 401, message)

    @jwt.expired_token_loader
    def expired_token(_header, _payload):
        return failure("TOKEN_EXPIRED", "登录已过期，请重新登录", 401)

    @jwt.revoked_token_loader
    def revoked_token(_header, _payload):
        return failure("TOKEN_REVOKED", "登录凭证已失效", 401)


def _register_gzip(app: Flask) -> None:
    @app.after_request
    def compress_response(response):
        if response.direct_passthrough or response.status_code < 200 or response.status_code >= 300:
            return response
        if response.headers.get("Content-Encoding"):
            return response
        if "gzip" not in (request.headers.get("Accept-Encoding") or "").lower():
            return response
        mimetype = response.mimetype or ""
        if not (mimetype.startswith("application/json") or mimetype.startswith("text/")):
            return response
        payload = response.get_data()
        if len(payload) < 1024:
            return response
        compressed = gzip.compress(payload, compresslevel=5)
        response.set_data(compressed)
        response.headers["Content-Encoding"] = "gzip"
        response.headers["Content-Length"] = str(len(compressed))
        response.headers["Vary"] = "Accept-Encoding"
        return response


def _register_security_headers(app: Flask) -> None:
    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if response.mimetype == "application/json":
            response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            response.headers.setdefault("Cache-Control", "no-store")
        if app.config["ENV_NAME"] == "production":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response


def _validate_security_config(app: Flask) -> None:
    if app.config["ENV_NAME"] != "production":
        return

    secret = str(app.config.get("SECRET_KEY", ""))
    if len(secret) < 32 or secret == "replace-with-a-random-secret":
        raise RuntimeError("Production SECRET_KEY must be a random value of at least 32 characters")
    jwt_secret = str(app.config.get("JWT_SECRET_KEY", ""))
    if len(jwt_secret) < 32 or jwt_secret == "replace-with-another-random-secret":
        raise RuntimeError("Production JWT_SECRET_KEY must be a random value of at least 32 characters")
    parameter_key = str(app.config.get("PARAMETER_ENCRYPTION_KEY", ""))
    if len(parameter_key) < 32 or parameter_key == "replace-with-an-independent-random-secret":
        raise RuntimeError("Production PARAMETER_ENCRYPTION_KEY must be an independent random value of at least 32 characters")
    if not app.config.get("JWT_COOKIE_SECURE"):
        raise RuntimeError("Production JWT_COOKIE_SECURE must be true")
    if "*" in app.config.get("CORS_ORIGINS", []):
        raise RuntimeError("Production CORS_ORIGINS must not contain wildcard origins")
