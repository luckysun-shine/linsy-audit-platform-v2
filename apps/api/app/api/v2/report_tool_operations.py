from flask import Blueprint, request

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.services.report_tool_operations import ReportToolOperationsService

report_tool_operations_bp = Blueprint("report_tool_operations", __name__)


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
def export_report(report_id): return success(ReportToolOperationsService(current_user()).export_report(report_id, payload()), "异步导出任务校验通过")


@report_tool_operations_bp.post("/report-tasks/<code>/<action>")
@permission_required("reports:run:manage")
def report_task_action(code, action):
    if action not in {"cancel", "retry"}: raise AppError("VALIDATION_ERROR", "不支持的任务操作", 422)
    return success(ReportToolOperationsService(current_user()).report_task_action(code, action), "报表任务操作校验通过")


@report_tool_operations_bp.get("/tools")
@permission_required("tools:catalog:read")
def tool_workspace(): return success(ReportToolOperationsService(current_user()).tool_workspace())


@report_tool_operations_bp.put("/tools/<tool_id>/subscription")
@permission_required("tools:subscription:write")
def tool_subscription(tool_id): return success(ReportToolOperationsService(current_user()).tool_subscription(tool_id, payload()), "工具订阅校验通过")


@report_tool_operations_bp.post("/tools/<tool_id>/tasks")
@permission_required("tools:run:execute")
def create_tool_task(tool_id): return success(ReportToolOperationsService(current_user()).create_tool_task(tool_id, payload()), "工具任务校验通过")


@report_tool_operations_bp.post("/tool-tasks/<code>/<action>")
@permission_required("tools:run:manage")
def tool_task_action(code, action):
    if action not in {"cancel", "retry"}: raise AppError("VALIDATION_ERROR", "不支持的任务操作", 422)
    return success(ReportToolOperationsService(current_user()).tool_task_action(code, action), "工具任务操作校验通过")
