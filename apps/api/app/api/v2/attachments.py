from __future__ import annotations

import hashlib
import re
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, request, send_file
from flask_jwt_extended import jwt_required

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user
from app.extensions import db
from app.models import BizAttachment, SupervisionCase
from app.services.audit_workspace import user_can_access_audit_object
from app.services.supervision_workspace import user_can_view_all_cases
from app.models.system import utcnow


attachments_bp = Blueprint("attachments", __name__)
SAFE_BUSINESS_TYPE = re.compile(r"^[a-z0-9_-]{1,64}$")
PREVIEWABLE_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt"}


def _ensure_business_access(record: BizAttachment, write: bool = False) -> None:
    user = current_user()
    codes = set(user.permission_codes)
    if record.business_type.startswith("audit_"):
        required = "audit:workspace:write" if write else "audit:workspace:read"
        if "*" not in codes and required not in codes:
            raise AppError("PERMISSION_DENIED", "无权访问该审计附件", 403)
        object_type = record.business_type.removeprefix("audit_")
        if not user_can_access_audit_object(user, object_type, record.business_id):
            raise AppError("PERMISSION_DENIED", "当前账号不在该审计对象授权范围内", 403)
        return
    if record.business_type == "supervision_case":
        required = "supervision:attachment:write" if write else "supervision:workspace:read"
        if "*" not in codes and required not in codes:
            raise AppError("PERMISSION_DENIED", "无权访问该案件材料", 403)
        case = db.session.scalar(db.select(SupervisionCase).where(SupervisionCase.code == record.business_id))
        if not case:
            raise AppError("SUPERVISION_CASE_NOT_FOUND", "监察案件不存在", 404)
        if user_can_view_all_cases(user) or "*" in codes:
            return
        header = case.raw_header_json or {}
        members = {value.strip() for value in re.split(r"[,，、]", f"{case.lead or ''}、{case.assistants or ''}") if value.strip()}
        members.update(str(value).strip() for value in header.get("accessList", []) if str(value).strip())
        if user.name not in members:
            raise AppError("PERMISSION_DENIED", "当前账号不在该案件成员或授权名单中", 403)
        return
    if "*" not in codes:
        raise AppError("PERMISSION_DENIED", "无权访问该附件", 403)


def _path(storage_key: str) -> Path:
    root = Path(current_app.config["UPLOAD_ROOT"]).resolve()
    target = (root / storage_key).resolve()
    if root not in target.parents:
        raise AppError("INVALID_FILE_PATH", "附件路径无效", 400)
    return target


@attachments_bp.post("")
@jwt_required()
def upload():
    file = request.files.get("file")
    business_type = request.form.get("businessType", "").strip()
    business_id = request.form.get("businessId", "").strip()
    if business_type == "supervision_case":
        raise AppError("CASE_DISPLAY_ONLY", "监察案件的正式办理在 OA 中完成，平台仅展示案件内容", 409)
    if not file or not file.filename or not business_type or not business_id:
        raise AppError("VALIDATION_ERROR", "文件、业务类型和业务编号必填", 422)
    if not SAFE_BUSINESS_TYPE.fullmatch(business_type):
        raise AppError("VALIDATION_ERROR", "业务类型格式无效", 422)
    original_name = Path(file.filename.replace("\\", "/")).name.strip()
    if not original_name or original_name in {".", ".."}:
        raise AppError("VALIDATION_ERROR", "附件名称无效", 422)
    extension = Path(original_name).suffix.lower().lstrip(".")
    if extension not in current_app.config["ALLOWED_UPLOAD_EXTENSIONS"]:
        raise AppError("FILE_TYPE_NOT_ALLOWED", "不支持该附件类型", 415)
    content = file.read()
    storage_key = f"{business_type}/{uuid4().hex}.{extension}"
    target = _path(storage_key)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    user = current_user()
    record = BizAttachment(business_type=business_type, business_id=business_id,
                           original_name=original_name, storage_key=storage_key,
                           mime_type=file.mimetype or "application/octet-stream", size=len(content),
                           sha256=hashlib.sha256(content).hexdigest(), uploader_id=user.id)
    _ensure_business_access(record, write=True)
    db.session.add(record)
    db.session.flush()
    write_operation(user.id, "upload", "attachment", record.id, {"businessType": business_type})
    db.session.commit()
    return success(record.to_dict(), "附件上传成功", 201)


@attachments_bp.get("")
@jwt_required()
def list_attachments():
    business_type = request.args.get("businessType", "")
    business_id = request.args.get("businessId", "")
    user = current_user()
    if "*" not in user.permission_codes and (not business_type or not business_id):
        raise AppError("VALIDATION_ERROR", "查询附件时必须指定业务类型和业务编号", 422)
    statement = db.select(BizAttachment).where(BizAttachment.deleted_at.is_(None))
    if business_type:
        statement = statement.where(BizAttachment.business_type == business_type)
    if business_id:
        statement = statement.where(BizAttachment.business_id == business_id)
    records = db.session.scalars(statement.order_by(BizAttachment.created_at.desc())).all()
    for record in records:
        _ensure_business_access(record)
    return success([item.to_dict() for item in records])


def _serve_attachment(record: BizAttachment, *, as_attachment: bool):
    target = _path(record.storage_key)
    if not target.is_file():
        raise AppError("ATTACHMENT_FILE_MISSING", "附件文件缺失", 404)
    return send_file(
        target,
        as_attachment=as_attachment,
        download_name=record.original_name,
        mimetype=record.mime_type or "application/octet-stream",
    )


@attachments_bp.get("/<attachment_id>/download")
@jwt_required()
def download(attachment_id: str):
    record = db.session.get(BizAttachment, attachment_id)
    if not record or record.deleted_at:
        raise AppError("ATTACHMENT_NOT_FOUND", "附件不存在", 404)
    _ensure_business_access(record)
    write_operation(current_user().id, "download", "attachment", record.id, {
        "businessType": record.business_type, "businessId": record.business_id,
    })
    db.session.commit()
    return _serve_attachment(record, as_attachment=True)


@attachments_bp.get("/<attachment_id>/preview")
@jwt_required()
def preview(attachment_id: str):
    record = db.session.get(BizAttachment, attachment_id)
    if not record or record.deleted_at:
        raise AppError("ATTACHMENT_NOT_FOUND", "附件不存在", 404)
    _ensure_business_access(record)
    extension = Path(record.original_name).suffix.lower()
    inline = extension in PREVIEWABLE_EXTENSIONS or (record.mime_type or "").startswith(("image/", "text/", "application/pdf"))
    write_operation(current_user().id, "preview", "attachment", record.id, {
        "businessType": record.business_type, "businessId": record.business_id, "inline": inline,
    })
    db.session.commit()
    return _serve_attachment(record, as_attachment=not inline)


@attachments_bp.delete("/<attachment_id>")
@jwt_required()
def delete(attachment_id: str):
    record = db.session.get(BizAttachment, attachment_id)
    if not record or record.deleted_at:
        raise AppError("ATTACHMENT_NOT_FOUND", "附件不存在", 404)
    if record.business_type == "supervision_case":
        raise AppError("CASE_DISPLAY_ONLY", "监察案件的正式办理在 OA 中完成，平台仅展示案件内容", 409)
    user = current_user()
    _ensure_business_access(record, write=True)
    if record.uploader_id != user.id and "*" not in user.permission_codes:
        raise AppError("PERMISSION_DENIED", "只能删除自己上传的附件", 403)
    record.deleted_at = utcnow()
    write_operation(user.id, "delete", "attachment", record.id)
    db.session.commit()
    return success(message="附件已删除")
