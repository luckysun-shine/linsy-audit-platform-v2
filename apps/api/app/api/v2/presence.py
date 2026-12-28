"""员工轨迹只读查询、回源单据与备注。"""

from __future__ import annotations

from flask import Blueprint, request

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.services.presence_audit import add_note, delete_note, health, list_data_issues, load_bundle, load_source_doc

presence_bp = Blueprint("presence", __name__)


def _warehouse_error(exc: Exception) -> AppError:
    return AppError("PRESENCE_WAREHOUSE_UNAVAILABLE", f"轨迹仓暂不可用：{exc}", 503)


@presence_bp.get("/health")
@permission_required("supervision:profile:read")
def presence_health():
    return success(health())


@presence_bp.get("/bundle")
@permission_required("supervision:profile:read")
def presence_bundle():
    date_from = (request.args.get("from") or request.args.get("dateFrom") or "").strip() or None
    date_to = (request.args.get("to") or request.args.get("dateTo") or "").strip() or None
    try:
        return success(load_bundle(date_from, date_to))
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc


@presence_bp.get("/source-doc")
@permission_required("supervision:profile:read")
def presence_source_doc():
    source = (request.args.get("source") or "").strip()
    record_id = (request.args.get("id") or request.args.get("recordId") or "").strip()
    if not source or not record_id:
        raise AppError("VALIDATION_ERROR", "需要 source 与 id", 422)
    try:
        doc = load_source_doc(source, record_id)
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    if not doc:
        raise AppError("NOT_FOUND", "未找到对应原始单据", 404)
    return success(doc)


@presence_bp.post("/notes")
@permission_required("supervision:profile:read")
def presence_add_note():
    body = request.get_json(silent=True) or {}
    user = current_user()
    try:
        note = add_note(
            str(body.get("employeeNo") or "").strip(),
            str(body.get("bizDate") or "").strip(),
            str(body.get("content") or ""),
            str(body.get("author") or user.name or user.username),
        )
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    return success(note, "备注已保存", 201)


@presence_bp.delete("/notes/<note_id>")
@permission_required("supervision:profile:read")
def presence_delete_note(note_id: str):
    try:
        delete_note(note_id)
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    return success({"id": note_id}, "备注已删除")


@presence_bp.get("/data-issues")
@permission_required("supervision:profile:read")
def presence_data_issues():
    try:
        items = list_data_issues(int(request.args.get("limit") or 100))
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    return success({"items": items, "total": len(items)})
