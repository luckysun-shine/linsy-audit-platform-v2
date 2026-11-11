from __future__ import annotations

import re

from flask import Blueprint, request

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import PositionRiskDimension, PositionRiskRule, PositionRiskVersion
from app.models.system import utcnow
from app.services.position_risk import (
    DEFAULT_DIMENSIONS, DEFAULT_RULES, evaluate_records, validate_version_config,
)


position_risk_bp = Blueprint("position_risk", __name__)
VERSION_PATTERN = re.compile(r"^[A-Za-z0-9._-]{2,50}$")


def _version_or_404(version_id: str) -> PositionRiskVersion:
    version = db.session.get(PositionRiskVersion, version_id)
    if not version:
        raise AppError("POSITION_VERSION_NOT_FOUND", "岗位风险配置版本不存在", 404)
    return version


def _require_draft(version: PositionRiskVersion) -> None:
    if version.status != "draft":
        raise AppError("POSITION_VERSION_IMMUTABLE", "已发布或归档版本不可修改，请复制为新草稿", 409)


def _check_version_code(code: str) -> str:
    value = str(code or "").strip()
    if not VERSION_PATTERN.fullmatch(value):
        raise AppError("VALIDATION_ERROR", "版本编码仅允许字母、数字、点、横线和下划线，长度 2 至 50", 422)
    if db.session.scalar(db.select(PositionRiskVersion.id).where(PositionRiskVersion.version_code == value)):
        raise AppError("POSITION_VERSION_EXISTS", "岗位风险版本编码已存在", 409)
    return value


def _copy_config(source: PositionRiskVersion | None, target: PositionRiskVersion) -> None:
    if source:
        target.dimensions = [PositionRiskDimension(
            code=item.code, name=item.name, category=item.category, description=item.description,
            sort_order=item.sort_order, enabled=item.enabled,
        ) for item in source.dimensions]
        target.rules = [PositionRiskRule(
            code=item.code, name=item.name, description=item.description,
            dimension_codes=list(item.dimension_codes or []), high_count=item.high_count,
            high_medium_count=item.high_medium_count, medium_count=item.medium_count,
            medium_medium_count=item.medium_medium_count, sort_order=item.sort_order, enabled=item.enabled,
        ) for item in source.rules]
        return
    target.dimensions = [PositionRiskDimension(
        code=code, name=name, category=category, sort_order=index,
    ) for index, (code, name, category) in enumerate(DEFAULT_DIMENSIONS, 1)]
    target.rules = [PositionRiskRule(
        code=code, name=name, dimension_codes=dimensions, high_count=high,
        high_medium_count=high_medium, medium_count=medium,
        medium_medium_count=medium_medium, sort_order=index,
    ) for index, (code, name, dimensions, high, high_medium, medium, medium_medium)
        in enumerate(DEFAULT_RULES, 1)]


@position_risk_bp.get("/versions")
@permission_required("system:position-risk:read")
def list_versions():
    status = request.args.get("status", "").strip()
    statement = db.select(PositionRiskVersion).order_by(PositionRiskVersion.created_at.desc())
    if status:
        statement = statement.where(PositionRiskVersion.status == status)
    return success([item.to_dict() for item in db.session.scalars(statement).all()])


@position_risk_bp.get("/versions/current")
@permission_required("system:position-risk:read")
def current_version():
    version = db.session.scalar(db.select(PositionRiskVersion).where(
        PositionRiskVersion.status == "published"
    ).order_by(PositionRiskVersion.published_at.desc()))
    return success(version.to_dict(include_config=True) if version else None)


@position_risk_bp.post("/versions")
@permission_required("system:position-risk:write")
def create_version():
    data = request.get_json(silent=True) or {}
    version_code = _check_version_code(data.get("versionCode"))
    name = str(data.get("name", "")).strip()
    if not name:
        raise AppError("VALIDATION_ERROR", "版本名称必填", 422)
    source = None
    if data.get("sourceVersionId"):
        source = _version_or_404(str(data["sourceVersionId"]))
    actor = current_user()
    version = PositionRiskVersion(
        version_code=version_code, name=name, description=data.get("description"),
        status="draft", source_version_id=source.id if source else None, created_by=actor.id,
    )
    _copy_config(source, version)
    db.session.add(version)
    db.session.flush()
    write_operation(actor.id, "create", "position_risk_version", version.id,
                    {"versionCode": version_code, "sourceVersionId": version.source_version_id})
    db.session.commit()
    return success(version.to_dict(include_config=True), "岗位风险配置草稿已创建", 201)


@position_risk_bp.get("/versions/<version_id>")
@permission_required("system:position-risk:read")
def version_detail(version_id: str):
    return success(_version_or_404(version_id).to_dict(include_config=True))


def _dimension_values(data: dict, index: int) -> dict:
    code = str(data.get("code", "")).strip()
    name = str(data.get("name", "")).strip()
    category = str(data.get("category", "")).strip()
    if not code or not name or not category:
        raise AppError("VALIDATION_ERROR", "指标编码、名称和分类必填", 422)
    return {
        "code": code, "name": name, "category": category, "description": data.get("description"),
        "sort_order": int(data.get("sortOrder", index)), "enabled": bool(data.get("enabled", True)),
    }


def _rule_values(data: dict, index: int) -> dict:
    code = str(data.get("code", "")).strip()
    name = str(data.get("name", "")).strip()
    dimensions = data.get("dimensionCodes") or []
    high = data.get("highRiskThreshold") or {}
    medium = data.get("mediumRiskThreshold") or {}
    if not code or not name or not isinstance(dimensions, list):
        raise AppError("VALIDATION_ERROR", "规则编码、名称和指标列表格式无效", 422)
    try:
        return {
            "code": code, "name": name, "description": data.get("description"),
            "dimension_codes": [str(item).strip() for item in dimensions if str(item).strip()],
            "high_count": int(high.get("count")), "high_medium_count": int(high.get("mediumCount")),
            "medium_count": int(medium.get("count")),
            "medium_medium_count": int(medium.get("mediumCount")),
            "sort_order": int(data.get("sortOrder", index)), "enabled": bool(data.get("enabled", True)),
        }
    except (TypeError, ValueError) as exc:
        raise AppError("VALIDATION_ERROR", f"规则 {code or name} 的阈值必须为整数", 422) from exc


@position_risk_bp.put("/versions/<version_id>/config")
@permission_required("system:position-risk:write")
def replace_config(version_id: str):
    version = _version_or_404(version_id)
    _require_draft(version)
    data = request.get_json(silent=True) or {}
    dimensions = data.get("dimensions")
    rules = data.get("rules")
    if not isinstance(dimensions, list) or not isinstance(rules, list):
        raise AppError("VALIDATION_ERROR", "指标和规则必须使用数组格式", 422)
    dimension_values = [_dimension_values(item, index) for index, item in enumerate(dimensions, 1)]
    rule_values = [_rule_values(item, index) for index, item in enumerate(rules, 1)]
    dimension_codes = [item["code"] for item in dimension_values]
    rule_codes = [item["code"] for item in rule_values]
    if len(dimension_codes) != len(set(dimension_codes)) or len(rule_codes) != len(set(rule_codes)):
        raise AppError("VALIDATION_ERROR", "指标编码和规则编码在版本内不能重复", 422)
    for item in [*version.rules, *version.dimensions]:
        db.session.delete(item)
    db.session.flush()
    version.dimensions = [PositionRiskDimension(**item) for item in dimension_values]
    version.rules = [PositionRiskRule(**item) for item in rule_values]
    if "name" in data:
        version.name = str(data["name"]).strip() or version.name
    if "description" in data:
        version.description = data["description"]
    db.session.flush()
    validation = validate_version_config(version)
    actor = current_user()
    write_operation(actor.id, "replace", "position_risk_config", version.id,
                    {"dimensionCount": len(dimensions), "ruleCount": len(rules), "valid": validation["valid"]})
    db.session.commit()
    return success({**version.to_dict(include_config=True), "validation": validation}, "岗位风险草稿已保存")


@position_risk_bp.post("/versions/<version_id>/validate")
@permission_required("system:position-risk:read")
def validate_version(version_id: str):
    return success(validate_version_config(_version_or_404(version_id)))


@position_risk_bp.post("/versions/<version_id>/trial")
@permission_required("system:position-risk:read")
def trial_version(version_id: str):
    data = request.get_json(silent=True) or {}
    return success(evaluate_records(_version_or_404(version_id), data.get("records")), "岗位风险试算完成")


@position_risk_bp.post("/versions/<version_id>/publish")
@permission_required("system:position-risk:publish")
def publish_version(version_id: str):
    version = _version_or_404(version_id)
    _require_draft(version)
    validation = validate_version_config(version)
    if not validation["valid"]:
        raise AppError("POSITION_CONFIG_INVALID", "配置校验未通过，不能发布", 422, validation["errors"])
    data = request.get_json(silent=True) or {}
    note = str(data.get("publishNote", "")).strip()
    if not note:
        raise AppError("VALIDATION_ERROR", "发布说明必填", 422)
    actor = current_user()
    published = db.session.scalars(db.select(PositionRiskVersion).where(
        PositionRiskVersion.status == "published", PositionRiskVersion.id != version.id
    )).all()
    for item in published:
        item.status = "archived"
    version.status = "published"
    version.published_by = actor.id
    version.published_at = utcnow()
    version.publish_note = note[:500]
    write_operation(actor.id, "publish", "position_risk_version", version.id,
                    {"versionCode": version.version_code, "archivedVersions": [item.id for item in published]})
    db.session.commit()
    return success(version.to_dict(include_config=True), "岗位风险配置已发布")


@position_risk_bp.post("/versions/<version_id>/clone")
@permission_required("system:position-risk:write")
def clone_version(version_id: str):
    source = _version_or_404(version_id)
    data = request.get_json(silent=True) or {}
    version_code = _check_version_code(data.get("versionCode"))
    name = str(data.get("name", f"{source.name}副本")).strip()
    actor = current_user()
    target = PositionRiskVersion(
        version_code=version_code, name=name, description=data.get("description", source.description),
        status="draft", source_version_id=source.id, created_by=actor.id,
    )
    _copy_config(source, target)
    db.session.add(target)
    db.session.flush()
    write_operation(actor.id, "clone", "position_risk_version", target.id,
                    {"sourceVersionId": source.id, "versionCode": version_code})
    db.session.commit()
    return success(target.to_dict(include_config=True), "历史版本已复制为新草稿", 201)
