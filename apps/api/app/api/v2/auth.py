from datetime import timedelta

from flask import Blueprint, current_app, request
from flask_jwt_extended import (
    create_access_token, create_refresh_token, get_jwt, get_jwt_identity,
    jwt_required, set_refresh_cookies, unset_jwt_cookies,
)

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user
from app.extensions import db
from app.models import SysRevokedToken, SysUser
from app.models.system import utcnow


auth_bp = Blueprint("auth", __name__)


def _tokens(user: SysUser) -> tuple[str, str]:
    claims = {"roles": [role.code for role in user.roles], "permissions": sorted(user.permission_codes)}
    return (
        create_access_token(identity=user.id, additional_claims=claims),
        create_refresh_token(identity=user.id),
    )


@auth_bp.post("/login")
def login():
    payload = request.get_json(silent=True) or {}
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))
    if not username or not password:
        raise AppError("VALIDATION_ERROR", "请输入账号和密码", 422)
    user = db.session.scalar(db.select(SysUser).where(SysUser.username == username))
    now = utcnow()
    if user and user.locked_until and user.locked_until > now:
        raise AppError("ACCOUNT_LOCKED", "登录失败次数过多，请稍后再试", 423)
    if not user or not user.check_password(password):
        if user:
            user.failed_login_count += 1
            if user.failed_login_count >= current_app.config["LOGIN_MAX_FAILURES"]:
                user.locked_until = now + timedelta(minutes=current_app.config["LOGIN_LOCK_MINUTES"])
            db.session.commit()
        raise AppError("INVALID_CREDENTIALS", "账号或密码错误", 401)
    if user.status != "active":
        raise AppError("USER_DISABLED", "账号已停用", 403)
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    access_token, refresh_token = _tokens(user)
    write_operation(user.id, "login", "session", user.id)
    db.session.commit()
    response, status = success({"accessToken": access_token, "user": user.to_dict(include_access=True)})
    set_refresh_cookies(response, refresh_token)
    return response, status


@auth_bp.post("/refresh")
@jwt_required(refresh=True, locations=["cookies"])
def refresh():
    user = db.session.get(SysUser, get_jwt_identity())
    if not user or user.status != "active":
        raise AppError("USER_UNAVAILABLE", "账号不存在或已停用", 403)
    access_token, refresh_token = _tokens(user)
    old = get_jwt()
    db.session.add(SysRevokedToken(jti=old["jti"], expires_at=utcnow() + current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]))
    db.session.commit()
    response, status = success({"accessToken": access_token, "user": user.to_dict(include_access=True)})
    set_refresh_cookies(response, refresh_token)
    return response, status


@auth_bp.get("/me")
@jwt_required()
def me():
    return success(current_user().to_dict(include_access=True))


@auth_bp.post("/logout")
@jwt_required(refresh=True, locations=["cookies"])
def logout():
    payload = get_jwt()
    db.session.add(SysRevokedToken(jti=payload["jti"], expires_at=utcnow() + current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]))
    write_operation(get_jwt_identity(), "logout", "session", get_jwt_identity())
    db.session.commit()
    response, status = success(message="已安全退出")
    unset_jwt_cookies(response)
    return response, status
