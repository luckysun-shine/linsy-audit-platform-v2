from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path

from app.extensions import db
from app.models import (
    DataRequirement, DataRequirementDelivery, ModelProject, ModelProjectExecution,
    ModelProjectStep, ModelSqlVersion,
)
from app.models.system import utcnow


PROJECT_STATUS = {"active": "running", "paused": "maintenance", "done": "disabled", "archived": "disabled"}
REQUEST_STATUS = {
    "pending": "pending", "processing": "processing", "doing": "processing",
    "done": "completed", "completed": "completed", "archived": "cancelled", "cancelled": "cancelled",
}
CYCLE_LABEL = {"日": "每日", "周": "每周", "月": "每月", "季": "每季", "年": "每年", "按需": "按需执行"}


def preview_personal_ledger(sqlite_path: str) -> dict:
    connection = _open(sqlite_path)
    try:
        return {
            "projects": _count(connection, "projects"),
            "steps": _count(connection, "project_update_steps"),
            "executions": _count(connection, "project_executions"),
            "requests": _count(connection, "data_requests"),
            "requestSqlVersions": _count(connection, "data_request_sql_versions"),
        }
    finally:
        connection.close()


def import_personal_ledger(sqlite_path: str, actor_id: str, refresh: bool = False) -> dict:
    """Copy the personal workbench ledger into V2 MySQL. The SQLite file is only read."""

    connection = _open(sqlite_path)
    report = {"projectsInserted": 0, "projectsSkipped": 0, "steps": 0, "executions": 0,
              "requestsInserted": 0, "requestsSkipped": 0, "sqlVersions": 0}
    try:
        projects = list(connection.execute("SELECT * FROM projects"))
        steps = list(connection.execute("SELECT * FROM project_update_steps"))
        executions = list(connection.execute("SELECT * FROM project_executions"))
        requests = list(connection.execute("SELECT * FROM data_requests"))
        versions = list(connection.execute("SELECT * FROM data_request_sql_versions"))
    finally:
        connection.close()

    project_ids = _import_projects(projects, actor_id, refresh, report)
    _import_steps(steps, project_ids, refresh, report)
    _import_executions(executions, project_ids, refresh, report)
    _import_requests(requests, versions, project_ids, actor_id, refresh, report)
    db.session.commit()
    return report


def _open(sqlite_path: str) -> sqlite3.Connection:
    path = Path(sqlite_path).resolve().as_posix()
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _count(connection: sqlite3.Connection, table: str) -> int:
    return int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def _import_projects(rows: list, actor_id: str, refresh: bool, report: dict) -> dict[str, str]:
    existing = {row.legacy_id: row for row in db.session.scalars(db.select(ModelProject).where(ModelProject.legacy_id.is_not(None)))}
    codes = set(db.session.scalars(db.select(ModelProject.code)).all())
    mapping: dict[str, str] = {}
    for row in rows:
        legacy_id = str(row["id"])
        current = existing.get(legacy_id)
        if current and not refresh:
            report["projectsSkipped"] += 1
            mapping[legacy_id] = current.id
            continue
        values = _project_values(row)
        if current:
            for key, value in values.items():
                setattr(current, key, value)
            current.updated_by = actor_id
            mapping[legacy_id] = current.id
        else:
            code = _unique_code(legacy_id, codes, "ML")
            item = ModelProject(code=code, legacy_id=legacy_id, created_by=actor_id, updated_by=actor_id, **values)
            if not item.created_at:
                item.created_at = utcnow()
            db.session.add(item)
            db.session.flush()
            if values["code_backup"]:
                item.sql_versions.append(ModelSqlVersion(
                    version_no=1, sql_code=values["code_backup"], change_note="个人工作台代码备份", created_by=actor_id,
                ))
            mapping[legacy_id] = item.id
            report["projectsInserted"] += 1
    db.session.flush()
    return mapping


def _project_values(row) -> dict:
    category = str(row["category"] or "其他")
    cycle = str(row["monitor_cycle"] or "按需")
    status = PROJECT_STATUS.get(str(row["status"] or "active"), "running")
    goal = str(row["goal"] or "")
    return {
        "name": str(row["name"] or "未命名监测项")[:255],
        "project_type": "风险监测模型",
        "business_domain": category[:128],
        "owner": "审监监测",
        "status": status,
        "semantic_version": "V1.0",
        "description": goal,
        "run_cycle": CYCLE_LABEL.get(cycle, cycle or "按需执行"),
        "ledger_category": category[:64],
        "monitor_cycle": cycle[:16],
        "cycle_note": str(row["cycle_note"] or ""),
        "plan_detail": str(row["plan_detail"] or ""),
        "model_logic": str(row["monitor_logic"] or ""),
        "code_backup": str(row["code_backup"] or ""),
        "code_note": str(row["code_note"] or ""),
        "next_action": str(row["next_action"] or "")[:1000],
        "progress": int(row["progress"] or 0),
        "sort_order": int(row["sort_order"] or 0),
        "health_note": str(row["next_action"] or "已从个人工作台导入")[:500],
        "created_at": _datetime(row["created_at"]) or utcnow(),
        "updated_at": _datetime(row["updated_at"]) or utcnow(),
    }


def _import_steps(rows: list, project_ids: dict[str, str], refresh: bool, report: dict) -> None:
    existing = {row.legacy_id: row for row in db.session.scalars(db.select(ModelProjectStep).where(ModelProjectStep.legacy_id.is_not(None)))}
    for row in rows:
        project_id = project_ids.get(str(row["project_id"]))
        legacy_id = str(row["id"])
        if not project_id or (legacy_id in existing and not refresh):
            continue
        values = {
            "title": str(row["title"] or "未命名步骤")[:200],
            "detail": str(row["detail"] or ""),
            "status": "done" if str(row["status"] or "") == "done" else "pending",
            "sort_order": int(row["sort_order"] or 0),
            "done_at": _datetime(row["done_at"]),
        }
        current = existing.get(legacy_id)
        if current:
            for key, value in values.items():
                setattr(current, key, value)
        else:
            db.session.add(ModelProjectStep(project_id=project_id, legacy_id=legacy_id, **values))
            report["steps"] += 1
    db.session.flush()


def _import_executions(rows: list, project_ids: dict[str, str], refresh: bool, report: dict) -> None:
    existing = {row.legacy_id: row for row in db.session.scalars(db.select(ModelProjectExecution).where(ModelProjectExecution.legacy_id.is_not(None)))}
    for row in rows:
        project_id = project_ids.get(str(row["project_id"]))
        legacy_id = str(row["id"])
        if not project_id or (legacy_id in existing and not refresh):
            continue
        values = {
            "executed_at": _datetime(row["executed_at"]) or utcnow(),
            "result": str(row["result"] or "success")[:16],
            "summary": str(row["summary"] or ""),
            "evidence_note": str(row["evidence_note"] or ""),
        }
        current = existing.get(legacy_id)
        if current:
            for key, value in values.items():
                setattr(current, key, value)
        else:
            db.session.add(ModelProjectExecution(project_id=project_id, legacy_id=legacy_id, **values))
            report["executions"] += 1
    db.session.flush()


def _import_requests(rows: list, versions: list, project_ids: dict[str, str], actor_id: str, refresh: bool, report: dict) -> None:
    existing = {row.legacy_id: row for row in db.session.scalars(db.select(DataRequirement).where(DataRequirement.legacy_id.is_not(None)))}
    codes = set(db.session.scalars(db.select(DataRequirement.code)).all())
    version_map: dict[str, list] = {}
    for version in versions:
        version_map.setdefault(str(version["request_id"]), []).append(version)
    for row in rows:
        legacy_id = str(row["id"])
        current = existing.get(legacy_id)
        if current and not refresh:
            report["requestsSkipped"] += 1
            continue
        values = _request_values(row, project_ids)
        if current:
            for key, value in values.items():
                setattr(current, key, value)
            current.updated_by = actor_id
            item = current
        else:
            item = DataRequirement(
                code=_unique_code(legacy_id, codes, "DR"), legacy_id=legacy_id,
                created_by=actor_id, updated_by=actor_id, **values,
            )
            db.session.add(item)
            db.session.flush()
            report["requestsInserted"] += 1
        if item.deliveries:
            continue
        sql_rows = version_map.get(legacy_id, [])
        if not sql_rows and item.current_sql:
            sql_rows = [{"version": "v1", "sql_text": item.current_sql, "change_summary": "当前取数 SQL", "created_at": row["updated_at"]}]
        for index, version in enumerate(sorted(sql_rows, key=lambda entry: str(entry["version"])), 1):
            db.session.add(DataRequirementDelivery(
                requirement=item, sequence_no=index, delivery_type="sql", title=f"逻辑 SQL {version['version']}",
                status="completed", completed_at=_datetime(version["created_at"]) or utcnow(),
                sql_version=index, sql_code=str(version["sql_text"] or ""),
                result_note=str(version["change_summary"] or "个人工作台 SQL 版本"), created_by=actor_id,
            ))
            report["sqlVersions"] += 1
    db.session.flush()


def _request_values(row, project_ids: dict[str, str]) -> dict:
    status = REQUEST_STATUS.get(str(row["status"] or "pending"), "pending")
    requested_on = (_datetime(row["created_at"]) or utcnow()).date()
    completed = (_datetime(row["updated_at"]) or utcnow()).date() if status == "completed" else None
    purpose = str(row["purpose"] or "")
    caliber = str(row["caliber_notes"] or "")
    description = purpose if not caliber else f"{purpose}\n\n口径说明：{caliber}".strip()
    project_id = project_ids.get(str(row["related_project_id"] or ""))
    return {
        "title": str(row["title"] or "未命名数据需求")[:500],
        "description": description,
        "data_scope": str(row["scope"] or "未填写范围"),
        "requested_on": requested_on,
        "requester": str(row["requester"] or "未登记")[:128],
        "department": str(row["department"] or "未登记")[:128],
        "priority": "normal",
        "assignee": "",
        "status": status,
        "expected_date": _date(row["due_at"]),
        "completed_date": completed,
        "current_sql": str(row["sql_text"] or ""),
        "delivery_result": "已在个人工作台交付" if status == "completed" else "",
        "acceptance_note": "由个人工作台历史记录导入" if status == "completed" else "",
        "block_reason": "个人工作台已归档" if status == "cancelled" else str(row["next_action"] or ""),
        "progress": {"pending": 0, "processing": 40, "acceptance": 90, "completed": 100, "cancelled": 0}[status],
        "project_id": project_id,
        "project_name": "",
        "created_at": _datetime(row["created_at"]) or utcnow(),
        "updated_at": _datetime(row["updated_at"]) or utcnow(),
    }


def _unique_code(legacy_id: str, codes: set[str], prefix: str) -> str:
    candidate = legacy_id.strip()[:64] or f"{prefix}-{len(codes) + 1:04d}"
    if candidate not in codes:
        codes.add(candidate)
        return candidate
    suffix = 2
    while f"{candidate[:58]}-{suffix}" in codes:
        suffix += 1
    code = f"{candidate[:58]}-{suffix}"
    codes.add(code)
    return code


def _datetime(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    text = str(value).strip().replace("Z", "").replace("T", " ")
    for size, pattern in ((19, "%Y-%m-%d %H:%M:%S"), (16, "%Y-%m-%d %H:%M"), (10, "%Y-%m-%d")):
        try:
            parsed = datetime.strptime(text[:size], pattern)
            return parsed
        except ValueError:
            continue
    return None


def _date(value) -> date | None:
    parsed = _datetime(value)
    return parsed.date() if parsed else None
