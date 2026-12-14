from __future__ import annotations

from datetime import datetime

from flask import Blueprint, request, send_file

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import (
    ModelDependencyStep, ModelProject, ModelProjectExecution, ModelProjectRevision,
    ModelProjectStep, ModelRunRecord, ModelSqlVersion,
)
from app.models.system import utcnow
from app.services.monitor_project_ledger_import import (
    build_monitor_project_ledger_template, import_monitor_project_ledger, preview_monitor_project_ledger,
)
from app.services import sync_bridge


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
        "ledgerCategory": "ledger_category", "monitorCycle": "monitor_cycle",
        "cycleNote": "cycle_note", "planDetail": "plan_detail", "codeBackup": "code_backup",
        "codeNote": "code_note", "nextAction": "next_action", "assistant": "assistant",
        "planPriority": "plan_priority",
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
    if "progress" in data:
        progress = int(data.get("progress") or 0)
        if not 0 <= progress <= 100:
            raise AppError("VALIDATION_ERROR", "项目进度必须在0到100之间", 422)
        item.progress = progress
    if "syncPipelineId" in data:
        raw = data.get("syncPipelineId")
        if raw in (None, "", 0, "0"):
            item.sync_pipeline_id = None
        else:
            pipeline_id = int(raw)
            if pipeline_id <= 0:
                raise AppError("VALIDATION_ERROR", "关联流水线无效", 422)
            item.sync_pipeline_id = pipeline_id
    if "sortOrder" in data:
        item.sort_order = max(0, int(data.get("sortOrder") or 0))
    if "lastRunDate" in data:
        item.last_run_at = _datetime(data["lastRunDate"])
    if "nextRunDate" in data:
        item.next_run_at = _datetime(data["nextRunDate"])
    if "plannedOnlineDate" in data:
        item.planned_online_at = _datetime(data["plannedOnlineDate"])
    if "actualOnlineDate" in data:
        item.actual_online_at = _datetime(data["actualOnlineDate"])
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
    if request.args.get("category"):
        statement = statement.where(ModelProject.ledger_category == request.args["category"])
    if keyword:
        term = f"%{keyword}%"
        statement = statement.where(db.or_(ModelProject.code.like(term), ModelProject.name.like(term),
                                           ModelProject.owner.like(term), ModelProject.business_domain.like(term)))
    items = db.session.scalars(
        statement.order_by(ModelProject.sort_order.asc(), ModelProject.code.asc(), ModelProject.updated_at.desc())
    ).unique().all()
    return success([item.to_dict() for item in items])


@model_projects_bp.get("/import-template")
@permission_required("models:project:read")
def download_import_template():
    buffer, download_name = build_monitor_project_ledger_template()
    return send_file(
        buffer, as_attachment=True, download_name=download_name,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@model_projects_bp.post("/import")
@permission_required("models:project:write")
def import_projects():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        raise AppError("VALIDATION_ERROR", "请选择审监监测项目总台账 Excel 文件", 422)
    refresh = str(request.form.get("refresh") or "").lower() in {"1", "true", "yes"}
    preview_only = str(request.form.get("preview") or "").lower() in {"1", "true", "yes"}
    if preview_only:
        return success(preview_monitor_project_ledger(upload.stream), "审监监测台账预检完成")
    user = current_user()
    report = import_monitor_project_ledger(upload.stream, user.id, refresh=refresh)
    write_operation(user.id, "import", "model_project", None, report)
    db.session.commit()
    return success(report, "审监监测台账已导入")


@model_projects_bp.get("/sync-pipelines")
@permission_required("models:project:read")
def list_sync_pipelines():
    pipelines = sync_bridge.list_pipelines()
    return success([
        {
            "id": row.get("id"),
            "name": row.get("name") or "",
            "description": row.get("description") or "",
            "enabled": bool(row.get("enabled")),
            "scheduleLabel": row.get("schedule_label") or "",
            "stepCount": row.get("step_count") or len(row.get("steps") or []),
            "lastStatus": row.get("last_status") or "",
        }
        for row in pipelines
    ])


@model_projects_bp.get("/sync-runs/<int:sync_run_id>")
@permission_required("models:project:read")
def get_sync_run(sync_run_id: int):
    return success(sync_bridge.get_run(sync_run_id))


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
    pipeline_id = item.sync_pipeline_id
    if data.get("syncPipelineId") not in (None, "", 0, "0"):
        pipeline_id = int(data["syncPipelineId"])
    biz_date = _text(data, "bizDate")
    sync_run_id = None
    message = "执行请求已登记，等待任务执行器处理"
    status = "queued"
    log_text = ""
    if pipeline_id:
        pipeline = sync_bridge.get_pipeline(pipeline_id)
        if not biz_date:
            from datetime import date, timedelta
            biz_date = (date.today() - timedelta(days=1)).isoformat()
        sync_run_id = sync_bridge.run_pipeline(pipeline_id, biz_date)
        status = "running"
        message = f"已触发数据同步流水线「{pipeline.get('name') or pipeline_id}」，业务日期 {biz_date}"
        log_text = f"syncPipelineId={pipeline_id}\nsyncRunId={sync_run_id}\nbizDate={biz_date}"
        item.sync_pipeline_id = pipeline_id
        item.last_run_at = now
        item.health_note = "流水线执行中"
    row = ModelRunRecord(
        project=item, run_code=f"RUN-{now:%Y%m%d%H%M%S}-{item.code[-3:]}",
        sql_version_id=item.latest_sql.id if item.latest_sql else None, started_at=now,
        trigger_type=_text(data, "trigger", "手动执行"), status=status,
        operator_name=user.name, message=message, log_text=log_text, sync_run_id=sync_run_id,
    )
    db.session.add(row)
    write_operation(user.id, "execute", "model_project", item.id, {
        "runCode": row.run_code, "syncPipelineId": pipeline_id, "syncRunId": sync_run_id,
    })
    db.session.commit()
    payload = row.to_dict()
    payload["bizDate"] = biz_date
    return success(payload, "流水线已触发" if sync_run_id else "执行请求已登记", 202)


def _map_sync_status(status: str) -> str:
    mapping = {
        "排队中": "queued",
        "执行中": "running",
        "成功": "success",
        "沿用上次成功": "success",
        "失败": "failed",
        "已取消": "cancelled",
        "未执行": "cancelled",
    }
    return mapping.get(status, "running")


def _apply_sync_run(item: ModelProject, row: ModelRunRecord, sync_run: dict) -> None:
    status = _map_sync_status(str(sync_run.get("status") or ""))
    row.status = status
    row.message = str(sync_run.get("error") or sync_run.get("name_snapshot") or row.message)[:1000]
    steps = sync_run.get("steps") or []
    lines = [
        f"同步运行 #{sync_run.get('id')} · {sync_run.get('status')} · 业务日期 {sync_run.get('biz_date') or '—'}",
        f"触发：{sync_run.get('trigger_mode') or '—'} · 耗时 {sync_run.get('duration') or '—'}",
    ]
    if sync_run.get("error"):
        lines.append(f"错误：{sync_run['error']}")
    for step in steps:
        lines.append(f"[{step.get('status')}] {step.get('name_snapshot') or step.get('step_type')}")
        if step.get("error"):
            lines.append(f"  └ {step['error']}")
        detail = step.get("detail") or {}
        if detail.get("procedure"):
            lines.append(f"  └ 存储过程 {detail.get('db')}.{detail.get('procedure')} 参数 {detail.get('args') or []}")
        for table in detail.get("tables") or []:
            read_count = table.get("read")
            written_count = table.get("written")
            lines.append(
                f"  └ {table.get('source')} → {table.get('target')} "
                f"读 {read_count if read_count is not None else '—'} / "
                f"写 {written_count if written_count is not None else '—'} · {table.get('status')}"
            )
    row.log_text = "\n".join(lines)
    duration = str(sync_run.get("duration") or "")
    if "分" in duration or "秒" in duration:
        minutes = 0
        seconds = 0
        if "分" in duration:
            left, _, right = duration.partition("分")
            minutes = int("".join(ch for ch in left if ch.isdigit()) or 0)
            seconds = int("".join(ch for ch in right if ch.isdigit()) or 0)
        else:
            seconds = int("".join(ch for ch in duration if ch.isdigit()) or 0)
        row.duration_seconds = minutes * 60 + seconds
    if status in {"success", "failed", "cancelled"}:
        row.finished_at = row.finished_at or utcnow()
        item.last_run_at = row.finished_at
        item.health_note = "运行正常" if status == "success" else f"最近同步状态：{sync_run.get('status')}"


@model_projects_bp.get("/<project_id>/runs/<run_id>/sync")
@permission_required("models:project:read")
def get_run_sync(project_id: str, run_id: str):
    item = _project(project_id)
    row = db.session.get(ModelRunRecord, run_id)
    if not row or row.project_id != item.id:
        raise AppError("NOT_FOUND", "运行记录不存在", 404)
    if not row.sync_run_id:
        raise AppError("VALIDATION_ERROR", "该执行未关联数据同步流水线", 422)
    sync_run = sync_bridge.get_run(row.sync_run_id)
    if row.status in {"queued", "running"}:
        _apply_sync_run(item, row, sync_run)
        db.session.commit()
    payload = row.to_dict()
    payload["syncRun"] = sync_run
    return success(payload)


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


@model_projects_bp.post("/<project_id>/steps")
@permission_required("models:project:write")
def add_step(project_id: str):
    item = _project(project_id)
    data = request.get_json(silent=True) or {}
    title = _text(data, "title")
    if not title:
        raise AppError("VALIDATION_ERROR", "请填写更新步骤名称", 422)
    row = ModelProjectStep(
        project=item, title=title[:200], detail=str(data.get("detail") or ""),
        status="done" if data.get("status") == "done" else "pending",
        sort_order=max((step.sort_order for step in item.steps), default=0) + 1,
        done_at=utcnow() if data.get("status") == "done" else None,
    )
    db.session.add(row)
    db.session.commit()
    return success(item.to_dict(), "更新步骤已添加", 201)


@model_projects_bp.put("/<project_id>/steps/<step_id>")
@permission_required("models:project:write")
def update_step(project_id: str, step_id: str):
    item = _project(project_id)
    row = db.session.get(ModelProjectStep, step_id)
    if not row or row.project_id != item.id:
        raise AppError("NOT_FOUND", "更新步骤不存在", 404)
    data = request.get_json(silent=True) or {}
    if "title" in data:
        row.title = _text(data, "title") or row.title
    if "detail" in data:
        row.detail = str(data.get("detail") or "")
    if "status" in data:
        row.status = "done" if data.get("status") == "done" else "pending"
        row.done_at = utcnow() if row.status == "done" else None
    if "sortOrder" in data:
        row.sort_order = max(0, int(data.get("sortOrder") or 0))
    db.session.commit()
    return success(item.to_dict(), "更新步骤已保存")


@model_projects_bp.delete("/<project_id>/steps/<step_id>")
@permission_required("models:project:write")
def delete_step(project_id: str, step_id: str):
    item = _project(project_id)
    row = db.session.get(ModelProjectStep, step_id)
    if not row or row.project_id != item.id:
        raise AppError("NOT_FOUND", "更新步骤不存在", 404)
    db.session.delete(row)
    db.session.commit()
    return success(item.to_dict(), "更新步骤已删除")


@model_projects_bp.post("/<project_id>/executions")
@permission_required("models:project:write")
def add_execution(project_id: str):
    item = _project(project_id)
    data = request.get_json(silent=True) or {}
    result = _text(data, "result", "success")
    if result not in {"success", "partial", "failed"}:
        raise AppError("VALIDATION_ERROR", "执行结果无效", 422)
    row = ModelProjectExecution(
        project=item, executed_at=_datetime(data.get("executedAt")) or utcnow(), result=result,
        summary=str(data.get("summary") or ""), evidence_note=str(data.get("evidenceNote") or ""),
    )
    db.session.add(row)
    db.session.commit()
    return success(item.to_dict(), "执行记录已添加", 201)


def _sql_script(item: ModelProject, script_id: str) -> ModelSqlVersion:
    row = db.session.get(ModelSqlVersion, script_id)
    if not row or row.project_id != item.id:
        raise AppError("NOT_FOUND", "SQL 记录不存在", 404)
    return row


def _script_title(data: dict) -> str:
    title = _text(data, "title")
    if not title:
        raise AppError("VALIDATION_ERROR", "请填写 SQL 名称", 422)
    return title[:200]


@model_projects_bp.post("/<project_id>/sql-scripts")
@permission_required("models:project:write")
def add_sql_script(project_id: str):
    user, item = current_user(), _project(project_id)
    data = request.get_json(silent=True) or {}
    title = _script_title(data)
    version_no = max((row.version_no for row in item.sql_versions), default=0) + 1
    item.sql_versions.append(ModelSqlVersion(
        version_no=version_no, title=title, sql_code=str(data.get("sqlCode") or ""),
        change_note=title, created_by=user.id,
    ))
    write_operation(user.id, "add_sql_script", "model_project", item.id, {"title": title})
    db.session.commit()
    return success(item.to_dict(), "SQL 记录已添加", 201)


@model_projects_bp.put("/<project_id>/sql-scripts/<script_id>")
@permission_required("models:project:write")
def update_sql_script(project_id: str, script_id: str):
    user, item = current_user(), _project(project_id)
    row = _sql_script(item, script_id)
    data = request.get_json(silent=True) or {}
    if "title" in data:
        row.title = _script_title(data)
        row.change_note = row.title
    if "sqlCode" in data:
        row.sql_code = str(data.get("sqlCode") or "")
    write_operation(user.id, "update_sql_script", "model_project", item.id, {"scriptId": row.id, "title": row.title})
    db.session.commit()
    return success(item.to_dict(), "SQL 记录已保存")


@model_projects_bp.delete("/<project_id>/sql-scripts/<script_id>")
@permission_required("models:project:write")
def delete_sql_script(project_id: str, script_id: str):
    user, item = current_user(), _project(project_id)
    row = _sql_script(item, script_id)
    db.session.execute(db.update(ModelRunRecord).where(ModelRunRecord.sql_version_id == row.id).values(sql_version_id=None))
    db.session.delete(row)
    write_operation(user.id, "delete_sql_script", "model_project", item.id, {"scriptId": script_id})
    db.session.commit()
    return success(item.to_dict(), "SQL 记录已删除")
