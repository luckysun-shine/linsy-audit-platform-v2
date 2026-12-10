from __future__ import annotations

from datetime import date, datetime, timedelta

from flask import Blueprint, request, send_file

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import DataRequirement, DataRequirementDelivery, DataRequirementRevision
from app.models.system import utcnow
from app.services.data_requirement_excel import build_data_requirement_template, import_data_requirements


data_requirements_bp = Blueprint("data_requirements", __name__)
STATUSES = {"pending", "processing", "acceptance", "completed", "cancelled"}
PRIORITIES = {"low", "normal", "high", "urgent"}
DELIVERY_STATUSES = {"pending", "in_progress", "completed", "blocked"}
DELIVERY_TYPES = {"analysis", "sql", "sample", "final", "acceptance"}
TRANSITIONS = {
    "pending": {"processing", "cancelled"}, "processing": {"acceptance", "cancelled"},
    "acceptance": {"processing", "completed", "cancelled"}, "completed": set(),
    "cancelled": {"pending"},
}


def _item(item_id: str) -> DataRequirement:
    item = db.session.get(DataRequirement, item_id)
    if not item or item.deleted_at:
        raise AppError("NOT_FOUND", "数据需求不存在", 404)
    return item


def _date(value, field: str, required: bool = False):
    if not value:
        if required:
            raise AppError("VALIDATION_ERROR", f"{field}不能为空", 422)
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", f"{field}格式无效", 422) from exc


def _next_code() -> str:
    prefix = f"DR{utcnow().year}-"
    codes = db.session.scalars(db.select(DataRequirement.code).where(DataRequirement.code.like(f"{prefix}%"))).all()
    numbers = [int(code.rsplit("-", 1)[-1]) for code in codes if code.rsplit("-", 1)[-1].isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1:03d}"


def _snapshot(item: DataRequirement) -> dict:
    return item.to_dict()


def _revision(item: DataRequirement, user_id: str, action: str, note: str) -> None:
    number = max((row.revision_no for row in item.revisions), default=0) + 1
    db.session.add(DataRequirementRevision(requirement=item, revision_no=number, action=action,
                                           snapshot_json=_snapshot(item), change_note=note, created_by=user_id))


def _sql_delivery(item: DataRequirement, sql_code: str, user_id: str, note: str) -> None:
    if sql_code == item.current_sql:
        return
    sql_version = max((row.sql_version for row in item.deliveries), default=0) + 1
    sequence = max((row.sequence_no for row in item.deliveries), default=0) + 1
    item.current_sql = sql_code
    if sql_code:
        item.deliveries.append(DataRequirementDelivery(
            sequence_no=sequence, delivery_type="sql", title=f"逻辑 SQL V{sql_version}", status="completed",
            completed_at=utcnow(), sql_version=sql_version, sql_code=sql_code, result_note=note, created_by=user_id,
        ))


def _apply(item: DataRequirement, data: dict, user_id: str, creating: bool = False) -> None:
    for key, field in {
        "title": "title", "description": "description", "dataScope": "data_scope",
        "requester": "requester", "department": "department", "assignee": "assignee",
        "deliveryResult": "delivery_result", "acceptanceNote": "acceptance_note",
        "blockReason": "block_reason",
    }.items():
        if key in data:
            setattr(item, field, str(data.get(key) or "").strip())
    if "requestedOn" in data:
        item.requested_on = _date(data.get("requestedOn"), "需求日期", True)
    if "expectedDate" in data:
        item.expected_date = _date(data.get("expectedDate"), "期望日期")
    if "completedDate" in data:
        item.completed_date = _date(data.get("completedDate"), "完成日期")
    if "priority" in data:
        priority = str(data.get("priority") or "normal")
        if priority not in PRIORITIES:
            raise AppError("VALIDATION_ERROR", "需求优先级无效", 422)
        item.priority = priority
    if "progress" in data:
        progress = int(data.get("progress") or 0)
        if not 0 <= progress <= 100:
            raise AppError("VALIDATION_ERROR", "需求进度必须在0到100之间", 422)
        item.progress = progress
    if "status" in data:
        status = str(data.get("status") or "pending")
        if status not in STATUSES:
            raise AppError("VALIDATION_ERROR", "需求状态无效", 422)
        if not creating and status != item.status and status not in TRANSITIONS[item.status]:
            raise AppError("INVALID_STATUS_TRANSITION", f"不能从 {item.status} 直接变更为 {status}", 422)
        item.status = status
        item.progress = {"pending": 0, "processing": max(item.progress, 10),
                         "acceptance": max(item.progress, 90), "completed": 100,
                         "cancelled": item.progress}[status]
    if "sql" in data:
        sql_code = str(data.get("sql") or "")
        if sql_code or not item.current_sql:
            _sql_delivery(item, sql_code, user_id, str(data.get("changeNote") or "更新逻辑 SQL"))
    if "projectId" in data:
        project_id = str(data.get("projectId") or "").strip()
        if not project_id:
            item.project_id, item.project_name = None, ""
        else:
            from app.models import ModelProject
            project = db.session.get(ModelProject, project_id)
            if not project or project.deleted_at:
                raise AppError("VALIDATION_ERROR", "关联的监测项目不存在", 422)
            item.project_id, item.project_name = project.id, project.name
    if creating and any(not value for value in (item.title, item.data_scope, item.requester, item.department)):
        raise AppError("VALIDATION_ERROR", "需求内容、数据范围、需求人和部门必填", 422)
    if item.expected_date and item.requested_on and item.expected_date < item.requested_on:
        raise AppError("VALIDATION_ERROR", "期望日期不能早于需求日期", 422)
    if item.status == "completed":
        if not item.delivery_result or not item.acceptance_note:
            raise AppError("VALIDATION_ERROR", "完成需求前必须填写交付结果和验收说明", 422)
        item.completed_date = item.completed_date or date.today()
    item.updated_by = user_id


def _query():
    statement = db.select(DataRequirement).where(DataRequirement.deleted_at.is_(None))
    if request.args.get("status"):
        statement = statement.where(DataRequirement.status == request.args["status"])
    if request.args.get("priority"):
        statement = statement.where(DataRequirement.priority == request.args["priority"])
    if request.args.get("assignee"):
        statement = statement.where(DataRequirement.assignee == request.args["assignee"])
    if request.args.get("keyword"):
        term = f"%{request.args['keyword'].strip()}%"
        statement = statement.where(db.or_(DataRequirement.code.like(term), DataRequirement.title.like(term),
                                           DataRequirement.requester.like(term), DataRequirement.department.like(term),
                                           DataRequirement.assignee.like(term)))
    return statement


@data_requirements_bp.get("")
@permission_required("models:requirement:read")
def list_requirements():
    items = db.session.scalars(_query().order_by(DataRequirement.updated_at.desc())).all()
    return success([item.to_dict(include_detail=False) for item in items])


@data_requirements_bp.get("/summary")
@permission_required("models:requirement:read")
def summary():
    items = db.session.scalars(_query()).all()
    today, week = date.today(), date.today() + timedelta(days=7)
    month_start = today.replace(day=1)
    active = [item for item in items if item.status not in {"completed", "cancelled"}]
    completed_rows = [item for item in items if item.status == "completed"]
    durations = [(item.completed_date - item.requested_on).days for item in completed_rows if item.completed_date and item.requested_on]
    return success({
        "total": len(items), "active": len(active), "pending": sum(item.status == "pending" for item in items),
        "processing": sum(item.status == "processing" for item in items),
        "acceptance": sum(item.status == "acceptance" for item in items), "completed": len(completed_rows),
        "completionRate": round(len(completed_rows) / len(items) * 100) if items else 0,
        "overdue": sum(bool(item.expected_date and item.expected_date < today) for item in active),
        "dueSoon": sum(bool(item.expected_date and today <= item.expected_date <= week) for item in active),
        "urgent": sum(item.priority == "urgent" for item in active),
        "deliveredThisMonth": sum(bool(item.completed_date and item.completed_date >= month_start) for item in completed_rows),
        "averageDeliveryDays": round(sum(durations) / len(durations)) if durations else 0,
    })


@data_requirements_bp.get("/import-template")
@permission_required("models:requirement:read")
def download_import_template():
    buffer, download_name = build_data_requirement_template()
    return send_file(
        buffer, as_attachment=True, download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@data_requirements_bp.post("/import")
@permission_required("models:requirement:write")
def import_requirements():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        raise AppError("VALIDATION_ERROR", "请选择数据需求台账 Excel 文件", 422)
    user = current_user()
    report = import_data_requirements(upload.stream, user.id)
    write_operation(user.id, "import", "data_requirement", None, report)
    db.session.commit()
    return success(report, "数据需求台账已导入")


@data_requirements_bp.post("")
@permission_required("models:requirement:write")
def create_requirement():
    user, data = current_user(), request.get_json(silent=True) or {}
    item = DataRequirement(
        code=str(data.get("code") or _next_code()).strip(), title="", data_scope="",
        requested_on=_date(data.get("requestedOn") or date.today().isoformat(), "需求日期", True),
        requester="", department="", priority="normal", status="pending",
        created_by=user.id, updated_by=user.id,
    )
    if db.session.scalar(db.select(DataRequirement).where(DataRequirement.code == item.code)):
        raise AppError("DUPLICATE_CODE", "需求编号已存在", 409)
    db.session.add(item); _apply(item, data, user.id, True); db.session.flush()
    _revision(item, user.id, "create", "创建数据需求")
    write_operation(user.id, "create", "data_requirement", item.id, {"code": item.code})
    db.session.commit()
    return success(item.to_dict(), "数据需求已创建", 201)


@data_requirements_bp.get("/<item_id>")
@permission_required("models:requirement:read")
def get_requirement(item_id: str):
    return success(_item(item_id).to_dict())


@data_requirements_bp.put("/<item_id>")
@permission_required("models:requirement:write")
def update_requirement(item_id: str):
    user, item, data = current_user(), _item(item_id), request.get_json(silent=True) or {}
    if int(data.get("version") or 0) != item.version:
        raise AppError("VERSION_CONFLICT", "需求已被其他人更新，请刷新后重试", 409)
    previous_status = item.status
    _apply(item, data, user.id)
    item.version += 1; db.session.flush()
    action = "transition" if item.status != previous_status else "update"
    _revision(item, user.id, action, str(data.get("changeNote") or "更新数据需求"))
    write_operation(user.id, action, "data_requirement", item.id, {"status": item.status, "version": item.version})
    db.session.commit()
    return success(item.to_dict(), "数据需求已保存")


@data_requirements_bp.delete("/<item_id>")
@permission_required("models:requirement:write")
def delete_requirement(item_id: str):
    user, item = current_user(), _item(item_id)
    item.deleted_at, item.updated_by, item.version = utcnow(), user.id, item.version + 1
    write_operation(user.id, "delete", "data_requirement", item.id)
    db.session.commit()
    return success(None, "数据需求已归档")


@data_requirements_bp.post("/<item_id>/deliveries")
@permission_required("models:requirement:write")
def add_delivery(item_id: str):
    user, item, data = current_user(), _item(item_id), request.get_json(silent=True) or {}
    title = str(data.get("title") or "").strip()
    delivery_type, status = str(data.get("type") or "analysis"), str(data.get("status") or "pending")
    if not title or delivery_type not in DELIVERY_TYPES or status not in DELIVERY_STATUSES:
        raise AppError("VALIDATION_ERROR", "交付节点名称、类型或状态无效", 422)
    row = DataRequirementDelivery(
        requirement=item, sequence_no=max((entry.sequence_no for entry in item.deliveries), default=0) + 1,
        delivery_type=delivery_type, title=title, status=status,
        planned_at=_date(data.get("plannedAt"), "计划日期"),
        completed_at=utcnow() if status == "completed" else None,
        result_note=str(data.get("resultNote") or "").strip(), created_by=user.id,
    )
    if delivery_type == "sql":
        row.sql_code = str(data.get("sqlCode") or "")
        row.sql_version = max((entry.sql_version or 0 for entry in item.deliveries if entry.delivery_type == "sql" and entry is not row), default=0) + 1
        row.status, row.completed_at = "completed", utcnow()
        item.current_sql = row.sql_code
    db.session.add(row); item.version += 1; item.updated_by = user.id; db.session.flush()
    _revision(item, user.id, "delivery", f"新增交付节点：{title}")
    write_operation(user.id, "add_delivery", "data_requirement", item.id, {"deliveryId": row.id})
    db.session.commit()
    return success(item.to_dict(), "交付节点已添加", 201)


@data_requirements_bp.put("/<item_id>/deliveries/<delivery_id>")
@permission_required("models:requirement:write")
def update_delivery(item_id: str, delivery_id: str):
    user, item, data = current_user(), _item(item_id), request.get_json(silent=True) or {}
    row = next((entry for entry in item.deliveries if entry.id == delivery_id), None)
    if not row:
        raise AppError("NOT_FOUND", "交付节点不存在", 404)
    if "title" in data:
        title = str(data.get("title") or "").strip()
        if not title:
            raise AppError("VALIDATION_ERROR", "请填写 SQL 名称", 422)
        row.title = title
    if "sqlCode" in data:
        if row.delivery_type != "sql":
            raise AppError("VALIDATION_ERROR", "只有 SQL 记录可以填写 SQL", 422)
        row.sql_code = str(data.get("sqlCode") or "")
        item.current_sql = row.sql_code
    if "status" in data:
        status = str(data.get("status") or "pending")
        if status not in DELIVERY_STATUSES: raise AppError("VALIDATION_ERROR", "交付节点状态无效", 422)
        row.status, row.completed_at = status, (utcnow() if status == "completed" else None)
    if "plannedAt" in data: row.planned_at = _date(data.get("plannedAt"), "计划日期")
    if "resultNote" in data: row.result_note = str(data.get("resultNote") or "").strip()
    item.version += 1; item.updated_by = user.id; db.session.flush()
    _revision(item, user.id, "delivery", f"更新交付节点：{row.title}")
    write_operation(user.id, "update_delivery", "data_requirement", item.id, {"deliveryId": row.id})
    db.session.commit()
    return success(item.to_dict(), "交付节点已更新")


@data_requirements_bp.delete("/<item_id>/deliveries/<delivery_id>")
@permission_required("models:requirement:write")
def delete_delivery(item_id: str, delivery_id: str):
    user, item = current_user(), _item(item_id)
    row = next((entry for entry in item.deliveries if entry.id == delivery_id), None)
    if not row:
        raise AppError("NOT_FOUND", "记录不存在", 404)
    if row.delivery_type == "sql" and item.current_sql == row.sql_code:
        remaining = [entry for entry in item.deliveries if entry.delivery_type == "sql" and entry.id != row.id]
        latest = max(remaining, key=lambda entry: entry.sql_version, default=None)
        item.current_sql = latest.sql_code if latest else ""
    db.session.delete(row)
    item.version += 1
    item.updated_by = user.id
    db.session.flush()
    _revision(item, user.id, "delivery", f"删除记录：{row.title}")
    write_operation(user.id, "delete_delivery", "data_requirement", item.id, {"deliveryId": delivery_id})
    db.session.commit()
    return success(item.to_dict(), "记录已删除")


@data_requirements_bp.get("/<item_id>/revisions")
@permission_required("models:requirement:read")
def list_revisions(item_id: str):
    item = _item(item_id)
    return success([row.to_dict() for row in sorted(item.revisions, key=lambda row: row.revision_no, reverse=True)])
