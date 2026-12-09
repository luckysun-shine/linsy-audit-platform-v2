from __future__ import annotations

import json

from flask import Blueprint, request, send_file

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import paginated, success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import ImportBatch, ImportRow
from app.services.excel_imports import (
    build_import_template, commit_batch, preflight_import, rollback_batch, template_catalog,
)


imports_bp = Blueprint("imports", __name__)


def _json_form(name: str) -> dict:
    raw = request.form.get(name, "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        raise AppError("VALIDATION_ERROR", f"{name} 不是有效 JSON", 422) from error
    if not isinstance(value, dict):
        raise AppError("VALIDATION_ERROR", f"{name} 必须是 JSON 对象", 422)
    return value


@imports_bp.get("/templates")
@permission_required("system:import:read")
def templates():
    return success(template_catalog())


@imports_bp.get("/templates/<template_code>/download")
@permission_required("system:import:read")
def download_template(template_code: str):
    context = {}
    if request.args.get("year"):
        context["year"] = request.args.get("year")
    if request.args.get("period"):
        context["period"] = request.args.get("period")
    buffer, download_name = build_import_template(template_code, context)
    return send_file(
        buffer, as_attachment=True, download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@imports_bp.post("/preflight")
@permission_required("system:import:write")
def preflight():
    file = request.files.get("file")
    if not file or not file.filename:
        raise AppError("VALIDATION_ERROR", "请选择 Excel 或 CSV 文件", 422)
    actor = current_user()
    batch = preflight_import(
        file=file, creator_id=actor.id,
        template_code=request.form.get("templateCode") or None,
        sheet_name=request.form.get("sheetName") or None,
        mapping=_json_form("mapping"), context=_json_form("context"),
    )
    write_operation(actor.id, "preflight", "import_batch", batch.id, {
        "templateCode": batch.template_code, "status": batch.status,
        "total": batch.total_count, "errors": batch.error_count,
    })
    db.session.commit()
    return success(batch.to_dict(), "导入预检完成", 201)


@imports_bp.get("/batches")
@permission_required("system:import:read")
def batches():
    page = max(int(request.args.get("page", 1)), 1)
    page_size = min(max(int(request.args.get("pageSize", 20)), 1), 100)
    statement = db.select(ImportBatch)
    if request.args.get("templateCode"):
        statement = statement.where(ImportBatch.template_code == request.args["templateCode"])
    if request.args.get("status"):
        statement = statement.where(ImportBatch.status == request.args["status"])
    total = db.session.scalar(db.select(db.func.count()).select_from(statement.subquery())) or 0
    items = db.session.scalars(
        statement.order_by(ImportBatch.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return paginated([item.to_dict() for item in items], page, page_size, total)


@imports_bp.get("/batches/<batch_id>")
@permission_required("system:import:read")
def batch_detail(batch_id: str):
    batch = db.session.get(ImportBatch, batch_id)
    if not batch:
        raise AppError("IMPORT_BATCH_NOT_FOUND", "导入批次不存在", 404)
    status = request.args.get("rowStatus")
    statement = db.select(ImportRow).where(ImportRow.batch_id == batch.id)
    if status:
        statement = statement.where(ImportRow.status == status)
    rows = db.session.scalars(statement.order_by(ImportRow.row_number).limit(200)).all()
    return success({**batch.to_dict(), "rows": [row.to_dict() for row in rows]})


@imports_bp.post("/batches/<batch_id>/commit")
@permission_required("system:import:commit")
def commit(batch_id: str):
    batch = db.session.get(ImportBatch, batch_id)
    if not batch:
        raise AppError("IMPORT_BATCH_NOT_FOUND", "导入批次不存在", 404)
    actor = current_user()
    batch = commit_batch(batch, actor.id)
    write_operation(actor.id, "commit", "import_batch", batch.id, {"count": batch.valid_count})
    db.session.commit()
    return success(batch.to_dict(), "导入数据已确认入库")


@imports_bp.post("/batches/<batch_id>/rollback")
@permission_required("system:import:commit")
def rollback(batch_id: str):
    batch = db.session.get(ImportBatch, batch_id)
    if not batch:
        raise AppError("IMPORT_BATCH_NOT_FOUND", "导入批次不存在", 404)
    actor = current_user()
    batch = rollback_batch(batch, actor.id)
    write_operation(actor.id, "rollback", "import_batch", batch.id, {"count": batch.valid_count})
    db.session.commit()
    return success(batch.to_dict(), "导入批次已回滚")
