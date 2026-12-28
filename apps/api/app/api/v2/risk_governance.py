from flask import Blueprint, request, send_file

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.services.risk_governance import RiskGovernanceService

risk_governance_bp = Blueprint("risk_governance", __name__)


def payload() -> dict:
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict): raise AppError("VALIDATION_ERROR", "请求内容必须是 JSON 对象", 422)
    return data


@risk_governance_bp.get("/workspace")
@permission_required("risk:governance:read")
def workspace(): return success(RiskGovernanceService(current_user()).workspace())


@risk_governance_bp.post("/taxonomy/validate")
@permission_required("risk:governance:write")
def upsert_taxonomy(): return success(RiskGovernanceService(current_user()).upsert_taxonomy(payload()), "风险类型已保存")


@risk_governance_bp.get("/taxonomy/template")
@permission_required("risk:governance:read")
def taxonomy_template():
    return send_file(
        RiskGovernanceService.taxonomy_template(), as_attachment=True,
        download_name="风险类型导入模板.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@risk_governance_bp.post("/taxonomy/import")
@permission_required("risk:governance:write")
def import_taxonomy():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        raise AppError("VALIDATION_ERROR", "请选择要上传的文件", 422)
    return success(RiskGovernanceService(current_user()).import_workbook(upload.stream, upload.filename), "风险类型导入完成")


@risk_governance_bp.get("/taxonomy/<int:risk_id>/history")
@permission_required("risk:governance:read")
def taxonomy_history(risk_id: int):
    return success(RiskGovernanceService(current_user()).taxonomy_history(risk_id))


@risk_governance_bp.post("/taxonomy/<int:risk_id>/disable")
@permission_required("risk:governance:write")
def disable_taxonomy(risk_id: int): return success(RiskGovernanceService(current_user()).disable_taxonomy(risk_id, payload()), "风险类型已停用")


@risk_governance_bp.post("/taxonomy/<int:risk_id>/rollback")
@permission_required("risk:governance:write")
def rollback_taxonomy(risk_id: int): return success(RiskGovernanceService(current_user()).rollback_taxonomy(risk_id, payload()), "风险类型已回滚")


@risk_governance_bp.post("/configs/<subject>/validate")
@permission_required("risk:governance:write")
def validate_config(subject: str): return success(RiskGovernanceService(current_user()).validate_config(subject, payload()), "风险配置校验通过")


@risk_governance_bp.post("/configs/<subject>/simulate")
@permission_required("risk:governance:write")
def simulate_config(subject: str): return success(RiskGovernanceService(current_user()).simulate_config(subject, payload()), "风险配置试算完成")


@risk_governance_bp.post("/configs/<subject>/publish")
@permission_required("risk:governance:publish")
def publish_config(subject: str): return success(RiskGovernanceService(current_user()).publish_config(subject, payload()), "风险配置发布校验通过")


@risk_governance_bp.post("/assessments/schedule")
@permission_required("risk:governance:execute")
def schedule_assessment(): return success(RiskGovernanceService(current_user()).schedule_assessment(payload()), "评估任务已生成预览")


@risk_governance_bp.post("/assessments/<task_code>/retry")
@permission_required("risk:governance:execute")
def retry_assessment(task_code: str): return success(RiskGovernanceService(current_user()).retry_assessment(task_code), "失败重跑任务已生成预览")


@risk_governance_bp.get("/coverage")
@permission_required("risk:governance:read")
def coverage(): return success(RiskGovernanceService(current_user()).coverage())


@risk_governance_bp.get("/coverage/snapshots")
@permission_required("risk:governance:read")
def list_snapshots():
    limit = request.args.get("limit", 20)
    try:
        limit_value = int(limit)
    except (TypeError, ValueError):
        limit_value = 20
    return success(RiskGovernanceService(current_user()).list_snapshots(limit_value))


@risk_governance_bp.post("/coverage/snapshots")
@permission_required("risk:governance:write")
def create_snapshot():
    return success(RiskGovernanceService(current_user()).create_snapshot(payload()), "覆盖率快照已保存")


@risk_governance_bp.get("/coverage/drilldown")
@permission_required("risk:governance:read")
def drilldown(): return success(RiskGovernanceService(current_user()).drilldown(str(request.args.get("dimension") or ""), str(request.args.get("value") or "")))
