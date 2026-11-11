from __future__ import annotations

from datetime import datetime

from flask import Blueprint, request

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import ModelDependencyStep, ModelProject, ModelProjectRevision, ModelRunRecord, ModelSqlVersion
from app.models.system import utcnow


model_projects_bp = Blueprint("model_projects", __name__)
PROJECT_STATUSES = {"planning", "developing", "trial", "running", "maintenance", "disabled"}
DEPENDENCY_TYPES = {"table", "procedure", "script", "validation", "output"}
RUN_STATUSES = {"queued", "running", "success", "failed", "cancelled"}


def _project(project_id: str) -> ModelProject:
    item = db.session.get(ModelProject, project_id)
    if not item or item.deleted_at:
        raise AppError("NOT_FOUND", "模型项目不存在", 404)
    return item


def _text(data: dict, key: str, current: str = "") -> str:
    return str(data.get(key, current) or "").strip()


def _datetime(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", f"日期时间格式无效：{value}", 422) from exc


def _next_code() -> str:
    prefix = f"MX{utcnow().year}-"
    codes = db.session.scalars(db.select(ModelProject.code).where(ModelProject.code.like(f"{prefix}%"))).all()
    numbers = [int(code.rsplit("-", 1)[-1]) for code in codes if code.rsplit("-", 1)[-1].isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1:03d}"


def _snapshot(item: ModelProject) -> dict:
    data = item.to_dict()
    data.pop("runs", None)
    return data


def _add_revision(item: ModelProject, user_id: str, note: str) -> None:
    number = max((row.revision_no for row in item.revisions), default=0) + 1
    db.session.add(ModelProjectRevision(project=item, revision_no=number, snapshot_json=_snapshot(item),
                                        change_note=note, created_by=user_id))


def _replace_dependencies(item: ModelProject, data: dict) -> None:
    explicit = data.get("dependencies")
    rows: list[dict] = []
    if isinstance(explicit, list):
        rows = [row for row in explicit if isinstance(row, dict)]
    elif "sourceTables" in data or "procedure" in data:
        tables = [value.strip() for value in str(data.get("sourceTables") or "").splitlines() if value.strip()]
        procedures = [value.strip() for value in str(data.get("procedure") or "").splitlines() if value.strip()]
        rows = ([{"type": "table", "objectName": value} for value in tables]
                + [{"type": "procedure", "objectName": value} for value in procedures])
    else:
        return
    if item.dependencies:
        item.dependencies.clear()
        db.session.flush()
    for index, row in enumerate(rows, 1):
        dependency_type = str(row.get("type") or "table")
        object_name = str(row.get("objectName") or "").strip()
        if dependency_type not in DEPENDENCY_TYPES or not object_name:
            raise AppError("VALIDATION_ERROR", "依赖项类型或对象名称无效", 422)
        item.dependencies.append(ModelDependencyStep(
            sequence_no=index, dependency_type=dependency_type, object_name=object_name,
            description=str(row.get("description") or ""), required=bool(row.get("required", True)),
        ))


def _add_sql_version(item: ModelProject, sql_code: str, user_id: str, note: str) -> None:
    current = item.latest_sql
    if current and current.sql_code == sql_code:
        return
    version_no = max((row.version_no for row in item.sql_versions), default=0) + 1
    item.sql_versions.append(ModelSqlVersion(version_no=version_no, sql_code=sql_code,
                                              change_note=note, created_by=user_id))


def _apply(item: ModelProject, data: dict, user_id: str) -> None:
    scalar_fields = {
        "name": "name", "projectType": "project_type", "businessDomain": "business_domain",
        "owner": "owner", "version": "semantic_version", "description": "description",
        "runCycle": "run_cycle", "cron": "cron_expression", "scheduleWindow": "schedule_window",
        "alertOwners": "alert_owners", "healthNote": "health_note", "modelLogic": "model_logic",
        "inputScope": "input_scope", "outputDescription": "output_description",
        "updateOrder": "update_order", "validationRule": "validation_rule",
        "outputLocation": "output_location", "maintenanceNote": "maintenance_note",
    }
    for key, field in scalar_fields.items():
        if key in data:
            setattr(item, field, _text(data, key))
    if "status" in data:
        status = _text(data, "status")
        if status not in PROJECT_STATUSES:
            raise AppError("VALIDATION_ERROR", "项目状态无效", 422)
        item.status = status
    for key, field in {"scheduleEnabled": "schedule_enabled", "retryEnabled": "retry_enabled"}.items():
        if key in data:
            setattr(item, field, bool(data[key]))
    for key, field, minimum, maximum in (
        ("retryCount", "retry_count", 0, 10), ("timeoutMinutes", "timeout_minutes", 1, 1440),
    ):
        if key in data:
            value = int(data[key])
            if not minimum <= value <= maximum:
                raise AppError("VALIDATION_ERROR", f"{key} 超出允许范围", 422)
            setattr(item, field, value)
    if "lastRunDate" in data:
        item.last_run_at = _datetime(data["lastRunDate"])
    if "nextRunDate" in data:
        item.next_run_at = _datetime(data["nextRunDate"])
    if "rules" in data:
        item.rules_json = [str(value).strip() for value in (data.get("rules") or []) if str(value).strip()]
    if "parameters" in data:
        item.parameters_json = data.get("parameters") or []
    _replace_dependencies(item, data)
    if "sqlCode" in data:
        _add_sql_version(item, str(data.get("sqlCode") or ""), user_id, _text(data, "changeNote", "更新 SQL"))
    item.updated_by = user_id


@model_projects_bp.get("")
@permission_required("models:project:read")
def list_projects():
    statement = db.select(ModelProject).where(ModelProject.deleted_at.is_(None))
    status = request.args.get("status")
    keyword = (request.args.get("keyword") or "").strip()
    if status:
        statement = statement.where(ModelProject.status == status)
    if keyword:
        term = f"%{keyword}%"
        statement = statement.where(db.or_(ModelProject.code.like(term), ModelProject.name.like(term),
                                           ModelProject.owner.like(term), ModelProject.business_domain.like(term)))
    items = db.session.scalars(statement.order_by(ModelProject.updated_at.desc())).unique().all()
    return success([item.to_dict() for item in items])


@model_projects_bp.post("")
@permission_required("models:project:write")
def create_project():
    user = current_user()
    data = request.get_json(silent=True) or {}
    name, owner = _text(data, "name"), _text(data, "owner")
    if not name or not owner:
        raise AppError("VALIDATION_ERROR", "项目名称和负责人不能为空", 422)
    code = _text(data, "code") or _next_code()
    if db.session.scalar(db.select(ModelProject).where(ModelProject.code == code)):
        raise AppError("DUPLICATE_CODE", "项目编号已存在", 409)
    item = ModelProject(code=code, name=name, owner=owner, created_by=user.id, updated_by=user.id)
    db.session.add(item)
    _apply(item, data, user.id)
    if not item.latest_sql:
        _add_sql_version(item, "-- 请在此维护模型 SQL\nSELECT 1;", user.id, "创建初始 SQL")
    db.session.flush()
    _add_revision(item, user.id, "创建模型项目")
    write_operation(user.id, "create", "model_project", item.id, {"code": item.code})
    db.session.commit()
    return success(item.to_dict(), "模型项目已创建", 201)


@model_projects_bp.get("/<project_id>")
@permission_required("models:project:read")
def get_project(project_id: str):
    return success(_project(project_id).to_dict())


@model_projects_bp.put("/<project_id>")
@permission_required("models:project:write")
def update_project(project_id: str):
    user, item = current_user(), _project(project_id)
    data = request.get_json(silent=True) or {}
    if int(data.get("lockVersion") or 0) != item.version:
        raise AppError("VERSION_CONFLICT", "项目已被其他人更新，请刷新后重试", 409)
    _apply(item, data, user.id)
    item.version += 1
    db.session.flush()
    _add_revision(item, user.id, _text(data, "changeNote", "更新项目配置"))
    write_operation(user.id, "update", "model_project", item.id, {"version": item.version})
    db.session.commit()
    return success(item.to_dict(), "模型项目已保存")


@model_projects_bp.delete("/<project_id>")
@permission_required("models:project:write")
def delete_project(project_id: str):
    user, item = current_user(), _project(project_id)
    item.deleted_at, item.updated_by = utcnow(), user.id
    write_operation(user.id, "delete", "model_project", item.id)
    db.session.commit()
    return success(None, "模型项目已归档")


@model_projects_bp.get("/<project_id>/sql-versions")
@permission_required("models:sql:read")
def list_sql_versions(project_id: str):
    item = _project(project_id)
    return success([row.to_dict() for row in sorted(item.sql_versions, key=lambda row: row.version_no, reverse=True)])


@model_projects_bp.get("/<project_id>/revisions")
@permission_required("models:project:read")
def list_revisions(project_id: str):
    item = _project(project_id)
    return success([row.to_dict() for row in sorted(item.revisions, key=lambda row: row.revision_no, reverse=True)])


@model_projects_bp.post("/<project_id>/runs")
@permission_required("models:run:execute")
def create_run(project_id: str):
    user, item = current_user(), _project(project_id)
    data = request.get_json(silent=True) or {}
    now = utcnow()
    row = ModelRunRecord(
        project=item, run_code=f"RUN-{now:%Y%m%d%H%M%S}-{item.code[-3:]}",
        sql_version_id=item.latest_sql.id if item.latest_sql else None, started_at=now,
        trigger_type=_text(data, "trigger", "手动执行"), status="queued",
        operator_name=user.name, message="执行请求已登记，等待任务执行器处理",
    )
    db.session.add(row)
    write_operation(user.id, "execute", "model_project", item.id, {"runCode": row.run_code})
    db.session.commit()
    return success(row.to_dict(), "执行请求已登记", 202)


@model_projects_bp.put("/<project_id>/runs/<run_id>")
@permission_required("models:run:manage")
def update_run(project_id: str, run_id: str):
    user, item = current_user(), _project(project_id)
    row = db.session.get(ModelRunRecord, run_id)
    if not row or row.project_id != item.id:
        raise AppError("NOT_FOUND", "运行记录不存在", 404)
    data = request.get_json(silent=True) or {}
    status = _text(data, "status", row.status)
    if status not in RUN_STATUSES:
        raise AppError("VALIDATION_ERROR", "运行状态无效", 422)
    row.status = status
    row.duration_seconds = max(0, int(data.get("durationSeconds", row.duration_seconds)))
    row.processed_rows = max(0, int(data.get("rows", row.processed_rows)))
    row.message, row.log_text = _text(data, "message", row.message), str(data.get("log", row.log_text) or "")
    if status in {"success", "failed", "cancelled"}:
        row.finished_at = _datetime(data.get("finishedAt")) or utcnow()
    if status == "success":
        item.last_run_at, item.health_note = row.finished_at, "运行正常"
    write_operation(user.id, "update_run", "model_project", item.id, {"runCode": row.run_code, "status": status})
    db.session.commit()
    return success(row.to_dict(), "运行记录已更新")
