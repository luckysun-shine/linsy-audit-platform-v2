from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from typing import Any

from app.common.errors import AppError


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

    def report_workspace(self) -> dict:
        reports = deepcopy(REPORTS)
        for item in reports:
            item["reconciliation"] = {"filters": "passed", "count": "passed", "amount": "passed" if item["id"] != "product-margin" else "review", "export": "passed"}
        return self._preview({"source": "legacy-report-center", "catalog": reports, "batches": deepcopy(REPORT_BATCHES), "runs": deepcopy(REPORT_RUNS), "subscriptions": [item["id"] for item in reports if item["subscribed"]], "summary": {"total": len(reports), "ready": sum(item["status"] == "ready" for item in reports), "reconciling": sum(item["status"] == "reconciling" for item in reports), "running": sum(item["status"] == "running" for item in REPORT_RUNS)}})

    def report_subscription(self, report_id: str, data: dict) -> dict:
        report = self._find(REPORTS, report_id, "报表")
        enabled = data.get("enabled")
        if not isinstance(enabled, bool):
            raise AppError("VALIDATION_ERROR", "enabled 必须为布尔值", 422)
        return self._preview({"reportId": report_id, "enabled": enabled, "report": report})

    def run_report(self, report_id: str, data: dict) -> dict:
        report = self._find(REPORTS, report_id, "报表")
        filters = data.get("filters", {})
        if not isinstance(filters, dict):
            raise AppError("VALIDATION_ERROR", "filters 必须为对象", 422)
        return self._preview({"reportId": report_id, "name": report["name"], "status": "previewed", "filters": filters, "rowCount": 286 if report_id == "purchase-bom-change" else 1280, "reconciliation": {"filterContract": "matched", "countVariance": 0, "amountVariance": 0}})

    def export_report(self, report_id: str, data: dict) -> dict:
        report = self._find(REPORTS, report_id, "报表")
        format_name = str(data.get("format") or "xlsx").lower()
        if format_name not in {"xlsx", "csv", "pdf"}:
            raise AppError("VALIDATION_ERROR", "导出格式仅支持 xlsx、csv 或 pdf", 422)
        now = datetime.now()
        return self._preview({"task": {"code": f"RPT-{now:%Y%m%d%H%M%S}", "reportId": report_id, "name": report["name"], "kind": "export", "format": format_name, "status": "queued", "progress": 0, "filters": data.get("filters") or {}, "requestedAt": now.strftime("%Y-%m-%d %H:%M"), "finishedAt": "", "retentionUntil": (now + timedelta(days=7)).strftime("%Y-%m-%d %H:%M"), "operator": getattr(self.user, "name", "当前用户"), "error": ""}})

    def report_task_action(self, code: str, action: str) -> dict:
        task = self._find(REPORT_RUNS, code, "报表任务")
        if action == "cancel" and task["status"] != "running":
            raise AppError("INVALID_STATE", "仅运行中的任务可以取消", 409)
        if action == "retry" and task["status"] != "failed":
            raise AppError("INVALID_STATE", "仅失败任务可以重试", 409)
        task["status"], task["progress"] = (("cancelled", task["progress"]) if action == "cancel" else ("queued", 0))
        task["error"] = ""
        return self._preview({"task": task, "action": action})

    def tool_workspace(self) -> dict:
        return self._preview({"source": "legacy-audit-tools", "catalog": deepcopy(TOOLS), "tasks": deepcopy(TOOL_TASKS), "subscriptions": [item["id"] for item in TOOLS if item["subscribed"]], "summary": {"tools": len(TOOLS), "running": sum(item["status"] == "running" for item in TOOL_TASKS), "failed": sum(item["status"] == "failed" for item in TOOL_TASKS), "usedToday": sum(item["quota"]["used"] for item in TOOLS)}})

    def tool_subscription(self, tool_id: str, data: dict) -> dict:
        tool = self._find(TOOLS, tool_id, "工具")
        enabled = data.get("enabled")
        if not isinstance(enabled, bool):
            raise AppError("VALIDATION_ERROR", "enabled 必须为布尔值", 422)
        return self._preview({"toolId": tool_id, "enabled": enabled, "tool": tool})

    def create_tool_task(self, tool_id: str, data: dict) -> dict:
        tool = self._find(TOOLS, tool_id, "工具")
        total = data.get("total", 1)
        if not isinstance(total, int) or total < 1:
            raise AppError("VALIDATION_ERROR", "total 必须为大于 0 的整数", 422)
        if total > tool["quota"]["remaining"]:
            raise AppError("QUOTA_EXCEEDED", "本次任务数量超过今日剩余额度", 409, {"remaining": tool["quota"]["remaining"]})
        now = datetime.now()
        return self._preview({"task": {"code": f"TL-{now:%Y%m%d%H%M%S}", "toolId": tool_id, "name": tool["name"], "status": "queued", "progress": 0, "total": total, "completed": 0, "createdAt": now.strftime("%Y-%m-%d %H:%M"), "finishedAt": "", "retentionUntil": (now + timedelta(days=tool["retentionDays"])).strftime("%Y-%m-%d %H:%M"), "operator": getattr(self.user, "name", "当前用户"), "error": ""}, "quota": tool["quota"]})

    def tool_task_action(self, code: str, action: str) -> dict:
        task = self._find(TOOL_TASKS, code, "工具任务")
        if action == "cancel" and task["status"] != "running":
            raise AppError("INVALID_STATE", "仅运行中的任务可以取消", 409)
        if action == "retry" and task["status"] != "failed":
            raise AppError("INVALID_STATE", "仅失败任务可以重试", 409)
        task["status"], task["progress"] = (("cancelled", task["progress"]) if action == "cancel" else ("queued", 0))
        task["error"] = ""
        return self._preview({"task": task, "action": action})
