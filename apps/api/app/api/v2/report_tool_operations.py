from pathlib import Path

from flask import Blueprint, current_app, request, send_file

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import OpsOperationTask
from app.models.system import utcnow
from app.services.report_tool_operations import ReportToolOperationsService

report_tool_operations_bp = Blueprint("report_tool_operations", __name__)


def _task_result_response(code: str, domain: str):
    user = current_user()
    row = db.session.scalar(
        db.select(OpsOperationTask).where(
            OpsOperationTask.code == code,
            OpsOperationTask.domain == domain,
        )
    )
    if not row or row.user_id != user.id:
        raise AppError("NOT_FOUND", "任务不存在", 404)
    if row.status != "completed" or not row.result_storage_key:
        raise AppError("INVALID_STATE", "任务结果尚未就绪", 409)
    if row.retention_until and row.retention_until < utcnow():
        raise AppError("EXPIRED", "任务结果已过保留期", 410)
    root = Path(current_app.config["UPLOAD_ROOT"]).resolve()
    path = (root / row.result_storage_key).resolve()
    if root not in path.parents and path != root:
        raise AppError("NOT_FOUND", "结果文件路径无效", 404)
    if not path.exists():
        raise AppError("NOT_FOUND", "结果文件不存在", 404)
    return send_file(
        path,
        mimetype=row.result_mime_type or "application/octet-stream",
        as_attachment=True,
        download_name=row.result_file_name or path.name,
    )


def payload():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise AppError("VALIDATION_ERROR", "请求内容必须是 JSON 对象", 422)
    return data


@report_tool_operations_bp.get("/reports")
@permission_required("reports:catalog:read")
def report_workspace(): return success(ReportToolOperationsService(current_user()).report_workspace())


@report_tool_operations_bp.put("/reports/<report_id>/subscription")
@permission_required("reports:subscription:write")
def report_subscription(report_id): return success(ReportToolOperationsService(current_user()).report_subscription(report_id, payload()), "报表订阅校验通过")


@report_tool_operations_bp.post("/reports/<report_id>/run")
@permission_required("reports:run:execute")
def run_report(report_id): return success(ReportToolOperationsService(current_user()).run_report(report_id, payload()), "报表查询预览完成")


@report_tool_operations_bp.post("/reports/<report_id>/exports")
@permission_required("reports:run:execute")
def export_report(report_id): return success(ReportToolOperationsService(current_user()).export_report(report_id, payload()), "异步导出任务已登记", 202)


@report_tool_operations_bp.post("/report-tasks/<code>/<action>")
@permission_required("reports:run:manage")
def report_task_action(code, action):
    if action not in {"cancel", "retry"}: raise AppError("VALIDATION_ERROR", "不支持的任务操作", 422)
    return success(ReportToolOperationsService(current_user()).report_task_action(code, action), "报表任务操作校验通过")


@report_tool_operations_bp.get("/report-tasks/<code>/result")
@permission_required("reports:catalog:read")
def report_task_result(code):
    return _task_result_response(code, "report")


@report_tool_operations_bp.get("/tools")
@permission_required("tools:catalog:read")
def tool_workspace(): return success(ReportToolOperationsService(current_user()).tool_workspace())


@report_tool_operations_bp.put("/tools/<tool_id>/subscription")
@permission_required("tools:subscription:write")
def tool_subscription(tool_id): return success(ReportToolOperationsService(current_user()).tool_subscription(tool_id, payload()), "工具订阅校验通过")


@report_tool_operations_bp.post("/tools/<tool_id>/tasks")
@permission_required("tools:run:execute")
def create_tool_task(tool_id):
    import json

    files = None
    if request.content_type and "multipart/form-data" in request.content_type:
        raw = request.form.get("payload") or "{}"
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise AppError("VALIDATION_ERROR", "payload 不是合法 JSON", 422) from exc
        if not isinstance(data, dict):
            raise AppError("VALIDATION_ERROR", "payload 必须是 JSON 对象", 422)
        files = request.files.getlist("files")
    else:
        data = payload()
    return success(
        ReportToolOperationsService(current_user()).create_tool_task(tool_id, data, files=files),
        "工具任务已登记",
        202,
    )


@report_tool_operations_bp.post("/tool-tasks/<code>/<action>")
@permission_required("tools:run:manage")
def tool_task_action(code, action):
    if action not in {"cancel", "retry"}: raise AppError("VALIDATION_ERROR", "不支持的任务操作", 422)
    return success(ReportToolOperationsService(current_user()).tool_task_action(code, action), "工具任务操作校验通过")


@report_tool_operations_bp.get("/tool-tasks/<code>/result")
@permission_required("tools:catalog:read")
def tool_task_result(code):
    return _task_result_response(code, "tool")
