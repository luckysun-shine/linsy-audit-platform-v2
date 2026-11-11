from flask import Blueprint, request

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.services.supervision_workspace import SupervisionWorkspaceService
from app.extensions import db
from app.models import ImportBatch
from app.services.business_workbook_import import (
    commit_supervision_workbook, preflight_business_workbook, rollback_business_workbook,
)


supervision_bp = Blueprint("supervision", __name__)


def payload() -> dict:
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict): raise AppError("VALIDATION_ERROR", "请求内容必须是 JSON 对象", 422)
    return data


@supervision_bp.get("/workspace")
@permission_required("supervision:workspace:read")
def workspace(): return success(SupervisionWorkspaceService(current_user()).build())


@supervision_bp.get("/dashboard/audit")
@permission_required("audit:workspace:read")
def audit_dashboard(): return success(SupervisionWorkspaceService(current_user()).dashboard("audit"))


@supervision_bp.get("/dashboard/inspection")
@permission_required("supervision:workspace:read")
def inspection_dashboard(): return success(SupervisionWorkspaceService(current_user()).dashboard("inspection"))


@supervision_bp.get("/contracts/security")
@permission_required("supervision:workspace:read")
def security(): return success(SupervisionWorkspaceService.security_contract())


@supervision_bp.get("/contracts/import-schema")
@permission_required("supervision:workspace:read")
def import_schema(): return success(SupervisionWorkspaceService.import_schema())


@supervision_bp.post("/imports/preflight")
@permission_required("supervision:workspace:write")
def import_preflight():
    file = request.files.get("file")
    if not file or not file.filename:
        raise AppError("VALIDATION_ERROR", "请选择案件档案表 Excel 文件", 422)
    batch = preflight_business_workbook(file, current_user().id, "supervision")
    return success(batch.to_dict(), "案件档案已上传并完成预检", 201)


def _case_batch(batch_id: str) -> ImportBatch:
    batch = db.session.get(ImportBatch, batch_id)
    if not batch or batch.template_code != "supervision-case-workbook":
        raise AppError("IMPORT_BATCH_NOT_FOUND", "监察案件导入批次不存在", 404)
    return batch


@supervision_bp.post("/imports/<batch_id>/commit")
@permission_required("supervision:workspace:write")
def import_commit(batch_id: str):
    batch = commit_supervision_workbook(_case_batch(batch_id), current_user().id)
    return success(batch.to_dict(), "监察案件已写入数据库")


@supervision_bp.post("/imports/<batch_id>/rollback")
@permission_required("supervision:workspace:write")
def import_rollback(batch_id: str):
    batch = rollback_business_workbook(_case_batch(batch_id), current_user().id)
    return success(batch.to_dict(), "监察案件导入批次已回滚")


@supervision_bp.post("/contracts/cases/validate")
@permission_required("supervision:workspace:write")
def validate_case(): return success(SupervisionWorkspaceService(current_user()).validate_case(payload()), "监察案件已保存")


@supervision_bp.put("/contracts/cases/<case_code>")
@permission_required("supervision:workspace:write")
def update_case(case_code: str): return success(SupervisionWorkspaceService(current_user()).update_case(case_code, payload()), "案件主档已保存")


@supervision_bp.post("/contracts/cases/<case_code>/transition")
@permission_required("supervision:workspace:write")
def transition_case(case_code: str): return success(SupervisionWorkspaceService(current_user()).transition_case(case_code, payload()), "案件状态已更新")


@supervision_bp.post("/contracts/cases/<case_code>/timeline")
@permission_required("supervision:workspace:write")
def case_timeline(case_code: str): return success(SupervisionWorkspaceService(current_user()).add_case_timeline(case_code, payload()), "案件记录校验通过")


@supervision_bp.post("/contracts/cases/<case_code>/objects")
@permission_required("supervision:workspace:write")
def add_case_object(case_code: str): return success(SupervisionWorkspaceService(current_user()).add_case_object(case_code, payload()), "调查对象已保存")


@supervision_bp.post("/contracts/cases/<case_code>/risks")
@permission_required("supervision:workspace:write")
def add_case_risk(case_code: str): return success(SupervisionWorkspaceService(current_user()).add_case_risk(case_code, payload()), "风险整改事项已保存")


@supervision_bp.post("/contracts/cases/<case_code>/risks/<risk_code>/transition")
@permission_required("supervision:workspace:write")
def transition_case_risk(case_code: str, risk_code: str):
    return success(SupervisionWorkspaceService(current_user()).transition_case_risk(case_code, risk_code, payload()), "风险整改状态已更新")


@supervision_bp.post("/contracts/cases/<case_code>/penalties")
@permission_required("supervision:workspace:write")
def add_case_penalty(case_code: str): return success(SupervisionWorkspaceService(current_user()).add_case_penalty(case_code, payload()), "处罚记录已保存")


@supervision_bp.post("/contracts/cases/<case_code>/documents")
@permission_required("supervision:workspace:write")
def add_case_document(case_code: str): return success(SupervisionWorkspaceService(current_user()).add_case_document(case_code, payload()), "案件文档已归档")


@supervision_bp.post("/contracts/cases/<case_code>/documents/upload")
@permission_required("supervision:workspace:write", "supervision:attachment:write")
def upload_case_document(case_code: str):
    file = request.files.get("file")
    if not file or not file.filename:
        raise AppError("VALIDATION_ERROR", "请选择需要归档的案件文件", 422)
    data = {key: value for key, value in request.form.items()}
    return success(SupervisionWorkspaceService(current_user()).upload_case_document(case_code, file, data), "案件文件已上传并归档", 201)


@supervision_bp.post("/contracts/clues/validate")
@permission_required("supervision:workspace:write")
def validate_clue(): return success(SupervisionWorkspaceService(current_user()).validate_clue(payload()), "线索已登记并保存")


@supervision_bp.post("/contracts/clues/<clue_code>/transition")
@permission_required("supervision:workspace:write")
def transition_clue(clue_code: str): return success(SupervisionWorkspaceService(current_user()).transition_clue(clue_code, payload()), "线索办理状态已更新")


@supervision_bp.post("/contracts/visits/validate")
@permission_required("supervision:workspace:write")
def validate_visit(): return success(SupervisionWorkspaceService(current_user()).validate_visit(payload()), "走访记录已保存")
