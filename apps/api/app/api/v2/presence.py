"""员工轨迹只读查询、回源单据、备注与底表导入。"""

from __future__ import annotations

from flask import Blueprint, Response, current_app, request

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.services.presence_audit import (
    add_note,
    delete_note,
    health,
    list_data_issues,
    load_bundle,
    load_day_timeline,
    load_face_photo,
    load_source_doc,
)
from app.services.presence_audit import staging_import
from app.sync_workspace import _require_admin

presence_bp = Blueprint("presence", __name__)


def _warehouse_error(exc: Exception) -> AppError:
    return AppError("PRESENCE_WAREHOUSE_UNAVAILABLE", f"轨迹仓暂不可用：{exc}", 503)


def _require_staging_admin():
    return _require_admin()


@presence_bp.get("/health")
@permission_required("supervision:profile:read")
def presence_health():
    return success(health())


@presence_bp.get("/bundle")
@permission_required("supervision:profile:read")
def presence_bundle():
    date_from = (request.args.get("from") or request.args.get("dateFrom") or "").strip() or None
    date_to = (request.args.get("to") or request.args.get("dateTo") or "").strip() or None
    raw_include = request.args.get("includeSegments")
    # Old pages expect segments in the bundle. Slim only when the client asks for it.
    if raw_include is None or str(raw_include).strip() == "":
        include_segments = True
    else:
        include_segments = str(raw_include).strip().lower() in {"1", "true", "yes", "on"}
    try:
        return success(load_bundle(date_from, date_to, include_segments=include_segments))
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc


@presence_bp.get("/day-timeline")
@permission_required("supervision:profile:read")
def presence_day_timeline():
    employee_no = (request.args.get("employeeNo") or request.args.get("employee_no") or "").strip()
    biz_date = (request.args.get("date") or request.args.get("bizDate") or "").strip()
    try:
        return success(load_day_timeline(employee_no, biz_date))
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc


@presence_bp.get("/source-doc")
@permission_required("supervision:profile:read")
def presence_source_doc():
    source = (request.args.get("source") or "").strip()
    record_id = (request.args.get("id") or request.args.get("recordId") or "").strip()
    employee_no = (request.args.get("employeeNo") or request.args.get("employee_no") or "").strip()
    biz_date = (request.args.get("date") or request.args.get("bizDate") or "").strip()
    if not source or not record_id:
        raise AppError("VALIDATION_ERROR", "需要 source 与 id", 422)
    try:
        doc = load_source_doc(source, record_id, employee_no, biz_date)
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    if not doc:
        raise AppError("NOT_FOUND", "未找到对应原始单据", 404)
    return success(doc)


@presence_bp.get("/face-photo")
@permission_required("supervision:profile:read")
def presence_face_photo():
    record_id = (request.args.get("id") or request.args.get("recordId") or "").strip()
    if not record_id:
        raise AppError("VALIDATION_ERROR", "需要照片记录号", 422)
    try:
        photo = load_face_photo(record_id)
    except ValueError as exc:
        raise AppError("PRESENCE_PHOTO_UNAVAILABLE", str(exc), 502) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    if not photo:
        raise AppError("NOT_FOUND", "未找到对应抓拍照片", 404)
    content, mime = photo
    return Response(content, mimetype=mime)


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


@presence_bp.get("/staging")
def presence_staging_overview():
    _require_staging_admin()
    try:
        return success(staging_import.list_sources())
    except Exception as exc:
        raise _warehouse_error(exc) from exc


@presence_bp.get("/staging/jobs/<job_id>")
def presence_staging_job(job_id: str):
    _require_staging_admin()
    try:
        job = staging_import.get_job(job_id)
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    if not job:
        raise AppError("NOT_FOUND", "未找到导入任务", 404)
    return success(job)


@presence_bp.post("/staging/import")
def presence_staging_import():
    user = _require_staging_admin()
    upload = request.files.get("file")
    if not upload or not upload.filename:
        raise AppError("VALIDATION_ERROR", "请选择要上传的底表文件", 422)
    max_size = int(current_app.config.get("PRESENCE_IMPORT_MAX_SIZE", 120 * 1024 * 1024))
    content = upload.read(max_size + 1)
    if len(content) > max_size:
        raise AppError("VALIDATION_ERROR", f"文件超过 {max_size // (1024 * 1024)}MB 上限", 422)
    source = (request.form.get("source") or "").strip()
    mode = (request.form.get("mode") or "incremental").strip()
    try:
        job = staging_import.start_import_job(
            source=source,
            mode=mode,
            filename=upload.filename,
            content=content,
            actor=user.name or user.username,
            upload_root=str(current_app.config["UPLOAD_ROOT"]),
        )
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
    except RuntimeError as exc:
        raise AppError("CONFLICT", str(exc), 409) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    write_operation(user.id, "import", "presence_staging", None, {"jobId": job["id"], "source": source, "mode": mode})
    db.session.commit()
    return success(job, "底表导入任务已开始", 202)


@presence_bp.post("/staging/compact")
def presence_staging_compact():
    user = _require_staging_admin()
    try:
        job = staging_import.start_compact_job(user.name or user.username)
    except RuntimeError as exc:
        raise AppError("CONFLICT", str(exc), 409) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    write_operation(user.id, "compact", "presence_staging", None, {"jobId": job["id"]})
    db.session.commit()
    return success(job, "重复底表清理任务已开始", 202)


@presence_bp.post("/staging/warehouse")
def presence_staging_warehouse():
    user = _require_staging_admin()
    body = request.get_json(silent=True) or {}
    action = str(body.get("action") or "full").strip()
    date_from = str(body.get("dateFrom") or body.get("from") or "").strip() or None
    date_to = str(body.get("dateTo") or body.get("to") or "").strip() or None
    try:
        job = staging_import.start_warehouse_job(
            action=action,
            actor=user.name or user.username,
            date_from=date_from,
            date_to=date_to,
        )
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
    except RuntimeError as exc:
        raise AppError("CONFLICT", str(exc), 409) from exc
    except Exception as exc:
        raise _warehouse_error(exc) from exc
    write_operation(
        user.id,
        "warehouse_run",
        "presence_staging",
        None,
        {"jobId": job["id"], "action": action, "dateFrom": date_from, "dateTo": date_to},
    )
    db.session.commit()
    return success(job, "轨迹仓更新任务已开始", 202)
