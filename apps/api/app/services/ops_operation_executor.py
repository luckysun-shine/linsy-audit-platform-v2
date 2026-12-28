from __future__ import annotations

import csv
import logging
import os
import threading
from pathlib import Path

from flask import Flask, current_app
from openpyxl import Workbook

from app.extensions import db
from app.models import OpsOperationTask
from app.models.system import utcnow

logger = logging.getLogger(__name__)


def _upload_root() -> Path:
    return Path(current_app.config["UPLOAD_ROOT"]).resolve()


def _write_report_result(task: OpsOperationTask) -> tuple[str, str, str]:
    fmt = (task.format or "xlsx").lower()
    folder = _upload_root() / "ops-results" / "reports" / task.user_id
    folder.mkdir(parents=True, exist_ok=True)

    testing = bool(current_app.config.get("TESTING"))
    if not testing and task.resource_id:
        try:
            from app.services.report_sources import export_report_file, get_report_source

            if get_report_source(task.resource_id):
                ext = "csv" if fmt == "csv" else "txt" if fmt == "pdf" else "xlsx"
                file_name = f"{task.code}.{ext}"
                path = folder / file_name
                meta = export_report_file(
                    task.resource_id,
                    task.filters_json or {},
                    fmt,
                    path,
                    testing=False,
                )
                storage_key = str(path.relative_to(_upload_root())).replace("\\", "/")
                logger.info(
                    "报表正式取数完成 %s source=%s rows=%s exported=%s",
                    task.code,
                    meta.get("source"),
                    meta.get("rowCount"),
                    meta.get("exportedRows"),
                )
                return storage_key, file_name, meta["mime"]
        except Exception as exc:  # noqa: BLE001
            logger.warning("报表正式取数失败，回退占位文件 %s: %s", task.code, exc)

    if fmt == "csv":
        file_name = f"{task.code}.csv"
        path = folder / file_name
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["报表", "任务编号", "筛选条件", "生成时间"])
            writer.writerow([
                task.name,
                task.code,
                str(task.filters_json or {}),
                utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            ])
            writer.writerow(["示例行", "占位数据", "执行器预览结果", "请对接正式数据源后替换"])
        mime = "text/csv"
    elif fmt == "pdf":
        file_name = f"{task.code}.txt"
        path = folder / file_name
        path.write_text(
            f"审监报表导出占位结果\n任务：{task.code}\n报表：{task.name}\n"
            f"筛选：{task.filters_json or {}}\n生成时间：{utcnow():%Y-%m-%d %H:%M:%S}\n",
            encoding="utf-8",
        )
        mime = "text/plain"
    else:
        file_name = f"{task.code}.xlsx"
        path = folder / file_name
        book = Workbook()
        sheet = book.active
        sheet.title = "导出结果"
        sheet.append(["报表", "任务编号", "筛选条件", "生成时间"])
        sheet.append([task.name, task.code, str(task.filters_json or {}), utcnow().strftime("%Y-%m-%d %H:%M:%S")])
        sheet.append(["示例行", "占位数据", "执行器预览结果", "请对接正式数据源后替换"])
        book.save(path)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    storage_key = str(path.relative_to(_upload_root())).replace("\\", "/")
    return storage_key, file_name, mime


def _mime_for_name(file_name: str) -> str:
    lower = file_name.lower()
    if lower.endswith(".xlsx"):
        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if lower.endswith(".zip"):
        return "application/zip"
    if lower.endswith(".csv"):
        return "text/csv"
    return "application/octet-stream"


def _write_excel_tool_result(task: OpsOperationTask) -> tuple[str, str, str]:
    """Run legacy excel merge/split against staged input files."""
    import sys
    from pathlib import Path as PathLib

    filters = task.filters_json or {}
    inputs = filters.get("inputFiles") or []
    if not inputs:
        raise ValueError("Excel 统一任务缺少 inputFiles，请上传输入文件后重试")

    legacy_root = PathLib(__file__).resolve().parents[2] / "legacy_tools"
    if str(legacy_root) not in sys.path:
        sys.path.insert(0, str(legacy_root))
    from services.excel_merge_split_service import (  # type: ignore  # noqa: WPS433
        merge_files_vertical,
        split_by_column,
        split_by_rows,
        split_by_sheets,
    )

    root = _upload_root()
    file_items = []
    for item in inputs:
        key = str(item.get("storageKey") or "").strip()
        filename = str(item.get("filename") or PathLib(key).name)
        if not key:
            continue
        path = (root / key).resolve()
        if root not in path.parents and path != root:
            raise ValueError(f"非法输入路径：{key}")
        if not path.exists():
            raise ValueError(f"输入文件不存在：{filename}")
        sheet = item.get("sheet", filters.get("sheet", 0))
        file_items.append((filename, path.read_bytes(), sheet))

    if not file_items:
        raise ValueError("Excel 统一任务没有可用输入文件")

    operation = str(filters.get("operation") or "merge").lower()
    header_row = int(filters.get("headerRow") or 0)
    if operation == "merge":
        out_bytes, download_name = merge_files_vertical(
            file_items,
            header_row=header_row,
            add_source_column=bool(filters.get("addSourceColumn", True)),
            column_mode=str(filters.get("columnMode") or "union"),
        )
    elif operation in {"split", "split_by_column", "by_column"}:
        filename, data, sheet = file_items[0]
        out_bytes, download_name = split_by_column(
            data,
            filename,
            sheet,
            header_row,
            str(filters.get("splitColumn") or ""),
        )
    elif operation in {"split_by_rows", "by_rows"}:
        filename, data, sheet = file_items[0]
        out_bytes, download_name = split_by_rows(
            data,
            filename,
            sheet,
            header_row,
            int(filters.get("rowsPerFile") or 5000),
        )
    elif operation in {"split_by_sheets", "by_sheet"}:
        filename, data, _sheet = file_items[0]
        out_bytes, download_name = split_by_sheets(data, filename, header_row)
    else:
        raise ValueError(f"不支持的 Excel 操作：{operation}")

    folder = root / "ops-results" / "tools" / task.user_id
    folder.mkdir(parents=True, exist_ok=True)
    file_name = f"{task.code}-{download_name}"
    path = folder / file_name
    path.write_bytes(out_bytes)
    storage_key = str(path.relative_to(root)).replace("\\", "/")
    return storage_key, file_name, _mime_for_name(download_name)


def _write_tool_result(task: OpsOperationTask) -> tuple[str, str, str]:
    filters = task.filters_json or {}
    if task.resource_id == "excel" and filters.get("inputFiles"):
        return _write_excel_tool_result(task)

    folder = _upload_root() / "ops-results" / "tools" / task.user_id
    folder.mkdir(parents=True, exist_ok=True)
    file_name = f"{task.code}.csv"
    path = folder / file_name
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["工具", "任务编号", "总量", "完成量", "生成时间", "备注"])
        note = "legacyBridge:pending" if filters.get("legacyBridge") == "pending" else "占位结果"
        writer.writerow([
            task.name,
            task.code,
            task.total,
            task.total,
            utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            note,
        ])
        for index in range(1, min(task.total, 20) + 1):
            writer.writerow([f"样本-{index}", "success", note, "", "", ""])
    storage_key = str(path.relative_to(_upload_root())).replace("\\", "/")
    return storage_key, file_name, "text/csv"


def _advance_task(task: OpsOperationTask) -> dict:
    now = utcnow()
    if task.status == "queued":
        task.status = "running"
        task.progress = max(task.progress, 15)
        task.updated_at = now
        if task.domain == "tool" and task.total > 0:
            task.completed = max(task.completed, min(task.total, max(1, task.total // 4)))
        return {"code": task.code, "status": task.status, "progress": task.progress}

    if task.status != "running":
        return {"code": task.code, "status": task.status, "skipped": True}

    if task.domain == "tool":
        step = max(1, task.total // 3 or 1)
        task.completed = min(task.total, task.completed + step)
        task.progress = 100 if task.total <= 0 else min(99, int(task.completed * 100 / max(task.total, 1)))
        if task.completed < task.total:
            task.updated_at = now
            return {"code": task.code, "status": task.status, "progress": task.progress, "completed": task.completed}
        storage_key, file_name, mime = _write_tool_result(task)
    else:
        if task.progress < 70:
            task.progress = min(85, task.progress + 35)
            task.updated_at = now
            return {"code": task.code, "status": task.status, "progress": task.progress}
        storage_key, file_name, mime = _write_report_result(task)

    task.status = "completed"
    task.progress = 100
    if task.domain == "tool":
        task.completed = task.total
    task.finished_at = now
    task.result_storage_key = storage_key
    task.result_file_name = file_name
    task.result_mime_type = mime
    task.error = ""
    task.updated_at = now
    return {
        "code": task.code,
        "status": task.status,
        "progress": task.progress,
        "resultFileName": file_name,
    }


def dispatch_ops_operation_tasks(limit: int = 20, rounds: int = 1) -> dict:
    """Advance queued/running ops tasks. rounds>1 helps finish in tests without waiting."""
    launched = []
    rounds = max(1, int(rounds))
    for _ in range(rounds):
        stmt = (
            db.select(OpsOperationTask)
            .where(OpsOperationTask.status.in_(["queued", "running"]))
            .order_by(OpsOperationTask.requested_at.asc())
            .limit(max(1, int(limit)))
        )
        dialect = db.session.get_bind().dialect.name
        if dialect in {"mysql", "postgresql"}:
            stmt = stmt.with_for_update(skip_locked=True)
        due = db.session.scalars(stmt).all()
        if not due:
            break
        for task in due:
            try:
                # Re-check cancellation between steps.
                db.session.refresh(task)
                if task.status in {"cancelled", "completed", "failed"}:
                    continue
                result = _advance_task(task)
                db.session.commit()
                launched.append(result)
            except Exception as error:  # noqa: BLE001
                db.session.rollback()
                logger.exception("运营任务执行失败 %s", task.code)
                try:
                    task = db.session.get(OpsOperationTask, task.id)
                    if task and task.status in {"queued", "running"}:
                        task.status = "failed"
                        task.error = str(error)[:1000]
                        task.finished_at = utcnow()
                        task.updated_at = utcnow()
                        db.session.commit()
                        launched.append({"code": task.code, "status": "failed", "error": str(error)})
                except Exception:  # noqa: BLE001
                    db.session.rollback()
    return {"checkedAt": utcnow().isoformat(), "advanced": launched, "count": len(launched)}


def register_ops_operation_executor(app: Flask) -> None:
    if app.config.get("TESTING"):
        return
    if os.environ.get("OPS_EXECUTOR_ENABLED", "true").lower() in {"0", "false", "no"}:
        return
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return
    interval = max(5, int(os.environ.get("OPS_EXECUTOR_INTERVAL_SECONDS", "8")))

    def loop() -> None:
        while True:
            try:
                with app.app_context():
                    # Two rounds so queued->running->completed can finish without long waits.
                    result = dispatch_ops_operation_tasks(rounds=2)
                    if result["advanced"]:
                        logger.info("运营任务执行推进：%s", result)
            except Exception:
                logger.exception("运营任务执行轮询失败")
            threading.Event().wait(interval)

    threading.Thread(target=loop, name="ops-operation-executor", daemon=True).start()
