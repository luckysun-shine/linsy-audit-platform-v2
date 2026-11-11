from flask import Blueprint, request

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.services.release_readiness import ReleaseReadinessService
from app.services.cutover_readiness import CutoverReadinessService

release_bp = Blueprint("release", __name__)


def payload():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise AppError("VALIDATION_ERROR", "请求内容必须是 JSON 对象", 422)
    return data


@release_bp.get("/readiness")
@permission_required("release:read")
def readiness(): return success(ReleaseReadinessService(current_user()).workspace())


@release_bp.post("/migration-rehearsal")
@permission_required("release:execute")
def migration_rehearsal(): return success(ReleaseReadinessService(current_user()).migration_rehearsal(payload()), "迁移对账演练完成")


@release_bp.post("/rollback-rehearsal")
@permission_required("release:execute")
def rollback_rehearsal(): return success(ReleaseReadinessService(current_user()).rollback_rehearsal(payload()), "回滚演练校验完成")


@release_bp.post("/gate-evaluation")
@permission_required("release:approve")
def gate_evaluation(): return success(ReleaseReadinessService(current_user()).evaluate_gate(payload()), "上线门禁评估完成")


@release_bp.get("/cutover")
@permission_required("release:read")
def cutover(): return success(CutoverReadinessService(current_user()).workspace())


@release_bp.post("/uat/<case_code>/result")
@permission_required("release:execute")
def uat_result(case_code): return success(CutoverReadinessService(current_user()).record_uat(case_code, payload()), "UAT 结果校验通过")


@release_bp.post("/production-preflight")
@permission_required("release:execute")
def production_preflight(): return success(CutoverReadinessService(current_user()).production_preflight(payload()), "生产参数预检完成")


@release_bp.post("/initialization-preview")
@permission_required("release:execute")
def initialization_preview(): return success(CutoverReadinessService(current_user()).initialization_preview(payload()), "初始化预演完成")


@release_bp.post("/rollout-preview")
@permission_required("release:execute")
def rollout_preview(): return success(CutoverReadinessService(current_user()).rollout_preview(payload()), "灰度计划校验通过")


@release_bp.post("/legacy-mode-preview")
@permission_required("release:approve")
def legacy_mode_preview(): return success(CutoverReadinessService(current_user()).legacy_mode_preview(payload()), "旧入口切换预演完成")


@release_bp.post("/sign-offs/<role>")
@permission_required("release:approve")
def sign_off(role): return success(CutoverReadinessService(current_user()).sign_off(role, payload()), "签署结论校验通过")


@release_bp.post("/cutover-evaluation")
@permission_required("release:approve")
def cutover_evaluation(): return success(CutoverReadinessService(current_user()).cutover_evaluation(payload()), "正式切换门禁评估完成")
