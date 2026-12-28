from flask import Blueprint, request

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.services.position_skills import PositionSkillService

position_skills_bp = Blueprint("position_skills", __name__)


def payload():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        raise AppError("VALIDATION_ERROR", "请求内容必须是 JSON 对象", 422)
    return data


@position_skills_bp.get("")
@permission_required("knowledge:document:read")
def workspace():
    return success(
        PositionSkillService(current_user()).workspace(
            str(request.args.get("query") or ""),
            str(request.args.get("category") or ""),
            str(request.args.get("profileKey") or ""),
        )
    )


@position_skills_bp.get("/applications")
@permission_required("knowledge:document:read")
def applications():
    mine_only = str(request.args.get("mine") or "") in {"1", "true"}
    return success(PositionSkillService(current_user()).list_applications(mine_only=mine_only))


@position_skills_bp.post("/applications")
@permission_required("knowledge:document:read")
def apply_skill():
    return success(PositionSkillService(current_user()).apply(payload()), "技能申请已提交")


@position_skills_bp.post("/applications/<application_id>/review")
@permission_required("knowledge:document:publish")
def review_application(application_id):
    return success(PositionSkillService(current_user()).review_application(application_id, payload()), "技能申请已审核")


@position_skills_bp.get("/requirements")
@permission_required("knowledge:document:read")
def requirements():
    mine_only = str(request.args.get("mine") or "") in {"1", "true"}
    return success(PositionSkillService(current_user()).list_requirements(mine_only=mine_only))


@position_skills_bp.post("/requirements")
@permission_required("knowledge:document:read")
def submit_requirement():
    return success(PositionSkillService(current_user()).submit_requirement(payload()), "技能需求已提交")


@position_skills_bp.post("/requirements/<requirement_id>/review")
@permission_required("knowledge:document:publish")
def review_requirement(requirement_id):
    return success(PositionSkillService(current_user()).review_requirement(requirement_id, payload()), "技能需求已处理")


@position_skills_bp.get("/<skill_key>")
@permission_required("knowledge:document:read")
def skill_detail(skill_key):
    if skill_key in {"applications", "requirements"}:
        raise AppError("SKILL_NOT_FOUND", "岗位技能不存在", 404)
    return success(PositionSkillService(current_user()).skill_detail(skill_key))
