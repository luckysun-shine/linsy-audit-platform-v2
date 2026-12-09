from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request, send_file

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import paginated, success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import (
    ManagementConsultation, ManagementMetric, ManagementMetricMonthValue, ManagementWorkDetail,
    ManagementMonthlyPlan, ManagementPlanProgress,
)
from app.models.system import utcnow
from app.services.management_dashboard import ManagementDashboardService, resolve_dashboard_role
from app.services.work_detail_excel import (
    build_work_detail_template, commit_work_details, export_work_details, parse_work_detail_workbook,
)


management_bp = Blueprint("management", __name__)
PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
CONSULTATION_STATUSES = {"pending", "processing", "supplement", "completed", "void"}
DETAIL_TYPES = {"inspection", "inspection_recovery", "audit_recovery", "digital", "major_risk", "policy"}
PLAN_STATUSES = {"pending", "active", "risk", "completed", "overdue", "cancelled"}
REVIEW_STATUSES = {"pending", "normal", "risk", "completed"}


@management_bp.get("/dashboard")
@permission_required("management:dashboard:read")
def management_dashboard():
    actor = current_user()
    period = _period(request.args.get("period") or date.today().strftime("%Y-%m"))
    scope = request.args.get("scope", "month")
    if scope not in {"month", "quarter", "year"}:
        raise AppError("VALIDATION_ERROR", "统计范围仅支持 month、quarter 或 year", 422)
    role_key, can_switch = resolve_dashboard_role(actor, request.args.get("role"))
    return success(ManagementDashboardService(actor, role_key, period, scope).build(can_switch))


def _payload() -> dict:
    value = request.get_json(silent=True) or {}
    if not isinstance(value, dict):
        raise AppError("VALIDATION_ERROR", "请求内容必须是 JSON 对象", 422)
    return value


def _period(value: str | None, required: bool = True) -> str | None:
    value = (value or "").strip()
    if not value and not required:
        return None
    if not PERIOD_RE.fullmatch(value):
        raise AppError("VALIDATION_ERROR", "业务期间必须为 YYYY-MM", 422)
    return value


def _date(value):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError as error:
        raise AppError("VALIDATION_ERROR", "日期必须为 YYYY-MM-DD", 422) from error


def _decimal(value, field: str):
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise AppError("VALIDATION_ERROR", f"{field}必须是数字", 422) from error


def _check_version(record, value) -> None:
    if value is None or int(value) != record.version:
        raise AppError("VERSION_CONFLICT", "记录已被其他人更新，请刷新后重试", 409, {
            "currentVersion": record.version,
        })


@management_bp.get("/metrics")
@permission_required("management:ledger:read")
def list_metrics():
    year = int(request.args.get("year", datetime.now().year))
    items = db.session.scalars(
        db.select(ManagementMetric).where(
            ManagementMetric.year == year, ManagementMetric.status == "active"
        ).order_by(ManagementMetric.module, ManagementMetric.created_at)
    ).all()
    result = []
    for item in items:
        values = {value.period: value.to_dict() for value in item.values}
        result.append({**item.to_dict(), "months": values})
    return success(result)


@management_bp.post("/metrics")
@permission_required("management:ledger:write")
def create_metric():
    data, actor = _payload(), current_user()
    required = ["year", "module", "name", "annualTarget", "unit", "aggregation"]
    if any(data.get(key) in (None, "") for key in required):
        raise AppError("VALIDATION_ERROR", "年度、模块、指标、年度目标、单位和统计方式必填", 422)
    if data["aggregation"] not in {"sum", "latest"}:
        raise AppError("VALIDATION_ERROR", "统计方式仅支持 sum 或 latest", 422)
    item = ManagementMetric(
        year=int(data["year"]), module=str(data["module"]).strip(), name=str(data["name"]).strip(),
        annual_target=_decimal(data["annualTarget"], "年度目标"), unit=str(data["unit"]).strip(),
        aggregation=data["aggregation"], creator_id=actor.id,
    )
    db.session.add(item)
    try:
        db.session.flush()
    except Exception as error:
        db.session.rollback()
        raise AppError("METRIC_ALREADY_EXISTS", "该年度、模块和指标已存在", 409) from error
    write_operation(actor.id, "create", "management_metric", item.id, item.to_dict())
    db.session.commit()
    return success(item.to_dict(), "管理指标已创建", 201)


@management_bp.put("/metrics/<metric_id>/months/<period>")
@permission_required("management:ledger:write")
def save_metric_month(metric_id: str, period: str):
    period, data, actor = _period(period), _payload(), current_user()
    metric = db.session.get(ManagementMetric, metric_id)
    if not metric or metric.status != "active":
        raise AppError("MANAGEMENT_METRIC_NOT_FOUND", "管理指标不存在", 404)
    if int(period[:4]) != metric.year:
        raise AppError("VALIDATION_ERROR", "月份年度必须与指标年度一致", 422)
    item = db.session.scalar(db.select(ManagementMetricMonthValue).where(
        ManagementMetricMonthValue.metric_id == metric.id, ManagementMetricMonthValue.period == period
    ))
    if item:
        _check_version(item, data.get("version"))
        item.version += 1
    else:
        item = ManagementMetricMonthValue(metric_id=metric.id, period=period, updated_by=actor.id)
        db.session.add(item)
    if "planValue" in data:
        item.plan_value = _decimal(data.get("planValue"), "计划值")
    if "actualValue" in data:
        item.actual_value = _decimal(data.get("actualValue"), "实际值")
    if "note" in data:
        item.note = str(data.get("note") or "").strip()
    if "source" in data:
        item.source = str(data.get("source") or "").strip()
    item.updated_by = actor.id
    db.session.flush()
    write_operation(actor.id, "update", "management_metric_month", item.id, {"period": period})
    db.session.commit()
    return success(item.to_dict(), "月度指标已保存")


@management_bp.get("/work-details")
@permission_required("management:ledger:read")
def list_work_details():
    period = _period(request.args.get("period"), False)
    detail_type = request.args.get("detailType")
    statement = db.select(ManagementWorkDetail).where(ManagementWorkDetail.deleted_at.is_(None))
    if period:
        statement = statement.where(ManagementWorkDetail.period == period)
    if detail_type:
        statement = statement.where(ManagementWorkDetail.detail_type == detail_type)
    items = db.session.scalars(statement.order_by(ManagementWorkDetail.updated_at.desc()).limit(1000)).all()
    return success([item.to_dict() for item in items])


@management_bp.post("/work-details")
@permission_required("management:ledger:write")
def create_work_detail():
    data, actor = _payload(), current_user()
    detail_type = data.get("detailType")
    if detail_type not in DETAIL_TYPES or not str(data.get("title") or "").strip():
        raise AppError("VALIDATION_ERROR", "明细类型和事项名称必填", 422)
    item = ManagementWorkDetail(detail_type=detail_type, period=_period(data.get("period"), False),
        business_code=str(data.get("businessCode") or "").strip() or None,
        title=str(data["title"]).strip(), department=str(data.get("department") or "").strip() or None,
        owner=str(data.get("owner") or "").strip() or None, status=data.get("status") or "pending",
        occurred_on=_date(data.get("occurredOn")), closed_on=_date(data.get("closedOn")),
        amount=_decimal(data.get("amount"), "金额"), data_json=data.get("data") or {},
        created_by=actor.id, updated_by=actor.id)
    db.session.add(item); db.session.flush()
    write_operation(actor.id, "create", "management_work_detail", item.id, {"detailType": detail_type})
    db.session.commit()
    return success(item.to_dict(), "工作明细已创建", 201)


@management_bp.put("/work-details/<item_id>")
@permission_required("management:ledger:write")
def update_work_detail(item_id: str):
    data, actor = _payload(), current_user()
    item = db.session.get(ManagementWorkDetail, item_id)
    if not item or item.deleted_at:
        raise AppError("WORK_DETAIL_NOT_FOUND", "工作明细不存在", 404)
    _check_version(item, data.get("version"))
    for source, target in (("businessCode", "business_code"), ("title", "title"), ("department", "department"),
                           ("owner", "owner"), ("status", "status")):
        if source in data:
            setattr(item, target, str(data.get(source) or "").strip() or None)
    if "period" in data: item.period = _period(data.get("period"), False)
    if "occurredOn" in data: item.occurred_on = _date(data.get("occurredOn"))
    if "closedOn" in data: item.closed_on = _date(data.get("closedOn"))
    if "amount" in data: item.amount = _decimal(data.get("amount"), "金额")
    if "data" in data: item.data_json = data.get("data") or {}
    item.version += 1; item.updated_by = actor.id
    write_operation(actor.id, "update", "management_work_detail", item.id)
    db.session.commit()
    return success(item.to_dict(), "工作明细已保存")


@management_bp.delete("/work-details/<item_id>")
@permission_required("management:ledger:write")
def delete_work_detail(item_id: str):
    actor, item = current_user(), db.session.get(ManagementWorkDetail, item_id)
    if not item or item.deleted_at:
        raise AppError("WORK_DETAIL_NOT_FOUND", "工作明细不存在", 404)
    _check_version(item, request.args.get("version"))
    item.deleted_at = utcnow(); item.updated_by = actor.id; item.version += 1
    write_operation(actor.id, "delete", "management_work_detail", item.id)
    db.session.commit()
    return success(None, "工作明细已删除")


@management_bp.get("/work-details/template")
@permission_required("management:ledger:read")
def download_work_detail_template():
    detail_type = request.args.get("detailType") or "inspection"
    year = int(request.args.get("year") or date.today().year)
    buffer, download_name = build_work_detail_template(detail_type, year)
    return send_file(
        buffer, as_attachment=True, download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@management_bp.get("/work-details/export")
@permission_required("management:ledger:read")
def export_work_detail_excel():
    detail_type = request.args.get("detailType")
    if detail_type not in DETAIL_TYPES:
        raise AppError("VALIDATION_ERROR", "请指定有效的明细类型", 422)
    period = _period(request.args.get("period"), False)
    year = int(request.args.get("year") or (period[:4] if period else date.today().year))
    statement = db.select(ManagementWorkDetail).where(
        ManagementWorkDetail.detail_type == detail_type,
        ManagementWorkDetail.deleted_at.is_(None),
    )
    if period:
        statement = statement.where(ManagementWorkDetail.period == period)
    items = db.session.scalars(statement.order_by(ManagementWorkDetail.updated_at.desc()).limit(5000)).all()
    buffer, download_name = export_work_details(detail_type, items, year)
    return send_file(
        buffer, as_attachment=True, download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@management_bp.post("/work-details/import")
@permission_required("management:ledger:write")
def import_work_details():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        raise AppError("VALIDATION_ERROR", "请选择 Excel 文件", 422)
    detail_type = request.form.get("detailType") or None
    if detail_type and detail_type not in DETAIL_TYPES:
        raise AppError("VALIDATION_ERROR", "明细类型无效", 422)
    year = request.form.get("year")
    parsed = parse_work_detail_workbook(
        upload.read(),
        detail_type=detail_type,
        year=int(year) if year else None,
    )
    if detail_type:
        parsed["records"] = [item for item in parsed["records"] if item["detailType"] == detail_type]
        parsed["totalCount"] = len(parsed["records"])
        parsed["summary"] = {detail_type: parsed["totalCount"]} if parsed["totalCount"] else {}
    if not parsed["records"]:
        raise AppError("IMPORT_TEMPLATE_NOT_RECOGNIZED", "当前明细类型下未读取到可导入记录", 422)
    actor = current_user()
    result = commit_work_details(parsed["records"], actor.id, replace_scope=True)
    write_operation(actor.id, "import", "management_work_detail", None, {
        "detailType": detail_type, "sheets": parsed["sheets"], **result,
    })
    db.session.commit()
    return success({
        "sheets": parsed["sheets"],
        "summary": parsed["summary"],
        **result,
    }, "工作明细导入完成", 201)


def _consultation_query(period: str):
    statement = db.select(ManagementConsultation).where(
        ManagementConsultation.period == period, ManagementConsultation.deleted_at.is_(None)
    )
    if request.args.get("status"):
        statement = statement.where(ManagementConsultation.status == request.args["status"])
    if request.args.get("keyword"):
        keyword = f"%{request.args['keyword'].strip()}%"
        statement = statement.where(db.or_(ManagementConsultation.content.like(keyword),
            ManagementConsultation.department.like(keyword), ManagementConsultation.requester.like(keyword),
            ManagementConsultation.handler.like(keyword)))
    return statement


@management_bp.get("/consultations")
@permission_required("management:consultation:read")
def list_consultations():
    period = _period(request.args.get("period"))
    page, page_size = max(int(request.args.get("page", 1)), 1), min(max(int(request.args.get("pageSize", 50)), 1), 200)
    statement = _consultation_query(period)
    total = db.session.scalar(db.select(db.func.count()).select_from(statement.subquery())) or 0
    items = db.session.scalars(statement.order_by(ManagementConsultation.updated_at.desc())
        .offset((page - 1) * page_size).limit(page_size)).all()
    return paginated([item.to_dict() for item in items], page, page_size, total)


@management_bp.get("/consultations/summary")
@permission_required("management:consultation:read")
def consultation_summary():
    period = _period(request.args.get("period"))
    items = db.session.scalars(_consultation_query(period)).all()
    counts = {status: sum(item.status == status for item in items) for status in CONSULTATION_STATUSES}
    completed = counts["completed"]
    return success({"period": period, "total": len(items), "completed": completed,
        "completionRate": round(completed / len(items) * 100) if items else 0,
        "intervention": sum(item.category == "需求介入型" for item in items),
        "incomplete": sum(not item.content or not item.category or item.status == "supplement" for item in items),
        "statusDistribution": counts})


def _fill_consultation(item: ManagementConsultation, data: dict, creating: bool = False) -> None:
    aliases = {"code": "registration_code", "consultMonth": "period", "module": "module",
        "department": "department", "requester": "requester", "content": "content",
        "category": "category", "status": "status", "handler": "handler",
        "handlingOpinion": "handling_opinion", "result": "conclusion", "notes": "notes"}
    for source, target in aliases.items():
        if source in data:
            value = str(data.get(source) or "").strip()
            setattr(item, target, value or None)
    if item.period: item.period = _period(item.period)
    required = (item.period, item.module, item.department, item.requester, item.content, item.category)
    if creating and any(not value for value in required):
        raise AppError("VALIDATION_ERROR", "月份、模块、部门、咨询人、内容和类型必填", 422)
    if item.status not in CONSULTATION_STATUSES:
        raise AppError("VALIDATION_ERROR", "咨询状态不支持", 422)


@management_bp.post("/consultations")
@permission_required("management:consultation:write")
def create_consultation():
    data, actor = _payload(), current_user()
    period = _period(data.get("consultMonth"))
    if not data.get("code"):
        count = db.session.scalar(db.select(db.func.count(ManagementConsultation.id)).where(
            ManagementConsultation.period == period)) or 0
        data["code"] = f"ZX{period.replace('-', '')}-{count + 1:03d}"
    item = ManagementConsultation(registration_code=data["code"], period=period, module="", department="",
        requester="", content="", category="", status=data.get("status") or "pending",
        created_by=actor.id, updated_by=actor.id)
    _fill_consultation(item, data, True)
    db.session.add(item); db.session.flush()
    write_operation(actor.id, "create", "management_consultation", item.id, {"period": period})
    db.session.commit()
    return success(item.to_dict(), "咨询记录已创建", 201)


@management_bp.put("/consultations/<item_id>")
@permission_required("management:consultation:write")
def update_consultation(item_id: str):
    data, actor = _payload(), current_user()
    item = db.session.get(ManagementConsultation, item_id)
    if not item or item.deleted_at:
        raise AppError("CONSULTATION_NOT_FOUND", "咨询记录不存在", 404)
    _check_version(item, data.get("version")); _fill_consultation(item, data)
    item.version += 1; item.updated_by = actor.id
    write_operation(actor.id, "update", "management_consultation", item.id)
    db.session.commit()
    return success(item.to_dict(), "咨询记录已保存")


@management_bp.delete("/consultations/<item_id>")
@permission_required("management:consultation:write")
def delete_consultation(item_id: str):
    actor, item = current_user(), db.session.get(ManagementConsultation, item_id)
    if not item or item.deleted_at:
        raise AppError("CONSULTATION_NOT_FOUND", "咨询记录不存在", 404)
    _check_version(item, request.args.get("version"))
    item.deleted_at = utcnow(); item.version += 1; item.updated_by = actor.id
    write_operation(actor.id, "delete", "management_consultation", item.id)
    db.session.commit()
    return success(None, "咨询记录已删除")


def _plan_query(period: str):
    statement = db.select(ManagementMonthlyPlan).where(
        ManagementMonthlyPlan.period == period, ManagementMonthlyPlan.deleted_at.is_(None))
    if request.args.get("status"):
        statement = statement.where(ManagementMonthlyPlan.status == request.args["status"])
    if request.args.get("module"):
        statement = statement.where(ManagementMonthlyPlan.module == request.args["module"])
    if request.args.get("keyword"):
        keyword = f"%{request.args['keyword'].strip()}%"
        statement = statement.where(db.or_(ManagementMonthlyPlan.primary_project.like(keyword),
            ManagementMonthlyPlan.secondary_plan.like(keyword), ManagementMonthlyPlan.deliverable.like(keyword),
            ManagementMonthlyPlan.owner.like(keyword), ManagementMonthlyPlan.collaborators.like(keyword)))
    return statement


@management_bp.get("/monthly-plans")
@permission_required("management:plan:read")
def list_monthly_plans():
    period = _period(request.args.get("period"))
    items = db.session.scalars(_plan_query(period).order_by(
        ManagementMonthlyPlan.module, ManagementMonthlyPlan.sequence_no, ManagementMonthlyPlan.created_at)).all()
    return success([item.to_dict() for item in items])


@management_bp.get("/monthly-plans/summary")
@permission_required("management:plan:read")
def monthly_plan_summary():
    period = _period(request.args.get("period"))
    items = db.session.scalars(_plan_query(period)).all()
    today = date.today()
    overdue = [item for item in items if item.status not in {"completed", "cancelled"} and item.end_date and item.end_date < today]
    due_soon = [item for item in items if item.status not in {"completed", "cancelled"} and item.end_date and 0 <= (item.end_date - today).days <= 7]
    completed = sum(item.status == "completed" for item in items)
    return success({"period": period, "total": len(items), "completed": completed,
        "completionRate": round(completed / len(items) * 100) if items else 0,
        "averageProgress": round(sum(item.progress for item in items) / len(items)) if items else 0,
        "overdue": len(overdue), "dueSoon": len(due_soon),
        "supportNeeded": sum(bool((item.support_needed or "").strip()) for item in items),
        "alerts": [{"id": item.id, "code": item.business_code, "title": item.secondary_plan,
                    "owner": item.owner, "endDate": item.end_date.isoformat(), "daysOverdue": (today - item.end_date).days}
                   for item in overdue[:20]]})


def _fill_plan(item: ManagementMonthlyPlan, data: dict, creating: bool = False) -> None:
    aliases = {"month": "period", "sequence": "sequence_no", "module": "module",
        "primaryProject": "primary_project", "secondaryPlan": "secondary_plan", "deliverable": "deliverable",
        "owner": "owner", "collaborators": "collaborators", "status": "status", "progress": "progress",
        "notes": "notes", "supportNeeded": "support_needed"}
    for source, target in aliases.items():
        if source in data:
            value = data.get(source)
            if target in {"sequence_no", "progress"}:
                value = int(value or 0)
            elif isinstance(value, str):
                value = value.strip()
            setattr(item, target, value)
    for source, target in (("startDate", "start_date"), ("endDate", "end_date"),
                           ("actualCompletionDate", "actual_completion_date")):
        if source in data: setattr(item, target, _date(data.get(source)))
    item.period = _period(item.period)
    if item.status not in PLAN_STATUSES:
        raise AppError("VALIDATION_ERROR", "月度计划状态不支持", 422)
    if not 0 <= int(item.progress or 0) <= 100:
        raise AppError("VALIDATION_ERROR", "完成进度必须在 0 到 100 之间", 422)
    if item.status == "completed":
        item.progress = 100
    if item.start_date and item.end_date and item.end_date < item.start_date:
        raise AppError("VALIDATION_ERROR", "结束日期不能早于开始日期", 422)
    if creating and any(not value for value in (item.module, item.primary_project, item.secondary_plan, item.deliverable, item.owner)):
        raise AppError("VALIDATION_ERROR", "模块、一级项目、二级计划、交付标准和担责人必填", 422)


def _save_reviews(item: ManagementMonthlyPlan, data: dict, actor_id: str) -> None:
    for review_no in (1, 2):
        content_key, status_key = f"review{review_no}", f"review{review_no}Status"
        if content_key not in data and status_key not in data:
            continue
        status = data.get(status_key) or "pending"
        if status not in REVIEW_STATUSES:
            raise AppError("VALIDATION_ERROR", "双周评价状态不支持", 422)
        log = next((entry for entry in item.progress_logs if entry.review_no == review_no), None)
        if not log:
            log = ManagementPlanProgress(plan=item, review_no=review_no, recorded_by=actor_id)
            db.session.add(log)
        log.status = status; log.progress = item.progress
        log.content = str(data.get(content_key) or "").strip()
        log.support_needed = item.support_needed


@management_bp.post("/monthly-plans")
@permission_required("management:plan:write")
def create_monthly_plan():
    data, actor = _payload(), current_user()
    period = _period(data.get("month"))
    sequence = int(data.get("sequence") or ((db.session.scalar(db.select(db.func.max(ManagementMonthlyPlan.sequence_no))
        .where(ManagementMonthlyPlan.period == period, ManagementMonthlyPlan.deleted_at.is_(None))) or 0) + 1))
    code = str(data.get("code") or f"JH{period.replace('-', '')}-{sequence:03d}")
    item = ManagementMonthlyPlan(business_code=code, period=period, sequence_no=sequence, module="",
        primary_project="", secondary_plan="", deliverable="", owner="", status=data.get("status") or "pending",
        progress=int(data.get("progress") or 0), created_by=actor.id, updated_by=actor.id)
    _fill_plan(item, data, True); db.session.add(item); db.session.flush(); _save_reviews(item, data, actor.id)
    write_operation(actor.id, "create", "management_monthly_plan", item.id, {"period": period})
    db.session.commit()
    return success(item.to_dict(), "月度计划已创建", 201)


@management_bp.put("/monthly-plans/<item_id>")
@permission_required("management:plan:write")
def update_monthly_plan(item_id: str):
    data, actor = _payload(), current_user()
    item = db.session.get(ManagementMonthlyPlan, item_id)
    if not item or item.deleted_at:
        raise AppError("MONTHLY_PLAN_NOT_FOUND", "月度计划不存在", 404)
    _check_version(item, data.get("version")); _fill_plan(item, data); _save_reviews(item, data, actor.id)
    item.version += 1; item.updated_by = actor.id
    write_operation(actor.id, "update", "management_monthly_plan", item.id)
    db.session.commit()
    return success(item.to_dict(), "月度计划已保存")


@management_bp.post("/monthly-plans/<item_id>/progress")
@permission_required("management:plan:write")
def add_plan_progress(item_id: str):
    data, actor = _payload(), current_user()
    item = db.session.get(ManagementMonthlyPlan, item_id)
    if not item or item.deleted_at:
        raise AppError("MONTHLY_PLAN_NOT_FOUND", "月度计划不存在", 404)
    _check_version(item, data.get("version"))
    progress = int(data.get("progress", item.progress))
    if not 0 <= progress <= 100: raise AppError("VALIDATION_ERROR", "完成进度必须在 0 到 100 之间", 422)
    status = data.get("status") or item.status
    if status not in PLAN_STATUSES: raise AppError("VALIDATION_ERROR", "月度计划状态不支持", 422)
    log = ManagementPlanProgress(plan=item, status=status, progress=progress,
        content=str(data.get("content") or "").strip(), risk_note=str(data.get("riskNote") or "").strip(),
        support_needed=str(data.get("supportNeeded") or "").strip(), recorded_by=actor.id)
    db.session.add(log); item.progress = 100 if status == "completed" else progress; item.status = status
    item.support_needed = log.support_needed or item.support_needed; item.version += 1; item.updated_by = actor.id
    write_operation(actor.id, "progress", "management_monthly_plan", item.id, {"progress": item.progress})
    db.session.commit()
    return success(item.to_dict(), "计划进展已记录")


@management_bp.post("/monthly-plans/copy-previous")
@permission_required("management:plan:write")
def copy_previous_month_plans():
    data, actor = _payload(), current_user(); target = _period(data.get("targetPeriod"))
    year, month = map(int, target.split("-")); previous = f"{year - 1}-12" if month == 1 else f"{year}-{month - 1:02d}"
    sources = db.session.scalars(db.select(ManagementMonthlyPlan).where(
        ManagementMonthlyPlan.period == previous, ManagementMonthlyPlan.deleted_at.is_(None),
        ManagementMonthlyPlan.status.notin_(["completed", "cancelled"])).order_by(ManagementMonthlyPlan.sequence_no)).all()
    existing_sources = set(db.session.scalars(db.select(ManagementMonthlyPlan.source_plan_id).where(
        ManagementMonthlyPlan.period == target, ManagementMonthlyPlan.deleted_at.is_(None),
        ManagementMonthlyPlan.source_plan_id.is_not(None))).all())
    next_sequence = db.session.scalar(db.select(db.func.max(ManagementMonthlyPlan.sequence_no)).where(
        ManagementMonthlyPlan.period == target, ManagementMonthlyPlan.deleted_at.is_(None))) or 0
    created = []
    for source in sources:
        if source.id in existing_sources: continue
        next_sequence += 1
        start_day = min(source.start_date.day if source.start_date else 1, 28)
        end_day = min(source.end_date.day if source.end_date else 28, 28)
        item = ManagementMonthlyPlan(business_code=f"JH{target.replace('-', '')}-{next_sequence:03d}", period=target,
            sequence_no=next_sequence, module=source.module, primary_project=source.primary_project,
            secondary_plan=source.secondary_plan, deliverable=source.deliverable, owner=source.owner,
            collaborators=source.collaborators, start_date=date(year, month, start_day), end_date=date(year, month, end_day),
            status="pending", progress=0, notes=f"由 {previous} 未完成计划结转。{source.notes or ''}".strip(),
            support_needed=source.support_needed, source_plan_id=source.id, created_by=actor.id, updated_by=actor.id)
        db.session.add(item); created.append(item)
    db.session.flush()
    write_operation(actor.id, "copy_previous", "management_monthly_plan", target, {"sourcePeriod": previous, "count": len(created)})
    db.session.commit()
    return success({"sourcePeriod": previous, "targetPeriod": target, "createdCount": len(created),
                    "items": [item.to_dict() for item in created]}, "上月未完成计划已复制")


@management_bp.delete("/monthly-plans/<item_id>")
@permission_required("management:plan:write")
def delete_monthly_plan(item_id: str):
    actor, item = current_user(), db.session.get(ManagementMonthlyPlan, item_id)
    if not item or item.deleted_at: raise AppError("MONTHLY_PLAN_NOT_FOUND", "月度计划不存在", 404)
    _check_version(item, request.args.get("version")); item.deleted_at = utcnow(); item.version += 1; item.updated_by = actor.id
    write_operation(actor.id, "delete", "management_monthly_plan", item.id); db.session.commit()
    return success(None, "月度计划已删除")
