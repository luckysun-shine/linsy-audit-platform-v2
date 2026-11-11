from __future__ import annotations

from functools import wraps

from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.common.errors import AppError
from app.extensions import db
from app.models import SysUser


def current_user() -> SysUser:
    user = db.session.get(SysUser, get_jwt_identity())
    if not user or user.status != "active":
        raise AppError("USER_UNAVAILABLE", "账号不存在或已停用", 403)
    return user


def permission_required(*codes: str):
    def decorate(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            verify_jwt_in_request()
            user = current_user()
            permissions = user.permission_codes
            if "*" not in permissions and not set(codes).issubset(permissions):
                raise AppError("PERMISSION_DENIED", "无权执行此操作", 403, {"required": list(codes)})
            return view(*args, **kwargs)
        return wrapped
    return decorate
