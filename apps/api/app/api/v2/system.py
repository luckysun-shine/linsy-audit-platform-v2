from flask import Blueprint, request
from sqlalchemy import or_

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import paginated, success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import (
    BizOperationLog, SysDataScope, SysDictionary, SysParameter, SysParameterRevision,
    SysPermission, SysRole, SysUser,
)
from app.services.parameter_store import MASKED_VALUE, encode_value, normalize_value, serialize_parameter


system_bp = Blueprint("system", __name__)
USER_STATUSES = {"active", "disabled", "pending"}
SCOPE_TYPES = {"all", "department", "department_and_children", "self", "custom"}
DICTIONARY_STATUSES = {"active", "disabled"}


def _page(model, statement):
    page = max(request.args.get("page", 1, type=int), 1)
    size = min(max(request.args.get("pageSize", 20, type=int), 1), 100)
    total = db.session.scalar(db.select(db.func.count()).select_from(statement.subquery())) or 0
    items = db.session.scalars(statement.offset((page - 1) * size).limit(size)).all()
    return items, page, size, total


@system_bp.get("/users")
@permission_required("system:user:read")
def users():
    keyword = request.args.get("keyword", "").strip()
    status = request.args.get("status", "").strip()
    department_id = request.args.get("departmentId", "").strip()
    statement = db.select(SysUser).order_by(SysUser.created_at.desc())
    if keyword:
        statement = statement.where(or_(SysUser.username.contains(keyword), SysUser.name.contains(keyword)))
    if status:
        statement = statement.where(SysUser.status == status)
    if department_id:
        statement = statement.where(SysUser.department_id == department_id)
    items, page, size, total = _page(SysUser, statement)
    return paginated([item.to_dict(include_access=True) for item in items], page, size, total)


@system_bp.post("/users")
@permission_required("system:user:write")
def create_user():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    name = str(data.get("name", "")).strip()
    if not username or len(password) < 8 or not name:
        raise AppError("VALIDATION_ERROR", "账号、姓名必填，密码至少 8 位", 422)
    if db.session.scalar(db.select(SysUser).where(SysUser.username == username)):
        raise AppError("USERNAME_EXISTS", "账号已存在", 409)
    if data.get("status", "active") not in USER_STATUSES:
        raise AppError("VALIDATION_ERROR", "用户状态无效", 422)
    user = SysUser(username=username, name=name, employee_no=data.get("employeeNo"), email=data.get("email"),
                   phone=data.get("phone"), department_id=data.get("departmentId"), status=data.get("status", "active"))
    user.set_password(password)
    role_ids = data.get("roleIds") or []
    if role_ids:
        user.roles = db.session.scalars(db.select(SysRole).where(SysRole.id.in_(role_ids))).all()
    db.session.add(user)
    db.session.flush()
    write_operation(current_user().id, "create", "user", user.id, {"username": username})
    db.session.commit()
    return success(user.to_dict(include_access=True), "用户创建成功", 201)


@system_bp.patch("/users/<user_id>")
@permission_required("system:user:write")
def update_user(user_id: str):
    user = db.session.get(SysUser, user_id)
    if not user:
        raise AppError("USER_NOT_FOUND", "用户不存在", 404)
    data = request.get_json(silent=True) or {}
    if "status" in data and data["status"] not in USER_STATUSES:
        raise AppError("VALIDATION_ERROR", "用户状态无效", 422)
    for api_name, attr in {"name": "name", "email": "email", "phone": "phone", "departmentId": "department_id", "status": "status"}.items():
        if api_name in data:
            setattr(user, attr, data[api_name])
    if data.get("password"):
        if len(data["password"]) < 8:
            raise AppError("VALIDATION_ERROR", "密码至少 8 位", 422)
        user.set_password(data["password"])
    if "roleIds" in data:
        user.roles = db.session.scalars(db.select(SysRole).where(SysRole.id.in_(data["roleIds"] or [""]))).all()
    write_operation(current_user().id, "update", "user", user.id)
    db.session.commit()
    return success(user.to_dict(include_access=True), "用户更新成功")


@system_bp.get("/roles")
@permission_required("system:role:read")
def roles():
    return success([item.to_dict() for item in db.session.scalars(db.select(SysRole).order_by(SysRole.name)).all()])


@system_bp.post("/roles")
@permission_required("system:role:write")
def create_role():
    data = request.get_json(silent=True) or {}
    if not data.get("code") or not data.get("name"):
        raise AppError("VALIDATION_ERROR", "角色编码和名称必填", 422)
    if db.session.scalar(db.select(SysRole).where(SysRole.code == data["code"])):
        raise AppError("ROLE_EXISTS", "角色编码已存在", 409)
    role = SysRole(code=data["code"], name=data["name"], description=data.get("description"))
    codes = data.get("permissions") or []
    role.permissions = db.session.scalars(db.select(SysPermission).where(SysPermission.code.in_(codes or [""]))).all()
    db.session.add(role)
    db.session.flush()
    write_operation(current_user().id, "create", "role", role.id)
    db.session.commit()
    return success(role.to_dict(), "角色创建成功", 201)


@system_bp.patch("/roles/<role_id>")
@permission_required("system:role:write")
def update_role(role_id: str):
    role = db.session.get(SysRole, role_id)
    if not role:
        raise AppError("ROLE_NOT_FOUND", "角色不存在", 404)
    data = request.get_json(silent=True) or {}
    if "name" in data:
        role.name = str(data["name"]).strip()
    if "description" in data:
        role.description = data["description"]
    if "permissions" in data:
        codes = data["permissions"] or []
        role.permissions = db.session.scalars(db.select(SysPermission).where(SysPermission.code.in_(codes or [""]))).all()
    write_operation(current_user().id, "update", "role", role.id, {"code": role.code})
    db.session.commit()
    return success(role.to_dict(), "角色更新成功")


@system_bp.get("/permissions")
@permission_required("system:role:read")
def permissions():
    return success([item.to_dict() for item in db.session.scalars(db.select(SysPermission).order_by(SysPermission.module, SysPermission.code)).all()])


@system_bp.put("/users/<user_id>/data-scopes")
@permission_required("system:user:write")
def replace_scopes(user_id: str):
    user = db.session.get(SysUser, user_id)
    if not user:
        raise AppError("USER_NOT_FOUND", "用户不存在", 404)
    scopes = request.get_json(silent=True) or []
    if not isinstance(scopes, list) or any(not isinstance(item, dict) or item.get("type") not in SCOPE_TYPES for item in scopes):
        raise AppError("VALIDATION_ERROR", "数据范围格式无效", 422)
    user.data_scopes = [SysDataScope(scope_type=item.get("type", "self"), scope_value=item.get("value")) for item in scopes]
    write_operation(current_user().id, "replace", "data_scope", user.id, {"count": len(scopes)})
    db.session.commit()
    return success([item.to_dict() for item in user.data_scopes], "数据范围已更新")


@system_bp.get("/operation-logs")
@permission_required("system:log:read")
def operation_logs():
    statement = db.select(BizOperationLog).order_by(BizOperationLog.created_at.desc())
    items, page, size, total = _page(BizOperationLog, statement)
    return paginated([item.to_dict() for item in items], page, size, total)


@system_bp.get("/dictionaries")
@permission_required("system:config:read")
def dictionaries():
    dict_type = request.args.get("type", "").strip()
    status = request.args.get("status", "").strip()
    statement = db.select(SysDictionary).order_by(
        SysDictionary.dict_type, SysDictionary.sort_order, SysDictionary.code
    )
    if dict_type:
        statement = statement.where(SysDictionary.dict_type == dict_type)
    if status:
        statement = statement.where(SysDictionary.status == status)
    return success([item.to_dict() for item in db.session.scalars(statement).all()])


def _dictionary_payload(data: dict) -> dict:
    values = {
        "dict_type": str(data.get("type", "")).strip(),
        "code": str(data.get("code", "")).strip(),
        "label": str(data.get("label", "")).strip(),
        "value": data.get("value"), "parent_code": data.get("parentCode"),
        "sort_order": data.get("sortOrder", 0), "status": data.get("status", "active"),
        "description": data.get("description"), "extra_json": data.get("extra") or {},
    }
    if not values["dict_type"] or not values["code"] or not values["label"]:
        raise AppError("VALIDATION_ERROR", "字典类型、编码和名称必填", 422)
    if values["status"] not in DICTIONARY_STATUSES:
        raise AppError("VALIDATION_ERROR", "字典状态无效", 422)
    try:
        values["sort_order"] = int(values["sort_order"])
    except (TypeError, ValueError) as exc:
        raise AppError("VALIDATION_ERROR", "排序值必须是整数", 422) from exc
    if not isinstance(values["extra_json"], dict):
        raise AppError("VALIDATION_ERROR", "字典扩展信息必须是对象", 422)
    return values


@system_bp.post("/dictionaries")
@permission_required("system:config:write")
def create_dictionary():
    values = _dictionary_payload(request.get_json(silent=True) or {})
    exists = db.session.scalar(db.select(SysDictionary).where(
        SysDictionary.dict_type == values["dict_type"], SysDictionary.code == values["code"]
    ))
    if exists:
        raise AppError("DICTIONARY_EXISTS", "同一类型下字典编码已存在", 409)
    item = SysDictionary(**values)
    db.session.add(item)
    db.session.flush()
    write_operation(current_user().id, "create", "dictionary", item.id,
                    {"type": item.dict_type, "code": item.code})
    db.session.commit()
    return success(item.to_dict(), "字典项创建成功", 201)


@system_bp.patch("/dictionaries/<item_id>")
@permission_required("system:config:write")
def update_dictionary(item_id: str):
    item = db.session.get(SysDictionary, item_id)
    if not item:
        raise AppError("DICTIONARY_NOT_FOUND", "字典项不存在", 404)
    data = request.get_json(silent=True) or {}
    merged = {
        "type": data.get("type", item.dict_type), "code": data.get("code", item.code),
        "label": data.get("label", item.label), "value": data.get("value", item.value),
        "parentCode": data.get("parentCode", item.parent_code),
        "sortOrder": data.get("sortOrder", item.sort_order), "status": data.get("status", item.status),
        "description": data.get("description", item.description), "extra": data.get("extra", item.extra_json),
    }
    values = _dictionary_payload(merged)
    duplicate = db.session.scalar(db.select(SysDictionary).where(
        SysDictionary.dict_type == values["dict_type"], SysDictionary.code == values["code"],
        SysDictionary.id != item.id,
    ))
    if duplicate:
        raise AppError("DICTIONARY_EXISTS", "同一类型下字典编码已存在", 409)
    for field, value in values.items():
        setattr(item, field, value)
    write_operation(current_user().id, "update", "dictionary", item.id,
                    {"type": item.dict_type, "code": item.code, "status": item.status})
    db.session.commit()
    return success(item.to_dict(), "字典项更新成功")


@system_bp.get("/parameters")
@permission_required("system:config:read")
def parameters():
    group = request.args.get("group", "").strip()
    statement = db.select(SysParameter).order_by(SysParameter.group_code, SysParameter.key)
    if group:
        statement = statement.where(SysParameter.group_code == group)
    return success([serialize_parameter(item) for item in db.session.scalars(statement).all()])


def _prepare_parameter(data: dict, existing: SysParameter | None = None) -> dict:
    key = str(data.get("key", existing.key if existing else "")).strip()
    group = str(data.get("group", existing.group_code if existing else "")).strip()
    label = str(data.get("label", existing.label if existing else "")).strip()
    value_type = str(data.get("valueType", existing.value_type if existing else "string")).strip()
    encrypted = bool(data.get("encrypted", existing.encrypted if existing else False))
    if not key or not group or not label:
        raise AppError("VALIDATION_ERROR", "参数编码、分组和名称必填", 422)
    supplied_value = data.get("value", MASKED_VALUE if existing and existing.encrypted else None)
    keep_secret = bool(existing and existing.encrypted and supplied_value == MASKED_VALUE and encrypted)
    normalized = None if keep_secret else normalize_value(supplied_value, value_type)
    return {
        "key": key, "group": group, "label": label, "valueType": value_type,
        "encrypted": encrypted, "value": normalized, "keepSecret": keep_secret,
        "description": data.get("description", existing.description if existing else None),
        "changeNote": str(data.get("changeNote", "参数保存")).strip()[:255],
    }


@system_bp.put("/parameters")
@permission_required("system:config:write")
def save_parameters():
    body = request.get_json(silent=True) or {}
    items = body.get("items") if isinstance(body, dict) else None
    if not isinstance(items, list) or not items:
        raise AppError("VALIDATION_ERROR", "参数列表不能为空", 422)
    keys = [str(item.get("key", "")).strip() for item in items if isinstance(item, dict)]
    if len(keys) != len(items) or len(keys) != len(set(keys)):
        raise AppError("VALIDATION_ERROR", "参数编码不能为空且批次内不能重复", 422)
    existing_by_key = {item.key: item for item in db.session.scalars(
        db.select(SysParameter).where(SysParameter.key.in_(keys))
    ).all()}
    prepared = [
        _prepare_parameter(data, existing_by_key.get(str(data["key"]).strip())) for data in items
    ]
    actor = current_user()
    saved = []
    for values in prepared:
        parameter = existing_by_key.get(values["key"])
        if not parameter:
            parameter = SysParameter(key=values["key"], version=1)
            db.session.add(parameter)
        else:
            parameter.version += 1
        parameter.group_code = values["group"]
        parameter.label = values["label"]
        parameter.description = values["description"]
        if not values["keepSecret"]:
            parameter.value_payload = encode_value(values["value"], values["encrypted"])
            parameter.value_type = values["valueType"]
            parameter.encrypted = values["encrypted"]
        parameter.updated_by = actor.id
        db.session.flush()
        db.session.add(SysParameterRevision(
            parameter_id=parameter.id, version=parameter.version, value_payload=parameter.value_payload,
            value_type=parameter.value_type, encrypted=parameter.encrypted,
            change_note=values["changeNote"], changed_by=actor.id,
        ))
        saved.append(parameter)
    write_operation(actor.id, "save", "system_parameter", None,
                    {"keys": keys, "count": len(saved)})
    db.session.commit()
    return success([serialize_parameter(item) for item in saved], "系统参数已保存")


@system_bp.get("/parameters/<path:key>/history")
@permission_required("system:config:read")
def parameter_history(key: str):
    parameter = db.session.scalar(db.select(SysParameter).where(SysParameter.key == key))
    if not parameter:
        raise AppError("PARAMETER_NOT_FOUND", "系统参数不存在", 404)
    revisions = db.session.scalars(db.select(SysParameterRevision).where(
        SysParameterRevision.parameter_id == parameter.id
    ).order_by(SysParameterRevision.version.desc())).all()
    return success([{
        "id": item.id, "key": key, "version": item.version, "value": MASKED_VALUE if item.encrypted else None,
        "encrypted": item.encrypted, "valueType": item.value_type, "changeNote": item.change_note,
        "changedBy": item.changed_by, "createdAt": item.created_at.isoformat(),
    } for item in revisions])


@system_bp.post("/parameters/<path:key>/rollback")
@permission_required("system:config:write")
def rollback_parameter(key: str):
    parameter = db.session.scalar(db.select(SysParameter).where(SysParameter.key == key))
    if not parameter:
        raise AppError("PARAMETER_NOT_FOUND", "系统参数不存在", 404)
    data = request.get_json(silent=True) or {}
    try:
        target_version = int(data.get("version"))
    except (TypeError, ValueError) as exc:
        raise AppError("VALIDATION_ERROR", "回滚版本无效", 422) from exc
    target = db.session.scalar(db.select(SysParameterRevision).where(
        SysParameterRevision.parameter_id == parameter.id,
        SysParameterRevision.version == target_version,
    ))
    if not target:
        raise AppError("PARAMETER_VERSION_NOT_FOUND", "参数历史版本不存在", 404)
    actor = current_user()
    parameter.version += 1
    parameter.value_payload = target.value_payload
    parameter.value_type = target.value_type
    parameter.encrypted = target.encrypted
    parameter.updated_by = actor.id
    revision = SysParameterRevision(
        parameter_id=parameter.id, version=parameter.version, value_payload=target.value_payload,
        value_type=target.value_type, encrypted=target.encrypted,
        change_note=str(data.get("changeNote") or f"回滚至 V{target_version}")[:255], changed_by=actor.id,
    )
    db.session.add(revision)
    write_operation(actor.id, "rollback", "system_parameter", parameter.id,
                    {"key": key, "targetVersion": target_version, "newVersion": parameter.version})
    db.session.commit()
    return success(serialize_parameter(parameter), f"参数已回滚至 V{target_version}")
