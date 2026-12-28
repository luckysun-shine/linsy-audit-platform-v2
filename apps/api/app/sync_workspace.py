"""Expose the local data-sync workspace to platform administrators."""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from pathlib import Path

import requests
from flask import Blueprint, Response, current_app, request
from flask_jwt_extended import verify_jwt_in_request

from app.common.errors import AppError
from app.common.security import current_user

sync_proxy = Blueprint("sync_workspace", __name__)
_ADMIN_ROLE_CODES = {"platform_admin", "admin", "test_admin"}
_UPSTREAM = "http://127.0.0.1:8766"
_HOP_HEADERS = {
    "connection",
    "content-encoding",
    "content-length",
    "keep-alive",
    "transfer-encoding",
    "x-frame-options",
}


def register_sync_workspace(app) -> None:
    app.register_blueprint(sync_proxy, url_prefix="/api/sync")
    if app.config.get("TESTING"):
        return
    if not _should_serve(app):
        return
    _start_sync_server(app)


def _should_serve(app) -> bool:
    launcher = Path(sys.argv[0] if sys.argv else "").name.lower()
    if launcher.startswith("gunicorn"):
        return True
    if launcher.startswith("flask") or (sys.argv and sys.argv[0].endswith(os.path.join("flask", "__main__.py"))):
        return "run" in sys.argv[1:] and (not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true")
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return False
    return True


def _try_lock(handle) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _start_sync_server(app) -> None:
    os.environ["SJ_SYNC_EMBEDDED"] = "1"
    data_dir = Path(app.instance_path) / "sj_sync"
    data_dir.mkdir(parents=True, exist_ok=True)

    def serve() -> None:
        # Only one worker hosts the sync server; the others stand by to take over.
        handle = open(data_dir / "server.lock", "a+")
        while not _try_lock(handle):
            time.sleep(5)
        while True:
            try:
                import uvicorn
                from sj_sync.app import create_app as create_sync_app

                sync_app = create_sync_app(data_dir, start_scheduler=True)
                config = uvicorn.Config(sync_app, host="127.0.0.1", port=8766, log_level="warning")
                uvicorn.Server(config).run()
            except BaseException:  # noqa: BLE001 - uvicorn exits with SystemExit on bind failure
                logging.getLogger(__name__).exception("Data sync server stopped")
            time.sleep(5)

    threading.Thread(target=serve, name="sj-sync", daemon=True).start()


@sync_proxy.before_request
def _attach_access_token() -> None:
    authorization = request.headers.get("Authorization", "")
    if authorization.lower().startswith("bearer "):
        return
    token = request.cookies.get("linsy_sync_token", "")
    if not token:
        return
    request.environ["HTTP_AUTHORIZATION"] = f"Bearer {token}"


def _require_admin():
    verify_jwt_in_request()
    user = current_user()
    permissions = user.permission_codes
    if "*" in permissions or "system:sync:read" in permissions:
        return user
    for role in user.roles:
        if role.code in _ADMIN_ROLE_CODES or "管理员" in (role.name or ""):
            return user
    raise AppError("PERMISSION_DENIED", "只有管理员可以查看数据同步", 403)


@sync_proxy.route("/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@sync_proxy.route("/<path:path>", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
def proxy_sync(path: str):
    _require_admin()
    upstream = f"{_UPSTREAM}/{path}"
    if request.query_string:
        upstream = f"{upstream}?{request.query_string.decode()}"
    headers = {}
    if request.content_type:
        headers["Content-Type"] = request.content_type
    if request.headers.get("Accept"):
        headers["Accept"] = request.headers.get("Accept")
    try:
        payload = request.get_data()
        for attempt in range(8):
            try:
                upstream_response = requests.request(
                    request.method,
                    upstream,
                    data=payload,
                    headers=headers,
                    timeout=110,
                    allow_redirects=False,
                )
                break
            except requests.ConnectionError:
                if attempt == 7:
                    raise
                time.sleep(0.5)
    except requests.RequestException:
        current_app.logger.exception("Data sync workspace is unavailable")
        raise AppError("SYNC_UNAVAILABLE", "数据同步服务暂时不可用", 503) from None

    response_headers = [
        (key, value)
        for key, value in upstream_response.headers.items()
        if key.lower() not in _HOP_HEADERS
    ]
    for index, (key, value) in enumerate(response_headers):
        if key.lower() == "location" and value.startswith("/"):
            response_headers[index] = (key, f"/api/sync{value}")
    return Response(upstream_response.content, upstream_response.status_code, response_headers)
