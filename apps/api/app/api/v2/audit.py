from flask import Blueprint, request, send_file

from app.common.response import success
from app.common.security import current_user, permission_required
from app.services.audit_workspace import AuditWorkspaceService
from app.services.audit_workbook_import import preflight_audit_workbook
from app.extensions import db
from app.models import ImportBatch
from app.services.business_workbook_import import (
    build_audit_workbook_template, commit_audit_workbook, preflight_business_workbook,
    rollback_business_workbook,
)


audit_bp = Blueprint("audit", __name__)


@audit_bp.get("/workspace")
@permission_required("audit:workspace:read")
def workspace():
    return success(AuditWorkspaceService(current_user()).build())


def _payload() -> dict:
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        from app.common.errors import AppError
        raise AppError("VALIDATION_ERROR", "请求内容必须是 JSON 对象", 422)
    return data


@audit_bp.post("/contracts/projects/validate")
@permission_required("audit:workspace:write")
def validate_project():
    return success(AuditWorkspaceService(current_user()).validate_project(_payload()), "审计项目已保存")


@audit_bp.post("/contracts/projects/<project_code>/update")
@permission_required("audit:workspace:write")
def update_project(project_code: str):
    return success(AuditWorkspaceService(current_user()).update_project(project_code, _payload()), "审计项目主档已保存")


@audit_bp.post("/contracts/projects/<project_code>/transition")
@permission_required("audit:workspace:write")
def transition_project(project_code: str):
    return success(AuditWorkspaceService(current_user()).transition_project(project_code, _payload()), "审计项目状态已更新")


@audit_bp.post("/contracts/issues/quick")
@permission_required("audit:workspace:write")
def quick_issue():
    return success(AuditWorkspaceService(current_user()).quick_issue(_payload()), "审计问题已登记")


@audit_bp.post("/contracts/rectifications/progress")
@permission_required("audit:workspace:write")
def add_progress():
    return success(AuditWorkspaceService(current_user()).add_progress(_payload()), "整改进度已保存")


@audit_bp.post("/contracts/projects/<project_code>/closure-check")
@permission_required("audit:workspace:read")
def closure_check(project_code: str):
    return success(AuditWorkspaceService(current_user()).closure_check(project_code))


@audit_bp.post("/contracts/issues/<issue_code>/confirm")
@permission_required("audit:workspace:write")
def confirm_issue(issue_code: str):
    return success(AuditWorkspaceService(current_user()).confirm_issue(issue_code, _payload()), "问题信息已确认")


@audit_bp.post("/contracts/issues/<issue_code>/update")
@permission_required("audit:workspace:write")
def update_issue(issue_code: str):
    return success(AuditWorkspaceService(current_user()).update_issue(issue_code, _payload()), "问题内容已保存")


@audit_bp.post("/contracts/issues/<issue_code>/transition")
@permission_required("audit:workspace:write")
def transition_issue(issue_code: str):
    return success(AuditWorkspaceService(current_user()).transition_issue(issue_code, _payload()), "审计问题状态已更新")


@audit_bp.post("/contracts/issues/<issue_code>/rectification")
@permission_required("audit:workspace:write")
def issue_to_rectification(issue_code: str):
    return success(AuditWorkspaceService(current_user()).issue_to_rectification(issue_code, _payload()), "整改任务已创建")


@audit_bp.post("/contracts/rectifications/validate")
@permission_required("audit:workspace:write")
def create_rectification():
    return success(AuditWorkspaceService(current_user()).create_rectification(_payload()), "整改任务已创建")


@audit_bp.post("/contracts/rectifications/<task_code>/update")
@permission_required("audit:workspace:write")
def update_rectification(task_code: str):
    return success(AuditWorkspaceService(current_user()).update_rectification(task_code, _payload()), "整改任务已更新")


@audit_bp.post("/contracts/rectifications/<task_code>/transition")
@permission_required("audit:workspace:write")
def transition_rectification(task_code: str):
    return success(AuditWorkspaceService(current_user()).transition_rectification(task_code, _payload()), "整改状态已更新")


@audit_bp.get("/contracts/import-schema")
@permission_required("audit:workspace:read")
def import_schema():
    return success(AuditWorkspaceService.import_schema())


@audit_bp.post("/contracts/import-preflight")
@permission_required("audit:workspace:write")
def import_preflight():
    file = request.files.get("file")
    if not file or not file.filename:
        from app.common.errors import AppError
        raise AppError("VALIDATION_ERROR", "请选择审计台账 Excel 文件", 422)
    return success(preflight_audit_workbook(file), "审计台账预检完成")


@audit_bp.get("/imports/template")
@permission_required("audit:workspace:read")
def download_audit_workbook_template():
    buffer, download_name = build_audit_workbook_template()
    return send_file(
        buffer, as_attachment=True, download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@audit_bp.post("/imports/preflight")
@permission_required("audit:workspace:write")
def persistent_import_preflight():
    file = request.files.get("file")
    if not file or not file.filename:
        from app.common.errors import AppError
        raise AppError("VALIDATION_ERROR", "请选择审计项目管理系统 Excel 文件", 422)
    batch = preflight_business_workbook(file, current_user().id, "audit")
    return success(batch.to_dict(), "审计工作簿已上传并完成预检", 201)


def _audit_batch(batch_id: str) -> ImportBatch:
    from app.common.errors import AppError
    batch = db.session.get(ImportBatch, batch_id)
    if not batch or batch.template_code != "audit-workbook":
        raise AppError("IMPORT_BATCH_NOT_FOUND", "审计导入批次不存在", 404)
    return batch


@audit_bp.post("/imports/<batch_id>/commit")
@permission_required("audit:workspace:write")
def persistent_import_commit(batch_id: str):
    batch = commit_audit_workbook(_audit_batch(batch_id), current_user().id)
    return success(batch.to_dict(), "项目、问题和整改任务已写入数据库")


@audit_bp.post("/imports/<batch_id>/rollback")
@permission_required("audit:workspace:write")
def persistent_import_rollback(batch_id: str):
    batch = rollback_business_workbook(_audit_batch(batch_id), current_user().id)
    return success(batch.to_dict(), "审计导入批次已回滚")


@audit_bp.post("/contracts/import-confirm")
@permission_required("audit:workspace:write")
def import_confirm():
    return success(AuditWorkspaceService(current_user()).confirm_import_plan(_payload()), "迁移确认单已生成")


@audit_bp.post("/contracts/rectifications/batch-transition")
@permission_required("audit:workspace:write")
def batch_transition_rectifications():
    return success(AuditWorkspaceService(current_user()).batch_transition_rectifications(_payload()), "批量流转校验完成")


@audit_bp.post("/contracts/recoveries/validate")
@permission_required("audit:workspace:write")
def validate_recovery():
    return success(AuditWorkspaceService(current_user()).validate_recovery(_payload()), "挽损成果已保存")


@audit_bp.post("/contracts/recoveries/<recovery_code>/transition")
@permission_required("audit:workspace:write")
def transition_recovery(recovery_code: str):
    return success(AuditWorkspaceService(current_user()).transition_recovery(recovery_code, _payload()), "挽损成果状态已更新")


@audit_bp.post("/contracts/attachments/preview")
@permission_required("audit:workspace:write")
def preview_attachment():
    file = request.files.get("file")
    if not file or not file.filename:
        from app.common.errors import AppError
        raise AppError("VALIDATION_ERROR", "请选择附件", 422)
    data = {key: value for key, value in request.form.items()}
    return success(AuditWorkspaceService(current_user()).preview_attachment(file, data), "附件版本已保存")
