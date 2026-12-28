from __future__ import annotations

import logging
import os
import threading
from datetime import date, datetime, timedelta

from flask import Flask

from app.common.audit import write_operation
from app.extensions import db
from app.models import ModelProject, ModelRunRecord, SysUser
from app.models.system import utcnow
from app.services import sync_bridge

logger = logging.getLogger(__name__)

_CYCLE_DAYS = {
    "每日": 1, "每天": 1, "日": 1, "daily": 1,
    "每周": 7, "周": 7, "weekly": 7,
    "每旬": 10, "旬": 10,
    "每月": 30, "月": 30, "monthly": 30,
    "每季": 90, "季": 90, "quarterly": 90,
}


def compute_next_run(project: ModelProject, from_time: datetime | None = None) -> datetime | None:
    """Advance next_run_at from run cycle. Cron is treated as advisory metadata for now."""
    moment = (from_time or utcnow()).replace(second=0, microsecond=0)
    cycle = (project.run_cycle or "").strip().lower()
    for key, days in _CYCLE_DAYS.items():
        if key.lower() in cycle or cycle == key.lower():
            return moment + timedelta(days=days)
    monitor = (project.monitor_cycle or "").strip().lower()
    for key, days in _CYCLE_DAYS.items():
        if key.lower() in monitor or monitor == key.lower():
            return moment + timedelta(days=days)
    if project.next_run_at and project.next_run_at > moment:
        return project.next_run_at
    # 按需 / 未知周期：启用调度时至少推进一天，避免同一分钟重复触发
    if project.schedule_enabled:
        return moment + timedelta(days=1)
    return None


def trigger_model_run(
    item: ModelProject,
    *,
    trigger: str,
    operator_name: str,
    operator_id: str | None = None,
    pipeline_id: int | None = None,
    biz_date: str | None = None,
) -> ModelRunRecord:
    now = utcnow()
    selected_pipeline = pipeline_id if pipeline_id is not None else item.sync_pipeline_id
    sync_run_id = None
    message = "执行请求已登记，等待任务执行器处理"
    status = "queued"
    log_text = ""
    if selected_pipeline:
        pipeline = sync_bridge.get_pipeline(selected_pipeline)
        if not biz_date:
            biz_date = (date.today() - timedelta(days=1)).isoformat()
        sync_run_id = sync_bridge.run_pipeline(selected_pipeline, biz_date)
        status = "running"
        message = f"已触发数据同步流水线「{pipeline.get('name') or selected_pipeline}」，业务日期 {biz_date}"
        log_text = f"syncPipelineId={selected_pipeline}\nsyncRunId={sync_run_id}\nbizDate={biz_date}"
        item.sync_pipeline_id = selected_pipeline
        item.last_run_at = now
        item.health_note = "流水线执行中"
    row = ModelRunRecord(
        project=item,
        run_code=f"RUN-{now:%Y%m%d%H%M%S}-{item.code[-3:]}",
        sql_version_id=item.latest_sql.id if item.latest_sql else None,
        started_at=now,
        trigger_type=trigger,
        status=status,
        operator_name=operator_name,
        message=message,
        log_text=log_text,
        sync_run_id=sync_run_id,
    )
    db.session.add(row)
    if operator_id:
        write_operation(operator_id, "execute", "model_project", item.id, {
            "runCode": row.run_code,
            "syncPipelineId": selected_pipeline,
            "syncRunId": sync_run_id,
            "trigger": trigger,
        })
    return row


def map_sync_status(status: str) -> str:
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


def apply_sync_run(item: ModelProject, row: ModelRunRecord, sync_run: dict) -> None:
    status = map_sync_status(str(sync_run.get("status") or ""))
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


def sync_pending_model_runs(limit: int = 50) -> dict:
    """Pull sync_bridge status for queued/running model runs and write back locally."""
    rows = db.session.scalars(
        db.select(ModelRunRecord).where(
            ModelRunRecord.sync_run_id.is_not(None),
            ModelRunRecord.status.in_(["queued", "running"]),
        ).order_by(ModelRunRecord.started_at.asc()).limit(limit)
    ).all()
    updated = []
    for row in rows:
        item = row.project
        if not item or item.deleted_at:
            continue
        try:
            sync_run = sync_bridge.get_run(row.sync_run_id)
            before = row.status
            apply_sync_run(item, row, sync_run)
            db.session.commit()
            if row.status != before or row.status in {"success", "failed", "cancelled"}:
                updated.append({
                    "runCode": row.run_code,
                    "status": row.status,
                    "syncRunId": row.sync_run_id,
                })
        except Exception:  # noqa: BLE001
            db.session.rollback()
            logger.exception("模型运行状态回写失败 %s", row.run_code)
    return {"pendingCount": len(rows), "updated": updated}


def dispatch_due_model_projects(limit: int = 20) -> dict:
    now = utcnow().replace(second=0, microsecond=0)
    stmt = (
        db.select(ModelProject).where(
            ModelProject.deleted_at.is_(None),
            ModelProject.schedule_enabled.is_(True),
            ModelProject.next_run_at.is_not(None),
            ModelProject.next_run_at <= now,
            ModelProject.status.notin_(["retired", "archived", "cancelled", "disabled"]),
        ).order_by(ModelProject.next_run_at.asc()).limit(limit)
    )
    # Multi-worker gunicorn: claim rows so two processes do not fire the same project.
    dialect = db.session.get_bind().dialect.name
    if dialect in {"mysql", "postgresql"}:
        stmt = stmt.with_for_update(skip_locked=True)
    due = db.session.scalars(stmt).all()
    system_user = db.session.scalar(db.select(SysUser).where(SysUser.username == "system_migration"))
    operator_name = system_user.name if system_user else "系统调度"
    operator_id = system_user.id if system_user else None
    launched = []
    for item in due:
        claimed_next = compute_next_run(item, now)
        try:
            # Advance schedule first so concurrent workers skip this due slot.
            item.next_run_at = claimed_next
            db.session.commit()
            row = trigger_model_run(
                item,
                trigger="自动调度",
                operator_name=operator_name,
                operator_id=operator_id,
            )
            item.last_run_at = item.last_run_at or now
            db.session.commit()
            launched.append({
                "projectId": item.id,
                "code": item.code,
                "runCode": row.run_code,
                "syncRunId": row.sync_run_id,
                "nextRunAt": item.next_run_at.isoformat(sep=" ", timespec="minutes") if item.next_run_at else "",
            })
        except Exception as error:  # noqa: BLE001 - keep dispatcher resilient
            db.session.rollback()
            logger.exception("模型自动调度失败 %s", item.code)
            launched.append({"projectId": item.id, "code": item.code, "error": str(error)})
    return {"checkedAt": now.isoformat(), "dueCount": len(due), "launched": launched}


def register_model_scheduler(app: Flask) -> None:
    if app.config.get("TESTING"):
        return
    if os.environ.get("MODEL_SCHEDULER_ENABLED", "true").lower() in {"0", "false", "no"}:
        return
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return
    interval = max(30, int(os.environ.get("MODEL_SCHEDULER_INTERVAL_SECONDS", "60")))

    def loop() -> None:
        while True:
            try:
                with app.app_context():
                    sync_result = sync_pending_model_runs()
                    if sync_result["updated"]:
                        logger.info("模型运行状态回写：%s", sync_result)
                    result = dispatch_due_model_projects()
                    if result["launched"]:
                        logger.info("模型自动调度完成：%s", result)
            except Exception:
                logger.exception("模型自动调度轮询失败")
            threading.Event().wait(interval)

    threading.Thread(target=loop, name="model-scheduler", daemon=True).start()
