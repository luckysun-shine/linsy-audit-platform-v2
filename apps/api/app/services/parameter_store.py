from __future__ import annotations

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app

from app.common.errors import AppError


VALUE_TYPES = {"string", "integer", "number", "boolean", "json"}
MASKED_VALUE = "********"


def _fernet() -> Fernet:
    material = current_app.config.get("PARAMETER_ENCRYPTION_KEY") or current_app.config["SECRET_KEY"]
    key = base64.urlsafe_b64encode(hashlib.sha256(str(material).encode("utf-8")).digest())
    return Fernet(key)


def normalize_value(value, value_type: str):
    if value_type not in VALUE_TYPES:
        raise AppError("VALIDATION_ERROR", "参数类型无效", 422)
    if value_type == "string":
        return "" if value is None else str(value)
    if value_type == "integer":
        if isinstance(value, bool):
            raise AppError("VALIDATION_ERROR", "整数参数不能使用布尔值", 422)
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise AppError("VALIDATION_ERROR", "参数值必须是整数", 422) from exc
    if value_type == "number":
        if isinstance(value, bool):
            raise AppError("VALIDATION_ERROR", "数值参数不能使用布尔值", 422)
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise AppError("VALIDATION_ERROR", "参数值必须是数值", 422) from exc
    if value_type == "boolean":
        if not isinstance(value, bool):
            raise AppError("VALIDATION_ERROR", "布尔参数只能为 true 或 false", 422)
        return value
    if not isinstance(value, (dict, list)):
        raise AppError("VALIDATION_ERROR", "JSON 参数必须是对象或数组", 422)
    return value


def encode_value(value, encrypted: bool) -> str:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return _fernet().encrypt(payload.encode("utf-8")).decode("ascii") if encrypted else payload


def decode_value(payload: str | None, encrypted: bool):
    if payload is None:
        return None
    try:
        raw = _fernet().decrypt(payload.encode("ascii")).decode("utf-8") if encrypted else payload
        return json.loads(raw)
    except (InvalidToken, ValueError, json.JSONDecodeError) as exc:
        raise AppError("PARAMETER_DECRYPT_FAILED", "敏感参数无法解密，请检查加密密钥", 500) from exc


def serialize_parameter(parameter, reveal_secret: bool = False) -> dict:
    value = decode_value(parameter.value_payload, parameter.encrypted)
    return {
        "id": parameter.id, "key": parameter.key, "group": parameter.group_code,
        "label": parameter.label,
        "value": value if reveal_secret or not parameter.encrypted else MASKED_VALUE,
        "hasValue": value is not None and value != "", "valueType": parameter.value_type,
        "encrypted": parameter.encrypted, "version": parameter.version,
        "description": parameter.description, "updatedBy": parameter.updated_by,
        "updatedAt": parameter.updated_at.isoformat(),
    }


def get_parameter(key: str, default=None, *, reveal_secret: bool = True):
    """Read a persisted system parameter by key; return default when missing/unavailable."""
    from app.extensions import db
    from app.models import SysParameter

    row = db.session.scalar(db.select(SysParameter).where(SysParameter.key == key))
    if not row:
        return default
    try:
        value = decode_value(row.value_payload, row.encrypted)
    except Exception:  # noqa: BLE001
        return default
    if row.encrypted and not reveal_secret:
        return MASKED_VALUE if value not in (None, "") else default
    return default if value is None else value
