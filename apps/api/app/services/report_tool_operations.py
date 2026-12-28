from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from typing import Any

from app.common.errors import AppError
from app.extensions import db
from app.models import OpsOperationTask, OpsSubscription
from app.models.system import utcnow


REPORTS = [
    {"id": "purchase-bom-change", "name": "采购物料BOM版本变化提示", "category": "供应链", "owner": "生豪", "batch": "RPT-B01", "priority": "P0", "status": "ready", "subscribed": True, "lastUsedAt": "2026-11-09 17:30", "accessCount": 132},
    {"id": "employee-attendance", "name": "员工全面考勤报表", "category": "人事考勤", "owner": "审监平台", "batch": "RPT-B01", "priority": "P0", "status": "ready", "subscribed": True, "lastUsedAt": "2026-11-10 09:18", "accessCount": 286},
    {"id": "product-margin", "name": "产品及渠道毛利监管报表", "category": "渠道销售", "owner": "数字化支持组", "batch": "RPT-B01", "priority": "P0", "status": "reconciling", "subscribed": True, "lastUsedAt": "2026-11-10 10:26", "accessCount": 408},
    {"id": "dealer-lead", "name": "经销商引流监管报表", "category": "渠道销售", "owner": "监察组", "batch": "RPT-B01", "priority": "P0", "status": "ready", "subscribed": False, "lastUsedAt": "2026-11-10 08:42", "accessCount": 198},
    {"id": "employee-outing", "name": "员工外出统计表", "category": "人事考勤", "owner": "审监平台", "batch": "RPT-B02", "priority": "P1", "status": "ready", "subscribed": False, "lastUsedAt": "2026-11-08 14:22", "accessCount": 97},
    {"id": "vehicle-presence", "name": "林氏总部在场车辆统计", "category": "人事考勤", "owner": "数字化支持组", "batch": "RPT-B02", "priority": "P1", "status": "ready", "subscribed": False, "lastUsedAt": "2026-11-07 12:05", "accessCount": 64},
    {"id": "flexible-office", "name": "员工弹性办公详情报表", "category": "人事考勤", "owner": "审计组", "batch": "RPT-B02", "priority": "P1", "status": "reconciling", "subscribed": False, "lastUsedAt": "2026-11-06 16:30", "accessCount": 78},
    {"id": "employee-makeup-exception", "name": "员工补卡异常报表", "category": "人事考勤", "owner": "审计组", "batch": "RPT-B02", "priority": "P1", "status": "ready", "subscribed": False, "lastUsedAt": "2026-11-05 11:20", "accessCount": 51},
    {"id": "dealer-private-outlet", "name": "经销商私设网点及导单报表", "category": "渠道销售", "owner": "监察组", "batch": "RPT-B03", "priority": "P2", "status": "scheduled", "subscribed": False, "lastUsedAt": "2026-11-02 16:05", "accessCount": 42},
    {"id": "dealer-aftersale-transfer", "name": "经销商售后转移监管报表", "category": "渠道销售", "owner": "监察组", "batch": "RPT-B03", "priority": "P2", "status": "scheduled", "subscribed": False, "lastUsedAt": "2026-10-29 15:40", "accessCount": 38},
    {"id": "travel-compliance", "name": "全员差旅监管台账", "category": "员工行为", "owner": "监察组", "batch": "RPT-B04", "priority": "P0", "status": "ready", "subscribed": True, "lastUsedAt": "2026-12-08 18:00", "accessCount": 12},
]

REPORT_BATCHES = [
    {"code": "RPT-B01", "name": "首批高频监管报表", "scope": 4, "ready": 3, "status": "acceptance", "targetDate": "2026-11-14", "traffic": 72},
    {"code": "RPT-B02", "name": "人事与办公专题", "scope": 4, "ready": 3, "status": "reconciling", "targetDate": "2026-11-18", "traffic": 28},
    {"code": "RPT-B03", "name": "经销商专项监管", "scope": 2, "ready": 0, "status": "scheduled", "targetDate": "2026-11-22", "traffic": 0},
    {"code": "RPT-B04", "name": "员工行为差旅专题", "scope": 1, "ready": 1, "status": "acceptance", "targetDate": "2026-12-09", "traffic": 40},
]

REPORT_RUNS = [
    {"code": "RPT-20261110-006", "reportId": "product-margin", "name": "产品及渠道毛利监管报表", "kind": "export", "format": "xlsx", "status": "running", "progress": 68, "filters": {"month": "2026-10", "channel": "全部渠道"}, "requestedAt": "2026-11-10 10:26", "finishedAt": "", "retentionUntil": "2026-11-17 10:26", "operator": "林智远", "error": ""},
    {"code": "RPT-20261110-005", "reportId": "employee-attendance", "name": "员工全面考勤报表", "kind": "export", "format": "xlsx", "status": "completed", "progress": 100, "filters": {"month": "2026-10", "department": "全公司"}, "requestedAt": "2026-11-10 09:18", "finishedAt": "2026-11-10 09:21", "retentionUntil": "2026-11-17 09:21", "operator": "何静", "error": ""},
    {"code": "RPT-20261102-011", "reportId": "dealer-private-outlet", "name": "经销商私设网点及导单报表", "kind": "export", "format": "xlsx", "status": "failed", "progress": 32, "filters": {"period": "近6个月", "risk": "高风险"}, "requestedAt": "2026-11-02 16:05", "finishedAt": "2026-11-02 16:07", "retentionUntil": "", "operator": "嫣嫣", "error": "旧口径字段映射缺失"},
]

TOOLS = [
    {"id": "ip", "name": "IP 地址归属地查询", "path": "/tools/ip-query", "category": "数据查询", "subscribed": True, "status": "available", "quota": {"daily": 5000, "used": 1280, "remaining": 3720}, "retentionDays": 7, "inputModes": ["manual", "xlsx", "csv"]},
    {"id": "ps", "name": "图片 PS 篡改验证", "path": "/tools/ps-check", "category": "图像取证", "subscribed": True, "status": "available", "quota": {"daily": 200, "used": 46, "remaining": 154}, "retentionDays": 7, "inputModes": ["image", "folder"]},
    {"id": "competitor", "name": "门店周边竞品分析", "path": "/tools/competitor-analysis", "category": "经营分析", "subscribed": False, "status": "available", "quota": {"daily": 500, "used": 72, "remaining": 428}, "retentionDays": 14, "inputModes": ["xlsx", "csv"]},
    {"id": "invoice", "name": "发票真伪与红冲查验", "path": "/tools/invoice-red-check", "category": "数据核验", "subscribed": False, "status": "available", "quota": {"daily": 1000, "used": 326, "remaining": 674}, "retentionDays": 30, "inputModes": ["image", "pdf", "folder"]},
    {"id": "excel", "name": "Excel 表格整合/拆分", "path": "/tools/excel", "category": "数据整理", "subscribed": False, "status": "available", "quota": {"daily": 200, "used": 0, "remaining": 200}, "retentionDays": 7, "inputModes": ["xlsx", "csv"]},
]

TOOL_TASKS = [
    {"code": "TL-20261110-018", "toolId": "invoice", "name": "发票真伪与红冲查验", "status": "running", "progress": 74, "total": 120, "completed": 89, "createdAt": "2026-11-10 10:12", "finishedAt": "", "retentionUntil": "2026-12-10 10:12", "operator": "林智远", "error": ""},
    {"code": "TL-20261110-016", "toolId": "ip", "name": "IP 地址归属地查询", "status": "completed", "progress": 100, "total": 860, "completed": 860, "createdAt": "2026-11-10 09:20", "finishedAt": "2026-11-10 09:22", "retentionUntil": "2026-11-17 09:22", "operator": "阿元", "error": ""},
    {"code": "TL-20261109-031", "toolId": "ps", "name": "图片 PS 篡改验证", "status": "failed", "progress": 40, "total": 30, "completed": 12, "createdAt": "2026-11-09 16:45", "finishedAt": "2026-11-09 16:47", "retentionUntil": "2026-11-16 16:47", "operator": "生豪", "error": "3 个文件格式无法识别"},
]


class ReportToolOperationsService:
    def __init__(self, user: Any):
        self.user = user

    @staticmethod
    def _find(rows: list[dict], value: str, label: str) -> dict:
        row = next((item for item in rows if item.get("id") == value or item.get("code") == value), None)
        if not row:
            raise AppError("NOT_FOUND", f"{label}不存在", 404)
        return deepcopy(row)

    @staticmethod
    def _preview(record: dict) -> dict:
        return {"persisted": False, "migrationPending": True, **record}

    def _subscription_map(self, resource_type: str) -> dict[str, bool]:
        user_id = getattr(self.user, "id", None)
        if not user_id:
            return {}
        rows = db.session.scalars(
            db.select(OpsSubscription).where(
                OpsSubscription.user_id == user_id,
                OpsSubscription.resource_type == resource_type,
            )
        ).all()
        return {row.resource_id: bool(row.enabled) for row in rows}

    def _apply_subscriptions(self, catalog: list[dict], resource_type: str) -> list[dict]:
        stored = self._subscription_map(resource_type)
        for item in catalog:
            if item["id"] in stored:
                item["subscribed"] = stored[item["id"]]
        return catalog

    def _upsert_subscription(self, resource_type: str, resource_id: str, enabled: bool) -> OpsSubscription:
        user_id = getattr(self.user, "id", None)
        if not user_id:
            raise AppError("UNAUTHORIZED", "当前用户无效", 401)
        row = db.session.scalar(
            db.select(OpsSubscription).where(
                OpsSubscription.user_id == user_id,
                OpsSubscription.resource_type == resource_type,
                OpsSubscription.resource_id == resource_id,
            )
        )
        now = utcnow()
        if row:
            row.enabled = enabled
            row.updated_at = now
        else:
            row = OpsSubscription(
                user_id=user_id,
                resource_type=resource_type,
                resource_id=resource_id,
                enabled=enabled,
                created_at=now,
                updated_at=now,
            )
            db.session.add(row)
        db.session.commit()
        return row

    def _list_tasks(self, domain: str) -> list[dict]:
        user_id = getattr(self.user, "id", None)
        if not user_id:
            return []
        rows = db.session.scalars(
            db.select(OpsOperationTask).where(
                OpsOperationTask.user_id == user_id,
                OpsOperationTask.domain == domain,
            ).order_by(OpsOperationTask.requested_at.desc())
        ).all()
        return [row.to_api_dict() for row in rows]

    def _merge_task_feed(self, domain: str, samples: list[dict]) -> list[dict]:
        persisted = self._list_tasks(domain)
        # Once the user has any DB-backed tasks, do not mix static sample rows.
        if persisted:
            return persisted
        return deepcopy(samples)

    def _create_task(
        self,
        *,
        domain: str,
        resource_id: str,
        name: str,
        kind: str,
        status: str = "queued",
        progress: int = 0,
        format_name: str = "",
        filters: dict | None = None,
        total: int = 0,
        completed: int = 0,
        retention_days: int = 7,
    ) -> OpsOperationTask:
        user_id = getattr(self.user, "id", None)
        if not user_id:
            raise AppError("UNAUTHORIZED", "当前用户无效", 401)
        now = utcnow()
        prefix = "RPT" if domain == "report" else "TL"
        code = f"{prefix}-{now:%Y%m%d%H%M%S}-{resource_id[:8]}"
        # Avoid rare same-second collisions.
        if db.session.scalar(db.select(OpsOperationTask).where(OpsOperationTask.code == code)):
            code = f"{prefix}-{now:%Y%m%d%H%M%S%f}-{resource_id[:6]}"
        row = OpsOperationTask(
            user_id=user_id,
            domain=domain,
            code=code,
            resource_id=resource_id,
            name=name,
            kind=kind,
            format=format_name or "",
            status=status,
            progress=progress,
            total=total,
            completed=completed,
            filters_json=filters or {},
            requested_at=now,
            finished_at=None,
            retention_until=now + timedelta(days=retention_days),
            operator_name=getattr(self.user, "name", "") or "当前用户",
            error="",
            created_at=now,
            updated_at=now,
        )
        db.session.add(row)
        db.session.commit()
        return row

    def _get_task(self, code: str, domain: str | None = None) -> OpsOperationTask | None:
        stmt = db.select(OpsOperationTask).where(OpsOperationTask.code == code)
        if domain:
            stmt = stmt.where(OpsOperationTask.domain == domain)
        return db.session.scalar(stmt)

    def _tool_quota(self, tool: dict) -> dict:
        """Daily quota remaining based on persisted tool task totals for current user."""
        daily = int(tool["quota"]["daily"])
        user_id = getattr(self.user, "id", None)
        used = 0
        if user_id:
            today = utcnow().date()
            rows = db.session.scalars(
                db.select(OpsOperationTask).where(
                    OpsOperationTask.user_id == user_id,
                    OpsOperationTask.domain == "tool",
                    OpsOperationTask.resource_id == tool["id"],
                    OpsOperationTask.status.notin_(["cancelled"]),
                )
            ).all()
            used = sum(
                int(row.total or 0)
                for row in rows
                if row.requested_at and row.requested_at.date() == today
            )
        remaining = max(0, daily - used)
        return {"daily": daily, "used": used, "remaining": remaining}

    def report_workspace(self) -> dict:
        reports = self._apply_subscriptions(deepcopy(REPORTS), "report")
        for item in reports:
            item["reconciliation"] = {
                "filters": "passed",
                "count": "passed",
                "amount": "passed" if item["id"] != "product-margin" else "review",
                "export": "passed",
            }
        runs = self._merge_task_feed("report", REPORT_RUNS)
        return self._preview({
            "source": "legacy-report-center",
            "subscriptionPersisted": True,
            "taskPersisted": True,
            "catalog": reports,
            "batches": deepcopy(REPORT_BATCHES),
            "runs": runs,
            "subscriptions": [item["id"] for item in reports if item["subscribed"]],
            "summary": {
                "total": len(reports),
                "ready": sum(item["status"] == "ready" for item in reports),
                "reconciling": sum(item["status"] == "reconciling" for item in reports),
                "running": sum(item["status"] == "running" for item in runs),
            },
        })

    def report_subscription(self, report_id: str, data: dict) -> dict:
        report = self._find(REPORTS, report_id, "报表")
        enabled = data.get("enabled")
        if not isinstance(enabled, bool):
            raise AppError("VALIDATION_ERROR", "enabled 必须为布尔值", 422)
        self._upsert_subscription("report", report_id, enabled)
        report["subscribed"] = enabled
        return {
            "persisted": True,
            "subscriptionPersisted": True,
            "migrationPending": True,
            "reportId": report_id,
            "enabled": enabled,
            "report": report,
        }

    def run_report(self, report_id: str, data: dict) -> dict:
        report = self._find(REPORTS, report_id, "报表")
        filters = data.get("filters", {})
        if not isinstance(filters, dict):
            raise AppError("VALIDATION_ERROR", "filters 必须为对象", 422)

        testing = False
        try:
            from flask import current_app, has_app_context
            if has_app_context():
                testing = bool(current_app.config.get("TESTING"))
        except Exception:  # noqa: BLE001
            testing = False

        from app.services.report_sources import query_report

        live = query_report(report_id, filters, limit=50, testing=testing)
        if live.get("available"):
            return {
                "persisted": True,
                "sourceLive": True,
                "migrationPending": False,
                "reportId": report_id,
                "name": report["name"],
                "status": "previewed",
                "filters": filters,
                "rowCount": live["total"],
                "previewRows": live["rows"],
                "columns": live.get("columns") or [],
                "source": live.get("source") or "",
                "reconciliation": {
                    "filterContract": "matched",
                    "countVariance": 0,
                    "amountVariance": 0,
                },
            }

        return self._preview({
            "reportId": report_id,
            "name": report["name"],
            "status": "previewed",
            "filters": filters,
            "rowCount": 286 if report_id == "purchase-bom-change" else 1280,
            "sourceLive": False,
            "sourceUnavailableReason": live.get("reason") or "fallback",
            "reconciliation": {"filterContract": "matched", "countVariance": 0, "amountVariance": 0},
        })

    def export_report(self, report_id: str, data: dict) -> dict:
        report = self._find(REPORTS, report_id, "报表")
        format_name = str(data.get("format") or "xlsx").lower()
        if format_name not in {"xlsx", "csv", "pdf"}:
            raise AppError("VALIDATION_ERROR", "导出格式仅支持 xlsx、csv 或 pdf", 422)
        filters = data.get("filters") or {}
        if filters and not isinstance(filters, dict):
            raise AppError("VALIDATION_ERROR", "filters 必须为对象", 422)
        row = self._create_task(
            domain="report",
            resource_id=report_id,
            name=report["name"],
            kind="export",
            format_name=format_name,
            filters=filters if isinstance(filters, dict) else {},
            retention_days=7,
        )
        return {
            "persisted": True,
            "taskPersisted": True,
            "migrationPending": True,
            "task": row.to_api_dict(),
        }

    def report_task_action(self, code: str, action: str) -> dict:
        row = self._get_task(code, "report")
        if row:
            if action == "cancel" and row.status not in {"queued", "running"}:
                raise AppError("INVALID_STATE", "仅排队或运行中的任务可以取消", 409)
            if action == "retry" and row.status != "failed":
                raise AppError("INVALID_STATE", "仅失败任务可以重试", 409)
            if action == "cancel":
                row.status = "cancelled"
                row.finished_at = row.finished_at or utcnow()
            else:
                row.status = "queued"
                row.progress = 0
                row.error = ""
                row.finished_at = None
                row.result_storage_key = ""
                row.result_file_name = ""
                row.result_mime_type = ""
            row.updated_at = utcnow()
            db.session.commit()
            return {"persisted": True, "taskPersisted": True, "migrationPending": True, "task": row.to_api_dict(), "action": action}

        task = self._find(REPORT_RUNS, code, "报表任务")
        if action == "cancel" and task["status"] != "running":
            raise AppError("INVALID_STATE", "仅运行中的任务可以取消", 409)
        if action == "retry" and task["status"] != "failed":
            raise AppError("INVALID_STATE", "仅失败任务可以重试", 409)
        task["status"], task["progress"] = (("cancelled", task["progress"]) if action == "cancel" else ("queued", 0))
        task["error"] = ""
        return self._preview({"task": task, "action": action})

    def tool_workspace(self) -> dict:
        tools = self._apply_subscriptions(deepcopy(TOOLS), "tool")
        for item in tools:
            item["quota"] = self._tool_quota(item)
        tasks = self._merge_task_feed("tool", TOOL_TASKS)
        return self._preview({
            "source": "legacy-audit-tools",
            "subscriptionPersisted": True,
            "taskPersisted": True,
            "catalog": tools,
            "tasks": tasks,
            "subscriptions": [item["id"] for item in tools if item["subscribed"]],
            "summary": {
                "tools": len(tools),
                "running": sum(item["status"] == "running" for item in tasks),
                "failed": sum(item["status"] == "failed" for item in tasks),
                "usedToday": sum(item["quota"]["used"] for item in tools),
            },
        })

    def tool_subscription(self, tool_id: str, data: dict) -> dict:
        tool = self._find(TOOLS, tool_id, "工具")
        enabled = data.get("enabled")
        if not isinstance(enabled, bool):
            raise AppError("VALIDATION_ERROR", "enabled 必须为布尔值", 422)
        self._upsert_subscription("tool", tool_id, enabled)
        tool["subscribed"] = enabled
        return {
            "persisted": True,
            "subscriptionPersisted": True,
            "migrationPending": True,
            "toolId": tool_id,
            "enabled": enabled,
            "tool": tool,
        }

    def create_tool_task(self, tool_id: str, data: dict, files: list | None = None) -> dict:
        from pathlib import Path
        from flask import current_app

        tool = self._find(TOOLS, tool_id, "工具")
        total = data.get("total", 1)
        if not isinstance(total, int) or total < 1:
            raise AppError("VALIDATION_ERROR", "total 必须为大于 0 的整数", 422)
        filters = data.get("filters") if isinstance(data.get("filters"), dict) else {}
        # Non-excel tools keep legacy execution; unified task is progress placeholder.
        if tool_id != "excel":
            filters = {**filters, "legacyBridge": filters.get("legacyBridge") or "pending"}
        elif not filters.get("operation"):
            filters = {**filters, "operation": "merge"}
        quota = self._tool_quota(tool)
        if total > quota["remaining"]:
            raise AppError("QUOTA_EXCEEDED", "本次任务数量超过今日剩余额度", 409, {"remaining": quota["remaining"]})
        row = self._create_task(
            domain="tool",
            resource_id=tool_id,
            name=tool["name"],
            kind="tool",
            total=total,
            completed=0,
            filters=filters,
            retention_days=int(tool.get("retentionDays") or 7),
        )
        staged: list[dict] = []
        if tool_id == "excel" and files:
            root = Path(current_app.config["UPLOAD_ROOT"]).resolve()
            folder = root / "ops-inputs" / "tools" / row.user_id / row.code
            folder.mkdir(parents=True, exist_ok=True)
            for index, storage in enumerate(files):
                if not storage or not getattr(storage, "filename", None):
                    continue
                original = Path(str(storage.filename).replace("\\", "/")).name
                suffix = Path(original).suffix.lower() or ".bin"
                key = f"ops-inputs/tools/{row.user_id}/{row.code}/{index:02d}{suffix}"
                target = (root / key).resolve()
                if root not in target.parents and target != root:
                    raise AppError("INVALID_FILE_PATH", "输入文件路径无效", 400)
                content = storage.read()
                target.write_bytes(content)
                staged.append({"storageKey": key, "filename": original, "size": len(content)})
            if staged:
                merged = dict(row.filters_json or {})
                merged["inputFiles"] = staged
                row.filters_json = merged
                db.session.commit()
        quota = self._tool_quota(tool)
        return {
            "persisted": True,
            "taskPersisted": True,
            "migrationPending": True,
            "task": row.to_api_dict(),
            "quota": quota,
            "stagedInputs": len(staged),
        }

    def tool_task_action(self, code: str, action: str) -> dict:
        row = self._get_task(code, "tool")
        if row:
            if action == "cancel" and row.status not in {"queued", "running"}:
                raise AppError("INVALID_STATE", "仅排队或运行中的任务可以取消", 409)
            if action == "retry" and row.status != "failed":
                raise AppError("INVALID_STATE", "仅失败任务可以重试", 409)
            if action == "cancel":
                row.status = "cancelled"
                row.finished_at = row.finished_at or utcnow()
            else:
                row.status = "queued"
                row.progress = 0
                row.error = ""
                row.finished_at = None
                row.result_storage_key = ""
                row.result_file_name = ""
                row.result_mime_type = ""
            row.updated_at = utcnow()
            db.session.commit()
            return {"persisted": True, "taskPersisted": True, "migrationPending": True, "task": row.to_api_dict(), "action": action}

        task = self._find(TOOL_TASKS, code, "工具任务")
        if action == "cancel" and task["status"] != "running":
            raise AppError("INVALID_STATE", "仅运行中的任务可以取消", 409)
        if action == "retry" and task["status"] != "failed":
            raise AppError("INVALID_STATE", "仅失败任务可以重试", 409)
        task["status"], task["progress"] = (("cancelled", task["progress"]) if action == "cancel" else ("queued", 0))
        task["error"] = ""
        return self._preview({"task": task, "action": action})
