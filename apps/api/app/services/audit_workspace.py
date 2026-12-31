from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timezone
import hashlib
from pathlib import Path
import re
from collections import Counter
from uuid import uuid4

from flask import current_app

from app.common.errors import AppError
from app.extensions import db
from app.models import (
    AuditIssue, AuditProject, AuditRecovery, AuditRectification, AuditRectificationProgress,
    BizAttachment,
)


PROJECTS = [
    {"code": "SJ2026-14", "name": "山东材积价实木项目审计", "status": "closed", "owner": "鲁大师", "members": "行歌", "type": "经营管理审计", "level": "A", "source": "年度计划", "departments": "产品中心、供应商管理部、成本管理部", "taskCount": 3, "completedTasks": 2, "issueCount": 5, "startDate": "2026-07-28", "endDate": "2026-09-20", "summary": "围绕山东实木材积价、原材料价格传导和订单分配机制开展专项审计。", "directRecovery": 0, "costRecovery": 0, "progress": 92, "stage": 5, "health": "attention"},
    {"code": "SJ2026-16", "name": "经销返点结算项目", "status": "closed", "owner": "刘麦麦", "members": "行歌", "type": "经营管理审计", "level": "A", "source": "年度计划", "departments": "信息与数字化中心、客户服务中心、财经中心", "taskCount": 10, "completedTasks": 3, "issueCount": 7, "startDate": "2026-08-05", "endDate": "2026-09-30", "summary": "核查返点结算、退款议价、活动分类和系统控制的完整性。", "directRecovery": 0, "costRecovery": 0, "progress": 88, "stage": 5, "health": "attention"},
    {"code": "SJ2026-13", "name": "定制业务结算项目", "status": "closed", "owner": "凳33", "members": "行歌", "type": "经营管理审计", "level": "A", "source": "年度计划", "departments": "产品中心、信息与数字化中心、财经中心", "taskCount": 10, "completedTasks": 4, "issueCount": 6, "startDate": "2026-07-22", "endDate": "2026-09-08", "summary": "对定制业务结算流程、系统逻辑和数据一致性开展审计。", "directRecovery": 161210.27, "costRecovery": 0, "progress": 100, "stage": 5, "health": "healthy"},
    {"code": "SJ2026-15", "name": "产业园结算项目", "status": "active", "owner": "凳33", "members": "行歌", "type": "经营管理审计", "level": "A", "source": "年度计划", "departments": "财经中心、产品中心、信息与数字化中心", "taskCount": 2, "completedTasks": 0, "issueCount": 2, "startDate": "2026-09-10", "endDate": "2026-11-30", "summary": "产业园结算项目处于现场实施和数据核查阶段。", "directRecovery": 0, "costRecovery": 0, "progress": 48, "stage": 2, "health": "risk"},
]

ISSUES = [
    {"code": "SJ2026-1401", "projectCode": "SJ2026-14", "projectName": "山东材积价实木项目审计", "auditor": "鲁大师、行歌", "riskL1": "产品管理", "riskL2": "产品价格管理", "riskL3": "调价响应", "department": "产品中心", "summary": "山东实木材积价调价节点相对市场滞后", "detail": "市场原材料价格经历多轮变化，公司调价响应存在滞后。", "risk": "H", "date": "2026-10-31", "loss": 0, "recoverable": 0, "status": "confirmed"},
    {"code": "SJ2026-1402", "projectCode": "SJ2026-14", "projectName": "山东材积价实木项目审计", "auditor": "鲁大师、行歌", "riskL1": "产品管理", "riskL2": "产品价格管理", "riskL3": "价格传导", "department": "供应商管理部", "summary": "材积价调整脱离原材料市场变化", "detail": "材积价调价后对应原材料上调比例偏高，存在采购成本增加风险。", "risk": "H", "date": "2026-10-31", "loss": 18820000, "recoverable": 0, "status": "rectifying"},
    {"code": "SJ2026-1501", "projectCode": "SJ2026-15", "projectName": "产业园结算项目", "auditor": "凳33", "riskL1": "财务管理", "riskL2": "结算管理", "riskL3": "数据一致性", "department": "财经中心", "summary": "结算底表与业务系统口径不一致", "detail": "现场核查发现部分结算底表字段与业务系统口径不一致，待补充影响范围。", "risk": "M", "date": "2026-11-03", "loss": 0, "recoverable": 0, "status": "pending_detail"},
]

TASKS = [
    {"code": "SJ2026-14ZG01", "projectCode": "SJ2026-14", "projectName": "山东材积价实木项目审计", "title": "建立原材料价格监控与调价响应机制", "owner": "产品中心", "auditor": "鲁大师", "dueDate": "2026-11-18", "status": "in_progress", "progress": 55, "risk": "H", "issueCodes": ["SJ2026-1401", "SJ2026-1402"], "lastProgressAt": "2026-11-06 15:20"},
    {"code": "SJ2026-15ZG01", "projectCode": "SJ2026-15", "projectName": "产业园结算项目", "title": "统一结算底表与业务系统字段口径", "owner": "财经中心", "auditor": "凳33", "dueDate": "2026-11-08", "status": "overdue", "progress": 35, "risk": "M", "issueCodes": ["SJ2026-1501"], "lastProgressAt": "2026-10-29 10:10"},
]

RECOVERY_MONTHS = [
    {"month": "6月", "direct": 120, "cost": 70}, {"month": "7月", "direct": 180, "cost": 110},
    {"month": "8月", "direct": 95, "cost": 210}, {"month": "9月", "direct": 260, "cost": 160},
    {"month": "10月", "direct": 340, "cost": 280}, {"month": "11月", "direct": 210, "cost": 320},
]

RECOVERIES = [
    {"code": "WS2026-001", "projectCode": "SJ2026-13", "projectName": "定制业务结算项目", "period": "2026-09", "type": "direct", "typeLabel": "直接挽损", "amount": 161210.27, "basis": "结算差异追回确认单", "confirmer": "财经中心", "auditor": "凳33", "statusCode": "confirmed", "status": "已确认", "evidenceCount": 2, "confirmedAt": "2026-10-09"},
    {"code": "WS2026-002", "projectCode": "SJ2026-14", "projectName": "山东材积价实木项目审计", "period": "2026-10", "type": "cost", "typeLabel": "降本挽损", "amount": 286000, "basis": "供应商重新议价测算", "confirmer": "成本管理部", "auditor": "鲁大师", "statusCode": "pending_audit", "status": "待审计复核", "evidenceCount": 1, "confirmedAt": ""},
]

ATTACHMENTS = [
    {"id": "preview-att-001", "objectType": "project", "objectCode": "SJ2026-14", "category": "审计报告", "name": "山东材积价项目审计报告.pdf", "mimeType": "application/pdf", "size": 1843200, "sha256": "preview-001", "version": 2, "parentVersion": 1, "uploader": "鲁大师", "uploadedAt": "2026-11-06T09:30:00+00:00", "persisted": False},
    {"id": "preview-att-002", "objectType": "rectification", "objectCode": "SJ2026-14ZG01", "category": "整改证据", "name": "原材料价格监控机制.xlsx", "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "size": 286720, "sha256": "preview-002", "version": 1, "parentVersion": None, "uploader": "产品中心", "uploadedAt": "2026-11-07T03:20:00+00:00", "persisted": False},
]

STATUS_LABELS = {
    "draft": "草稿", "active": "进行中", "closing": "结项中", "closed": "已结项", "cancelled": "已取消",
}
TASK_STATUS_LABELS = {
    "pending": "待开始", "in_progress": "整改跟进", "reviewing": "待复核",
    "completed": "整改闭环", "overdue": "已逾期", "cancelled": "整改中止",
}


def user_can_view_all_audit(user) -> bool:
    codes = set(user.permission_codes)
    role_codes = {role.code for role in user.roles}
    return "*" in codes or bool(role_codes & {"audit_lead", "audit_supervision_lead", "platform_admin", "test_admin"})


def user_can_access_audit_object(user, object_type: str, object_code: str) -> bool:
    """Object-level check aligned with workspace scope (project members / related auditors)."""
    if user_can_view_all_audit(user):
        return True
    name = (user.name or "").strip()
    if not name or not object_code:
        return False
    code = str(object_code).strip()
    if object_type == "project":
        project = db.session.scalar(db.select(AuditProject).where(AuditProject.code == code))
        if not project:
            return False
        return name in f"{project.owner or ''}、{project.members or ''}"
    if object_type == "issue":
        issue = db.session.scalar(db.select(AuditIssue).where(AuditIssue.code == code))
        if not issue:
            return False
        if name in (issue.auditor or ""):
            return True
        return user_can_access_audit_object(user, "project", issue.project_code)
    if object_type == "rectification":
        task = db.session.scalar(db.select(AuditRectification).where(AuditRectification.code == code))
        if not task:
            return False
        if name in f"{task.owner or ''}、{task.auditor or ''}、{task.collaborators or ''}":
            return True
        return user_can_access_audit_object(user, "project", task.project_code)
    if object_type == "recovery":
        recovery = db.session.scalar(db.select(AuditRecovery).where(AuditRecovery.code == code))
        if not recovery:
            return False
        if name in f"{recovery.auditor or ''}、{recovery.confirmer or ''}":
            return True
        return user_can_access_audit_object(user, "project", recovery.project_code)
    return False


class AuditWorkspaceService:
    """Sprint 6 contract adapter. Replace fixture reads with audit_* tables at migration time."""

    def __init__(self, actor):
        self.actor = actor

    def build(self) -> dict:
        if db.session.scalar(db.select(db.func.count(AuditProject.id))):
            return self._build_persistent()
        projects = deepcopy(PROJECTS)
        issues = deepcopy(ISSUES)
        tasks = deepcopy(TASKS)
        recoveries = deepcopy(RECOVERIES)
        attachments = deepcopy(ATTACHMENTS)
        if not self._can_view_all():
            name = self.actor.name
            allowed = {item["code"] for item in projects if name in f'{item["owner"]}、{item["members"]}'}
            allowed.update(item["projectCode"] for item in issues if name in item["auditor"])
            allowed.update(item["projectCode"] for item in tasks if name in f'{item["owner"]}、{item["auditor"]}')
            projects = [item for item in projects if item["code"] in allowed]
            issues = [item for item in issues if item["projectCode"] in allowed]
            tasks = [item for item in tasks if item["projectCode"] in allowed]
            recoveries = [item for item in recoveries if item["projectCode"] in allowed]
            allowed_objects = allowed | {item["code"] for item in issues} | {item["code"] for item in tasks} | {item["code"] for item in recoveries}
            attachments = [item for item in attachments if item["objectCode"] in allowed_objects]
        for item in projects:
            item["statusCode"] = item["status"]
            item["status"] = STATUS_LABELS[item["status"]]
        for item in tasks:
            item["statusCode"] = item["status"]
            item["status"] = TASK_STATUS_LABELS.get(item["status"], item["status"])
        summary = self._summary(projects, issues, tasks)
        return {
            "source": "contract_preview",
            "migrationPending": True,
            "scope": "all" if self._can_view_all() else "self",
            "projects": projects,
            "issues": issues,
            "tasks": tasks,
            "recoveries": recoveries,
            "attachments": attachments,
            "recoveryMonths": deepcopy(RECOVERY_MONTHS),
            "summary": summary,
            "workflow": {
                "project": ["draft", "active", "closing", "closed", "cancelled"],
                "issue": ["pending_detail", "confirmed", "rectifying", "closed"],
                "rectification": ["pending", "in_progress", "overdue", "completed", "cancelled"],
                "recovery": ["pending_business", "pending_audit", "confirmed", "returned"],
            },
        }

    def _build_persistent(self) -> dict:
        project_models = db.session.scalars(db.select(AuditProject).order_by(AuditProject.start_date.desc(), AuditProject.code)).all()
        issue_models = db.session.scalars(db.select(AuditIssue).order_by(AuditIssue.found_at.desc(), AuditIssue.code)).all()
        task_models = db.session.scalars(db.select(AuditRectification).order_by(AuditRectification.due_date, AuditRectification.code)).all()
        recovery_models = db.session.scalars(db.select(AuditRecovery).order_by(AuditRecovery.period.desc(), AuditRecovery.code)).all()
        if not self._can_view_all():
            name = self.actor.name
            allowed = {item.code for item in project_models if name in f"{item.owner or ''}、{item.members or ''}"}
            allowed.update(item.project_code for item in issue_models if name in (item.auditor or ""))
            allowed.update(item.project_code for item in task_models if name in f"{item.owner or ''}、{item.auditor or ''}")
            project_models = [item for item in project_models if item.code in allowed]
            issue_models = [item for item in issue_models if item.project_code in allowed]
            task_models = [item for item in task_models if item.project_code in allowed]
            recovery_models = [item for item in recovery_models if item.project_code in allowed or item.auditor == name]
        issues_by_project = Counter(item.project_code for item in issue_models)
        tasks_by_project = Counter(item.project_code for item in task_models)
        completed_by_project = Counter(item.project_code for item in task_models if item.status in {"整改闭环", "已完成"})
        projects = []
        for item in project_models:
            task_count = tasks_by_project[item.code]
            completed = completed_by_project[item.code]
            closed = item.status in {"结项", "已结项"}
            project_status = {"草稿":"draft", "进行中":"active", "结项中":"closing", "结项":"closed", "已结项":"closed", "已取消":"cancelled"}.get(item.status, "active")
            projects.append({
                "code": item.code, "name": item.name, "statusCode": project_status,
                "status": "已结项" if closed else item.status, "owner": item.owner or "", "members": item.members or "",
                "type": item.project_type or "", "level": item.level or "", "source": item.source or "",
                "departments": item.departments or "", "taskCount": task_count, "completedTasks": completed,
                "issueCount": issues_by_project[item.code], "startDate": item.start_date.isoformat() if item.start_date else "",
                "endDate": item.planned_end_date.isoformat() if item.planned_end_date else "", "summary": item.summary or "",
                "directRecovery": float(item.direct_recovery or 0), "costRecovery": float(item.cost_recovery or 0),
                "progress": 100 if closed else round(completed * 100 / task_count) if task_count else 0,
                "stage": 5 if closed else 2, "health": "healthy" if closed else "attention",
            })
        issues = [{
            "code": item.code, "projectCode": item.project_code, "projectName": item.project_name or "",
            "auditor": item.auditor or "", "riskL1": item.risk_l1 or "", "riskL2": item.risk_l2 or "",
            "riskL3": item.risk_l3 or "", "departmentL1": item.department_l1 or "", "departmentL2": item.department_l2 or "",
            "department": "、".join(filter(None, [item.department_l1, item.department_l2])),
            "summary": item.summary, "detail": item.detail or "", "risk": item.risk_level or "M",
            "date": item.found_at.isoformat() if item.found_at else "", "loss": float(item.loss_amount or 0),
            "recoverable": float(item.recoverable_amount or 0), "status": (item.raw_json or {}).get("status", "confirmed"),
        } for item in issue_models]
        task_status = {
            "整改闭环": ("completed", "整改闭环", 100), "已完成": ("completed", "整改闭环", 100),
            "整改跟进": ("in_progress", "整改跟进", 50), "进行中": ("in_progress", "整改跟进", 50),
            "待复核": ("reviewing", "待复核", 90), "待开始": ("pending", "待开始", 0),
            "整改中止": ("cancelled", "整改中止", 0), "已取消": ("cancelled", "整改中止", 0),
            "已逾期": ("overdue", "已逾期", 35), "": ("pending", "待开始", 0),
        }
        today = date.today()
        tasks = []
        for item in task_models:
            code, label, progress = task_status.get(item.status or "", ("in_progress", item.status or "整改跟进", 50))
            if code not in {"completed", "cancelled"} and item.due_date and item.due_date < today:
                code, label, progress = "overdue", "已逾期", progress
            tasks.append({"code": item.code, "projectCode": item.project_code, "projectName": item.project_name or "",
                          "title": item.title, "owner": item.owner or "", "auditor": item.auditor or "",
                          "dueDate": item.due_date.isoformat() if item.due_date else "", "statusCode": code,
                          "status": label, "progress": progress, "risk": item.risk_level or "M",
                          "issueCodes": item.issue_codes_json or [], "lastProgressAt": item.updated_at.isoformat(),
                          "rectificationType": item.rectification_type or "", "collaborators": item.collaborators or "",
                          "departmentL1": item.department_l1 or "", "departmentL2": item.department_l2 or "",
                          "urgency": item.urgency or "", "recoveryPeriod": item.recovery_period or "",
                          "expectedDirectRecovery": float(item.expected_direct_recovery or 0),
                          "expectedCostRecovery": float(item.expected_cost_recovery or 0),
                          "actualDirectRecovery": float(item.actual_direct_recovery or 0),
                          "actualCostRecovery": float(item.actual_cost_recovery or 0)})
        recoveries = [self._recovery_record(item) for item in recovery_models]
        explicit = {(item["projectCode"], item["period"], item["type"], item["amount"]) for item in recoveries}
        for index, item in enumerate(task_models, start=1):
            for kind, label, amount in (("direct", "直接挽损", item.actual_direct_recovery), ("cost", "降本挽损", item.actual_cost_recovery)):
                marker = (item.project_code, item.recovery_period or "", kind, float(amount or 0))
                if amount and marker not in explicit:
                    recoveries.append({"code": f"{item.code}-{kind}", "projectCode": item.project_code,
                                       "projectName": item.project_name or "", "period": item.recovery_period or "",
                                       "type": kind, "typeLabel": label, "amount": float(amount), "basis": "整改任务导入",
                                       "confirmer": item.owner or "", "auditor": item.auditor or "", "statusCode": "confirmed",
                                       "status": "已确认", "evidenceCount": 0, "confirmedAt": item.completed_at.isoformat() if item.completed_at else ""})
        months: dict[str, dict] = {}
        for item in recoveries:
            row = months.setdefault(item["period"], {"month": item["period"], "direct": 0, "cost": 0})
            row[item["type"]] += item["amount"]
        allowed_codes = {item["code"] for item in projects + issues + tasks + recoveries}
        attachment_models = db.session.scalars(db.select(BizAttachment).where(
            BizAttachment.business_type.in_(["audit_project", "audit_issue", "audit_rectification", "audit_recovery"]),
            BizAttachment.deleted_at.is_(None),
        ).order_by(BizAttachment.created_at.desc())).all()
        attachments = [self._attachment_record(item) for item in attachment_models if item.business_id in allowed_codes]
        return {"source": "database", "migrationPending": False, "scope": "all" if self._can_view_all() else "self",
                "projects": projects, "issues": issues, "tasks": tasks, "recoveries": recoveries, "attachments": attachments,
                "recoveryMonths": [months[key] for key in sorted(months)], "summary": self._summary(projects, issues, tasks),
                "workflow": {"project": ["draft", "active", "closing", "closed", "cancelled"],
                             "issue": ["pending_detail", "confirmed", "rectifying", "closed"],
                             "rectification": ["pending", "in_progress", "overdue", "completed", "cancelled"],
                             "recovery": ["pending_business", "pending_audit", "confirmed", "returned"]}}

    def validate_project(self, data: dict) -> dict:
        required = {"name": "项目名称", "type": "项目类型", "level": "项目等级", "source": "项目来源",
                    "departments": "覆盖部门", "owner": "项目负责人", "startDate": "立项日期",
                    "endDate": "计划结项日期", "summary": "项目概述"}
        self._required(data, required)
        if data["level"] not in {"A", "B", "C"}:
            raise AppError("VALIDATION_ERROR", "项目等级仅支持 A、B、C", 422)
        start, end = self._date(data["startDate"], "立项日期"), self._date(data["endDate"], "计划结项日期")
        if end < start:
            raise AppError("VALIDATION_ERROR", "计划结项日期不能早于立项日期", 422)
        year = start.year
        stored = db.session.scalars(db.select(AuditProject.code).where(AuditProject.code.like(f"SJ{year}-%"))).all()
        numbers = [int(match.group(1)) for code in [*[item["code"] for item in PROJECTS], *stored]
                   if (match := re.fullmatch(rf"SJ{year}-(\d+)", code))]
        code = f"SJ{year}-{max(numbers, default=0) + 1:02d}"
        project = AuditProject(
            code=code, name=str(data["name"]).strip(), status="草稿", owner=str(data["owner"]).strip(),
            members=str(data.get("members") or "").strip(), project_type=str(data["type"]), level=str(data["level"]),
            source=str(data["source"]), departments=str(data["departments"]).strip(), start_date=start,
            planned_end_date=end, summary=str(data["summary"]).strip(), raw_json={"origin": "online"},
            created_by=self.actor.id,
        )
        db.session.add(project); db.session.commit()
        return {"persisted": True, "record": {
            "code": code, "name": project.name, "status": "草稿", "statusCode": "draft",
            "owner": str(data["owner"]).strip(), "members": str(data.get("members") or "").strip(),
            "type": data["type"], "level": data["level"], "source": data["source"],
            "departments": str(data["departments"]).strip(), "assistDepartments": str(data.get("assistDepartments") or "").strip(),
            "taskCount": 0, "completedTasks": 0, "issueCount": 0, "startDate": start.isoformat(),
            "endDate": end.isoformat(), "summary": str(data["summary"]).strip(), "directRecovery": 0,
            "costRecovery": 0, "progress": 0, "stage": 0, "health": "healthy",
        }}

    def update_project(self, project_code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(AuditProject).where(AuditProject.code == project_code))
        if not model:
            raise AppError("AUDIT_PROJECT_NOT_FOUND", "审计项目不存在", 404)
        if model.status in {"结项", "已结项", "已取消"}:
            raise AppError("INVALID_STATUS_TRANSITION", "已结束的项目不能修改主档", 409)
        owner = str(data.get("owner") or "").strip()
        if not owner:
            raise AppError("VALIDATION_ERROR", "项目负责人不能为空", 422)
        end = self._date(data.get("endDate"), "计划结项日期") if data.get("endDate") else model.planned_end_date
        if model.start_date and end and end < model.start_date:
            raise AppError("VALIDATION_ERROR", "计划结项日期不能早于立项日期", 422)
        model.owner = owner
        model.members = str(data.get("members") or "").strip()
        model.departments = str(data.get("departments") or "").strip() or model.departments
        model.planned_end_date = end
        model.raw_json = {**(model.raw_json or {}), "updatedBy": self.actor.name, "updatedAt": datetime.now(timezone.utc).isoformat()}
        db.session.commit()
        record = next(item for item in self._build_persistent()["projects"] if item["code"] == project_code)
        return {"persisted": True, "record": record}

    def transition_project(self, project_code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(AuditProject).where(AuditProject.code == project_code))
        if not model: raise AppError("AUDIT_PROJECT_NOT_FOUND", "审计项目不存在", 404)
        status_codes = {"草稿":"draft", "进行中":"active", "结项中":"closing", "结项":"closed", "已结项":"closed", "已取消":"cancelled"}
        current = status_codes.get(model.status, str(data.get("currentStatus") or "active"))
        action = str(data.get("action") or "")
        transitions = {"activate": ({"draft"}, "active", "进行中"), "submit_close": ({"active"}, "closing", "结项中"),
                       "approve_close": ({"closing"}, "closed", "已结项"), "cancel": ({"draft", "active"}, "cancelled", "已取消")}
        if action not in transitions: raise AppError("VALIDATION_ERROR", "不支持的项目流转操作", 422)
        allowed, target, label = transitions[action]
        if current not in allowed: raise AppError("INVALID_STATUS_TRANSITION", "当前项目状态不能执行该操作", 409)
        if action in {"submit_close", "approve_close", "cancel"}: self._required(data, {"note":"办理说明"})
        if action == "approve_close":
            check = self.closure_check(project_code)
            if not check["canClose"]: raise AppError("PROJECT_CLOSURE_BLOCKED", "项目仍有未关闭问题或未完成整改", 409, check)
        model.status = label
        model.raw_json = {**(model.raw_json or {}), "statusCode":target,
                          "activities":[*((model.raw_json or {}).get("activities") or []), {"action":action,"note":str(data.get("note") or ""),"operator":self.actor.name,"createdAt":datetime.now(timezone.utc).isoformat()}]}
        db.session.commit()
        record = next(item for item in self._build_persistent()["projects"] if item["code"] == project_code)
        return {"persisted": True, "record": record}

    def quick_issue(self, data: dict) -> dict:
        self._required(data, {"projectCode": "归属项目", "summary": "问题概要", "risk": "风险等级", "foundAt": "发现日期"})
        project_model = db.session.scalar(db.select(AuditProject).where(AuditProject.code == str(data["projectCode"])))
        project = ({"code": project_model.code, "name": project_model.name} if project_model else
                   next((item for item in PROJECTS if item["code"] == data["projectCode"]), None))
        if not project:
            raise AppError("AUDIT_PROJECT_NOT_FOUND", "归属审计项目不存在", 404)
        summary = str(data["summary"]).strip()
        if len(summary) > 200:
            raise AppError("VALIDATION_ERROR", "问题概要不能超过 200 字", 422)
        if data["risk"] not in {"H", "M", "L"}:
            raise AppError("VALIDATION_ERROR", "风险等级仅支持 H、M、L", 422)
        found_at = self._date(data["foundAt"], "发现日期")
        auditor = str(data.get("auditor") or self.actor.name).strip()
        risk_l1 = str(data.get("riskL1") or "").strip()
        risk_l2 = str(data.get("riskL2") or "").strip()
        risk_l3 = str(data.get("riskL3") or "").strip()
        department_l1 = str(data.get("departmentL1") or data.get("department") or "").strip()
        department_l2 = str(data.get("departmentL2") or "").strip()
        detail = str(data.get("detail") or "").strip()
        loss = self._amount(data.get("loss", 0), "损失金额")
        recoverable = self._amount(data.get("recoverable", 0), "预计挽损")
        complete = bool(data.get("complete")) or all([auditor, risk_l1, risk_l2, department_l1, detail])
        status = "confirmed" if complete else "pending_detail"
        stored = db.session.scalars(db.select(AuditIssue.code).where(AuditIssue.project_code == project["code"])).all()
        numbers = [int(code[-2:]) for code in [*[item["code"] for item in ISSUES if item["projectCode"] == project["code"]], *stored]
                   if code[-2:].isdigit()]
        code = f'{project["code"]}{max(numbers, default=0) + 1:02d}'
        if project_model:
            issue_model = AuditIssue(
                code=code, project_id=project_model.id, project_code=project_model.code, project_name=project_model.name,
                auditor=auditor or self.actor.name, risk_l1=risk_l1 or "待完善", risk_l2=risk_l2 or "待完善", risk_l3=risk_l3 or None,
                department_l1=department_l1 or "待完善", department_l2=department_l2 or None, summary=summary, detail=detail,
                risk_level=str(data["risk"]), found_at=found_at, loss_amount=loss, recoverable_amount=recoverable,
                raw_json={"origin": "online", "status": status}, created_by=self.actor.id,
            )
            db.session.add(issue_model); db.session.commit()
        department = "、".join(filter(None, [department_l1 or ("待完善" if not complete else ""), department_l2]))
        return {"persisted": bool(project_model), "record": {
            "code": code, "projectCode": project["code"], "projectName": project["name"],
            "auditor": auditor or self.actor.name, "riskL1": risk_l1 or "待完善", "riskL2": risk_l2 or "待完善",
            "riskL3": risk_l3, "department": department or "待完善", "departmentL1": department_l1 or "待完善",
            "departmentL2": department_l2, "summary": summary, "detail": detail, "risk": data["risk"],
            "date": found_at.isoformat(), "loss": loss, "recoverable": recoverable, "status": status,
            "detailDueAt": None if complete else f"{found_at.isoformat()}T23:59:59",
        }}

    def confirm_issue(self, issue_code: str, data: dict) -> dict:
        issue_model = db.session.scalar(db.select(AuditIssue).where(AuditIssue.code == issue_code))
        issue = ({"code": issue_model.code, "projectCode": issue_model.project_code, "projectName": issue_model.project_name,
                  "summary": issue_model.summary, "risk": issue_model.risk_level, "date": issue_model.found_at.isoformat() if issue_model.found_at else ""}
                 if issue_model else next((item for item in ISSUES if item["code"] == issue_code), None))
        if not issue:
            raise AppError("AUDIT_ISSUE_NOT_FOUND", "审计问题不存在", 404)
        department_l1 = str(data.get("departmentL1") or data.get("department") or "").strip()
        department_l2 = str(data.get("departmentL2") or "").strip()
        self._required(data, {"auditor": "审计人员", "riskL1": "一级风险类型", "riskL2": "二级风险类型", "detail": "问题详情"})
        if not department_l1:
            raise AppError("VALIDATION_ERROR", "涉及一级部门不能为空", 422)
        loss = self._amount(data.get("loss", 0), "损失金额")
        recoverable = self._amount(data.get("recoverable", 0), "预计挽损")
        record = deepcopy(issue)
        record.update({"auditor": str(data["auditor"]).strip(), "riskL1": str(data["riskL1"]).strip(),
                       "riskL2": str(data["riskL2"]).strip(), "riskL3": str(data.get("riskL3") or "").strip(),
                       "department": "、".join(filter(None, [department_l1, department_l2])),
                       "departmentL1": department_l1, "departmentL2": department_l2,
                       "detail": str(data["detail"]).strip(), "loss": loss, "recoverable": recoverable,
                       "remark": str(data.get("remark") or "").strip(),
                       "status": "confirmed", "detailCompletedAt": datetime.now(timezone.utc).isoformat()})
        if issue_model:
            issue_model.auditor = record["auditor"]; issue_model.risk_l1 = record["riskL1"]; issue_model.risk_l2 = record["riskL2"]
            issue_model.risk_l3 = record["riskL3"]; issue_model.department_l1 = department_l1; issue_model.department_l2 = department_l2 or None
            issue_model.detail = record["detail"]; issue_model.loss_amount = loss; issue_model.recoverable_amount = recoverable
            issue_model.raw_json = {**(issue_model.raw_json or {}), "status": "confirmed", "remark": record["remark"]}
            db.session.commit()
        return {"persisted": bool(issue_model), "record": record}

    def update_issue(self, issue_code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(AuditIssue).where(AuditIssue.code == issue_code))
        if not model:
            raise AppError("AUDIT_ISSUE_NOT_FOUND", "审计问题不存在", 404)
        current = str((model.raw_json or {}).get("status") or "confirmed")
        if current == "closed":
            raise AppError("INVALID_STATUS_TRANSITION", "已关闭的问题不能修改，请先重新打开", 409)
        if "detail" in data:
            model.detail = str(data.get("detail") or "").strip()
        if "loss" in data:
            model.loss_amount = self._amount(data.get("loss", 0), "损失金额")
        if "recoverable" in data:
            model.recoverable_amount = self._amount(data.get("recoverable", 0), "预计挽损")
        model.raw_json = {**(model.raw_json or {}), "updatedBy": self.actor.name, "updatedAt": datetime.now(timezone.utc).isoformat()}
        db.session.commit()
        record = next(item for item in self._build_persistent()["issues"] if item["code"] == issue_code)
        return {"persisted": True, "record": record}

    def transition_issue(self, issue_code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(AuditIssue).where(AuditIssue.code == issue_code))
        if not model: raise AppError("AUDIT_ISSUE_NOT_FOUND", "审计问题不存在", 404)
        current = str((model.raw_json or {}).get("status") or "confirmed")
        action = str(data.get("action") or "")
        if action == "close":
            if current not in {"confirmed", "rectifying"}: raise AppError("INVALID_STATUS_TRANSITION", "当前问题不能关闭", 409)
            self._required(data, {"note":"关闭说明"})
            tasks = db.session.scalars(db.select(AuditRectification).where(AuditRectification.project_id == model.project_id)).all()
            related = [task for task in tasks if issue_code in (task.issue_codes_json or [])]
            blockers = [task.code for task in related if task.status not in {"整改闭环", "已完成", "整改中止"}]
            if blockers: raise AppError("ISSUE_CLOSURE_BLOCKED", "关联整改任务尚未完成", 409, {"taskCodes":blockers})
            target = "closed"
        elif action == "reopen":
            if current != "closed": raise AppError("INVALID_STATUS_TRANSITION", "仅已关闭问题可以重新打开", 409)
            self._required(data, {"note":"重新打开原因"}); target = "confirmed"
        else: raise AppError("VALIDATION_ERROR", "不支持的问题流转操作", 422)
        event = {"action":action,"note":str(data["note"]),"operator":self.actor.name,"createdAt":datetime.now(timezone.utc).isoformat()}
        model.raw_json = {**(model.raw_json or {}), "status":target,
                          "activities":[*((model.raw_json or {}).get("activities") or []), event]}
        db.session.commit()
        record = next(item for item in self._build_persistent()["issues"] if item["code"] == issue_code)
        return {"persisted": True, "record": record, "event": event}

    def _next_rectification_code(self, project_code: str) -> str:
        numbers = []
        stored = db.session.scalars(db.select(AuditRectification.code).where(AuditRectification.project_code == project_code)).all()
        for item_code in [*[item["code"] for item in TASKS], *stored]:
            match = re.fullmatch(re.escape(project_code) + r"ZG(\d+)", item_code)
            if match:
                numbers.append(int(match.group(1)))
        return f"{project_code}ZG{max(numbers, default=0) + 1:02d}"

    def _rectification_payload(self, data: dict, *, risk: str, issue_codes: list[str], allow_past_due: bool = False) -> dict:
        self._required(data, {"title": "整改任务项", "owner": "业务整改负责人", "auditor": "审计跟进人",
                              "dueDate": "预计完成日期", "rectificationType": "整改导向风险类型"})
        due = self._date(data["dueDate"], "预计完成日期")
        if not allow_past_due and due < date.today():
            raise AppError("VALIDATION_ERROR", "预计完成日期不能早于今天", 422)
        risk_value = str(data.get("risk") or risk or "M").strip().upper()
        if risk_value not in {"H", "M", "L"}:
            raise AppError("VALIDATION_ERROR", "风险等级仅支持 H、M、L", 422)
        return {
            "title": str(data["title"]).strip(),
            "owner": str(data["owner"]).strip(),
            "auditor": str(data["auditor"]).strip(),
            "collaborators": str(data.get("collaborators") or "").strip(),
            "rectificationType": str(data["rectificationType"]).strip(),
            "departmentL1": str(data.get("departmentL1") or "").strip(),
            "departmentL2": str(data.get("departmentL2") or "").strip(),
            "urgency": str(data.get("urgency") or "").strip(),
            "risk": risk_value,
            "dueDate": due,
            "issueCodes": issue_codes,
            "expectedDirectRecovery": self._amount(data.get("expectedDirectRecovery", 0), "预计直接挽损金额"),
            "expectedCostRecovery": self._amount(data.get("expectedCostRecovery", 0), "预计降本挽损金额"),
            "actualDirectRecovery": self._amount(data.get("actualDirectRecovery", 0), "实际直接挽损金额"),
            "actualCostRecovery": self._amount(data.get("actualCostRecovery", 0), "实际降本挽损金额"),
            "recoveryPeriod": str(data.get("recoveryPeriod") or "").strip(),
            "notes": str(data.get("notes") or "").strip(),
        }

    def _task_record_from_model(self, item: AuditRectification) -> dict:
        status_map = {
            "整改闭环": ("completed", "整改闭环", 100), "已完成": ("completed", "整改闭环", 100),
            "整改跟进": ("in_progress", "整改跟进", 50), "进行中": ("in_progress", "整改跟进", 50),
            "待复核": ("reviewing", "待复核", 90), "待开始": ("pending", "待开始", 0),
            "整改中止": ("cancelled", "整改中止", 0), "已取消": ("cancelled", "整改中止", 0),
            "已逾期": ("overdue", "已逾期", 35),
        }
        code, label, progress = status_map.get(item.status or "", ("in_progress", item.status or "整改跟进", 50))
        if code not in {"completed", "cancelled"} and item.due_date and item.due_date < date.today():
            code, label, progress = "overdue", "已逾期", progress
        return {
            "code": item.code, "projectCode": item.project_code, "projectName": item.project_name or "",
            "title": item.title, "owner": item.owner or "", "auditor": item.auditor or "",
            "dueDate": item.due_date.isoformat() if item.due_date else "", "statusCode": code,
            "status": label, "progress": progress, "risk": item.risk_level or "M",
            "issueCodes": item.issue_codes_json or [], "lastProgressAt": item.updated_at.isoformat() if item.updated_at else "",
            "rectificationType": item.rectification_type or "", "collaborators": item.collaborators or "",
            "departmentL1": item.department_l1 or "", "departmentL2": item.department_l2 or "",
            "urgency": item.urgency or "", "recoveryPeriod": item.recovery_period or "",
            "expectedDirectRecovery": float(item.expected_direct_recovery or 0),
            "expectedCostRecovery": float(item.expected_cost_recovery or 0),
            "actualDirectRecovery": float(item.actual_direct_recovery or 0),
            "actualCostRecovery": float(item.actual_cost_recovery or 0),
            "notes": item.notes or "",
        }

    def _resolve_issue_codes(self, raw_codes, *, project_code: str) -> list[str]:
        if isinstance(raw_codes, list):
            issue_codes = [str(item).strip() for item in raw_codes if str(item).strip()]
        else:
            issue_codes = [item.strip() for item in re.split(r"[,，、;；]", str(raw_codes or "")) if item.strip()]
        for issue_code in issue_codes:
            issue = db.session.scalar(db.select(AuditIssue).where(AuditIssue.code == issue_code))
            exists = bool(issue) or any(item["code"] == issue_code for item in ISSUES)
            if not exists:
                raise AppError("AUDIT_ISSUE_NOT_FOUND", f"关联问题 {issue_code} 不存在", 404)
            if issue and issue.project_code != project_code:
                raise AppError("VALIDATION_ERROR", f"关联问题 {issue_code} 不属于当前项目", 422)
            sample = next((item for item in ISSUES if item["code"] == issue_code), None)
            if sample and sample.get("projectCode") and sample["projectCode"] != project_code:
                raise AppError("VALIDATION_ERROR", f"关联问题 {issue_code} 不属于当前项目", 422)
        return issue_codes

    def issue_to_rectification(self, issue_code: str, data: dict) -> dict:
        issue_model = db.session.scalar(db.select(AuditIssue).where(AuditIssue.code == issue_code))
        issue = ({"code": issue_model.code, "projectCode": issue_model.project_code, "projectName": issue_model.project_name,
                  "risk": issue_model.risk_level} if issue_model else next((item for item in ISSUES if item["code"] == issue_code), None))
        if not issue:
            raise AppError("AUDIT_ISSUE_NOT_FOUND", "审计问题不存在", 404)
        payload = self._rectification_payload(data, risk=issue["risk"], issue_codes=[issue_code])
        code = self._next_rectification_code(issue["projectCode"])
        if issue_model:
            task_model = AuditRectification(
                code=code, project_id=issue_model.project_id, project_code=issue_model.project_code,
                project_name=issue_model.project_name, title=payload["title"], owner=payload["owner"],
                collaborators=payload["collaborators"] or None, auditor=payload["auditor"],
                rectification_type=payload["rectificationType"], risk_level=payload["risk"],
                department_l1=payload["departmentL1"] or None, department_l2=payload["departmentL2"] or None,
                urgency=payload["urgency"] or None, issue_codes_json=payload["issueCodes"], due_date=payload["dueDate"],
                status="待开始", expected_direct_recovery=payload["expectedDirectRecovery"],
                expected_cost_recovery=payload["expectedCostRecovery"],
                actual_direct_recovery=payload["actualDirectRecovery"],
                actual_cost_recovery=payload["actualCostRecovery"],
                recovery_period=payload["recoveryPeriod"] or None, notes=payload["notes"] or None,
                raw_json={"origin": "online"}, created_by=self.actor.id,
            )
            issue_model.raw_json = {**(issue_model.raw_json or {}), "status": "rectifying"}
            db.session.add(task_model); db.session.commit()
            return {"persisted": True, "record": self._task_record_from_model(task_model)}
        return {"persisted": False, "record": {
            "code": code, "projectCode": issue["projectCode"], "projectName": issue["projectName"],
            "title": payload["title"], "owner": payload["owner"], "auditor": payload["auditor"],
            "dueDate": payload["dueDate"].isoformat(), "status": "待开始", "statusCode": "pending", "progress": 0,
            "risk": payload["risk"], "issueCodes": payload["issueCodes"],
            "rectificationType": payload["rectificationType"], "collaborators": payload["collaborators"],
            "departmentL1": payload["departmentL1"], "departmentL2": payload["departmentL2"],
            "urgency": payload["urgency"], "recoveryPeriod": payload["recoveryPeriod"],
            "expectedDirectRecovery": payload["expectedDirectRecovery"],
            "expectedCostRecovery": payload["expectedCostRecovery"],
            "actualDirectRecovery": payload["actualDirectRecovery"],
            "actualCostRecovery": payload["actualCostRecovery"], "notes": payload["notes"],
        }}

    def create_rectification(self, data: dict) -> dict:
        self._required(data, {"projectCode": "归属项目"})
        project_model = db.session.scalar(db.select(AuditProject).where(AuditProject.code == str(data["projectCode"])))
        project = ({"code": project_model.code, "name": project_model.name} if project_model else
                   next((item for item in PROJECTS if item["code"] == data["projectCode"]), None))
        if not project:
            raise AppError("AUDIT_PROJECT_NOT_FOUND", "归属审计项目不存在", 404)
        issue_codes = self._resolve_issue_codes(data.get("issueCodes"), project_code=project["code"])
        payload = self._rectification_payload(data, risk=str(data.get("risk") or "M"), issue_codes=issue_codes)
        code = self._next_rectification_code(project["code"])
        if project_model:
            task_model = AuditRectification(
                code=code, project_id=project_model.id, project_code=project_model.code, project_name=project_model.name,
                title=payload["title"], owner=payload["owner"], collaborators=payload["collaborators"] or None,
                auditor=payload["auditor"], rectification_type=payload["rectificationType"], risk_level=payload["risk"],
                department_l1=payload["departmentL1"] or None, department_l2=payload["departmentL2"] or None,
                urgency=payload["urgency"] or None, issue_codes_json=payload["issueCodes"], due_date=payload["dueDate"],
                status="待开始", expected_direct_recovery=payload["expectedDirectRecovery"],
                expected_cost_recovery=payload["expectedCostRecovery"],
                actual_direct_recovery=payload["actualDirectRecovery"],
                actual_cost_recovery=payload["actualCostRecovery"],
                recovery_period=payload["recoveryPeriod"] or None, notes=payload["notes"] or None,
                raw_json={"origin": "online"}, created_by=self.actor.id,
            )
            db.session.add(task_model); db.session.commit()
            return {"persisted": True, "record": self._task_record_from_model(task_model)}
        return {"persisted": False, "record": {
            "code": code, "projectCode": project["code"], "projectName": project["name"],
            "title": payload["title"], "owner": payload["owner"], "auditor": payload["auditor"],
            "dueDate": payload["dueDate"].isoformat(), "status": "待开始", "statusCode": "pending", "progress": 0,
            "risk": payload["risk"], "issueCodes": payload["issueCodes"],
            "rectificationType": payload["rectificationType"], "collaborators": payload["collaborators"],
            "departmentL1": payload["departmentL1"], "departmentL2": payload["departmentL2"],
            "urgency": payload["urgency"], "recoveryPeriod": payload["recoveryPeriod"],
            "expectedDirectRecovery": payload["expectedDirectRecovery"],
            "expectedCostRecovery": payload["expectedCostRecovery"],
            "actualDirectRecovery": payload["actualDirectRecovery"],
            "actualCostRecovery": payload["actualCostRecovery"], "notes": payload["notes"],
        }}

    def update_rectification(self, task_code: str, data: dict) -> dict:
        task_model = db.session.scalar(db.select(AuditRectification).where(AuditRectification.code == task_code))
        if not task_model:
            raise AppError("AUDIT_TASK_NOT_FOUND", "整改任务不存在", 404)
        issue_codes = self._resolve_issue_codes(
            data.get("issueCodes", task_model.issue_codes_json or []),
            project_code=task_model.project_code,
        )
        payload = self._rectification_payload(
            {**data, "dueDate": data.get("dueDate") or (task_model.due_date.isoformat() if task_model.due_date else "")},
            risk=task_model.risk_level or "M",
            issue_codes=issue_codes,
            allow_past_due=True,
        )
        task_model.title = payload["title"]
        task_model.owner = payload["owner"]
        task_model.auditor = payload["auditor"]
        task_model.collaborators = payload["collaborators"] or None
        task_model.rectification_type = payload["rectificationType"]
        task_model.department_l1 = payload["departmentL1"] or None
        task_model.department_l2 = payload["departmentL2"] or None
        task_model.urgency = payload["urgency"] or None
        task_model.risk_level = payload["risk"]
        task_model.due_date = payload["dueDate"]
        task_model.issue_codes_json = payload["issueCodes"]
        task_model.expected_direct_recovery = payload["expectedDirectRecovery"]
        task_model.expected_cost_recovery = payload["expectedCostRecovery"]
        task_model.actual_direct_recovery = payload["actualDirectRecovery"]
        task_model.actual_cost_recovery = payload["actualCostRecovery"]
        task_model.recovery_period = payload["recoveryPeriod"] or None
        task_model.notes = payload["notes"] or None
        task_model.raw_json = {
            **(task_model.raw_json or {}),
            "lastEditedBy": self.actor.name,
            "lastEditedAt": datetime.now(timezone.utc).isoformat(),
        }
        db.session.commit()
        return {"persisted": True, "record": self._task_record_from_model(task_model)}

    def transition_rectification(self, task_code: str, data: dict) -> dict:
        task_model = db.session.scalar(db.select(AuditRectification).where(AuditRectification.code == task_code))
        status_to_code = {"待开始": "pending", "整改跟进": "in_progress", "进行中": "in_progress", "待复核": "reviewing",
                          "整改闭环": "completed", "已完成": "completed", "整改中止": "cancelled"}
        task = ({"code": task_model.code, "projectCode": task_model.project_code, "projectName": task_model.project_name or "",
                 "title": task_model.title, "owner": task_model.owner or "", "auditor": task_model.auditor or "",
                 "dueDate": task_model.due_date.isoformat() if task_model.due_date else "", "status": status_to_code.get(task_model.status, "in_progress"),
                 "progress": 100 if task_model.status in {"整改闭环", "已完成"} else 50,
                 "risk": task_model.risk_level or "M", "issueCodes": task_model.issue_codes_json or [],
                 "rectificationType": task_model.rectification_type or "", "collaborators": task_model.collaborators or "",
                 "departmentL1": task_model.department_l1 or "", "departmentL2": task_model.department_l2 or "",
                 "urgency": task_model.urgency or "", "recoveryPeriod": task_model.recovery_period or "",
                 "expectedDirectRecovery": float(task_model.expected_direct_recovery or 0),
                 "expectedCostRecovery": float(task_model.expected_cost_recovery or 0),
                 "actualDirectRecovery": float(task_model.actual_direct_recovery or 0),
                 "actualCostRecovery": float(task_model.actual_cost_recovery or 0)}
                if task_model else next((item for item in TASKS if item["code"] == task_code), None))
        if not task:
            raise AppError("AUDIT_TASK_NOT_FOUND", "整改任务不存在", 404)
        action = str(data.get("action") or "")
        status = str(data.get("currentStatus") or task["status"])
        transitions = {
            "start": ({"pending"}, "in_progress", "整改跟进"),
            "request_complete": ({"in_progress", "overdue"}, "reviewing", "待复核"),
            "approve": ({"reviewing"}, "completed", "整改闭环"),
            "return": ({"reviewing"}, "in_progress", "整改跟进"),
            "abort": ({"pending", "in_progress", "overdue", "reviewing"}, "cancelled", "整改中止"),
        }
        if action == "extend":
            new_due = self._date(data.get("newDueDate"), "延期完成日期")
            old_due = self._date(task["dueDate"], "原计划完成日期")
            if new_due <= old_due:
                raise AppError("VALIDATION_ERROR", "延期完成日期必须晚于原计划完成日期", 422)
            self._required(data, {"reason": "延期原因"})
            if task_model:
                task_model.due_date = new_due; task_model.notes = str(data["reason"]); db.session.commit()
            return {"persisted": bool(task_model), "record": {**deepcopy(task), "dueDate": new_due.isoformat(),
                    "status": TASK_STATUS_LABELS.get(status, status), "statusCode": status},
                    "event": {"action": action, "operator": self.actor.name, "note": data["reason"]}}
        if action not in transitions:
            raise AppError("VALIDATION_ERROR", "不支持的整改流转操作", 422)
        allowed, target, label = transitions[action]
        if status not in allowed:
            raise AppError("INVALID_STATUS_TRANSITION", f"当前状态不能执行 {action}", 409,
                           {"currentStatus": status, "allowed": sorted(allowed)})
        if action in {"request_complete", "return", "abort"}:
            self._required(data, {"note": "完成说明" if action == "request_complete" else ("中止原因" if action == "abort" else "退回原因")})
        record = {**deepcopy(task), "status": label, "statusCode": target,
                  "progress": 100 if target == "completed" else max(task["progress"], 90) if target == "reviewing" else task["progress"]}
        if task_model:
            task_model.status = label
            task_model.completed_at = date.today() if target == "completed" else None
            task_model.completion_note = str(data.get("note") or task_model.completion_note or "")
            db.session.commit()
        return {"persisted": bool(task_model), "record": record,
                "event": {"action": action, "operator": self.actor.name, "note": str(data.get("note") or "")}}

    def batch_transition_rectifications(self, data: dict) -> dict:
        items = data.get("items")
        if not isinstance(items, list) or not items:
            raise AppError("VALIDATION_ERROR", "请选择至少一项整改任务", 422)
        if len(items) > 100:
            raise AppError("VALIDATION_ERROR", "单次最多处理 100 项整改任务", 422)
        action = str(data.get("action") or "")
        results = []
        for item in items:
            code = str(item.get("code") or "") if isinstance(item, dict) else ""
            payload = {"action": action, "currentStatus": item.get("currentStatus") if isinstance(item, dict) else None,
                       "note": data.get("note"), "reason": data.get("reason") or data.get("note"),
                       "newDueDate": data.get("newDueDate")}
            try:
                result = self.transition_rectification(code, payload)
                results.append({"code": code, "success": True, "persisted": result["persisted"], "record": result["record"], "event": result["event"]})
            except AppError as error:
                results.append({"code": code, "success": False, "errorCode": error.code, "message": error.message})
        success_count = sum(item["success"] for item in results)
        return {"persisted": all(item["success"] and item.get("persisted") for item in results), "action": action, "totalCount": len(results), "successCount": success_count,
                "errorCount": len(results) - success_count, "results": results}

    def validate_recovery(self, data: dict) -> dict:
        self._required(data, {"projectCode": "归属项目", "period": "挽损月份", "type": "成果类型",
                              "amount": "挽损金额", "basis": "确认依据", "confirmer": "业务确认人"})
        project_model = db.session.scalar(db.select(AuditProject).where(AuditProject.code == str(data["projectCode"])))
        project = ({"code": project_model.code, "name": project_model.name} if project_model else
                   next((item for item in PROJECTS if item["code"] == data["projectCode"]), None))
        if not project:
            raise AppError("AUDIT_PROJECT_NOT_FOUND", "归属审计项目不存在", 404)
        period = str(data["period"]).strip()
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", period):
            raise AppError("VALIDATION_ERROR", "挽损月份必须为 YYYY-MM", 422)
        recovery_type = str(data["type"])
        if recovery_type not in {"direct", "cost"}:
            raise AppError("VALIDATION_ERROR", "成果类型仅支持直接挽损或降本挽损", 422)
        amount = self._amount(data["amount"], "挽损金额")
        if amount <= 0:
            raise AppError("VALIDATION_ERROR", "挽损金额必须大于 0", 422)
        if not project_model:
            numbers = [int(match.group(1)) for item in RECOVERIES if (match := re.fullmatch(r"WS\d{4}-(\d+)", item["code"]))]
            return {"persisted": False, "record": {
                "code": f"WS{date.today().year}-{max(numbers, default=0) + 1:03d}", "projectCode": project["code"],
                "projectName": project["name"], "period": period, "type": recovery_type,
                "typeLabel": "直接挽损" if recovery_type == "direct" else "降本挽损", "amount": amount,
                "basis": str(data["basis"]).strip(), "confirmer": str(data["confirmer"]).strip(),
                "auditor": str(data.get("auditor") or self.actor.name).strip(), "statusCode": "pending_business",
                "status": "待业务确认", "evidenceCount": int(data.get("evidenceCount") or 0), "confirmedAt": "",
            }}
        year = date.today().year
        codes = db.session.scalars(db.select(AuditRecovery.code).where(AuditRecovery.code.like(f"WS{year}-%"))).all()
        numbers = [int(match.group(1)) for code in codes if (match := re.fullmatch(rf"WS{year}-(\d+)", code))]
        recovery = AuditRecovery(
            code=f"WS{year}-{max(numbers, default=0) + 1:03d}", project_id=project_model.id,
            project_code=project_model.code, project_name=project_model.name, period=period,
            recovery_type=recovery_type, amount=amount, basis=str(data["basis"]).strip(),
            confirmer=str(data["confirmer"]).strip(), auditor=str(data.get("auditor") or self.actor.name).strip(),
            status="pending_business", evidence_count=int(data.get("evidenceCount") or 0),
            activity_json=[], created_by=self.actor.id,
        )
        db.session.add(recovery)
        db.session.commit()
        return {"persisted": True, "record": self._recovery_record(recovery)}

    def transition_recovery(self, recovery_code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(AuditRecovery).where(AuditRecovery.code == recovery_code))
        recovery = self._recovery_record(model) if model else next((item for item in RECOVERIES if item["code"] == recovery_code), None)
        if not recovery:
            required = {"projectCode": "归属项目", "projectName": "项目名称", "period": "挽损月份", "type": "成果类型",
                        "typeLabel": "成果类型名称", "amount": "挽损金额", "basis": "确认依据", "confirmer": "业务确认人"}
            self._required(data, required)
            recovery = {key: data.get(key) for key in required} | {"code": recovery_code, "auditor": data.get("auditor") or self.actor.name,
                        "evidenceCount": int(data.get("evidenceCount") or 0), "confirmedAt": ""}
        status = str(data.get("currentStatus") or recovery.get("statusCode") or "")
        action = str(data.get("action") or "")
        transitions = {"business_confirm": ("pending_business", "pending_audit", "待审计复核"),
                       "audit_approve": ("pending_audit", "confirmed", "已确认"),
                       "return": ("pending_audit", "pending_business", "待业务确认")}
        if action not in transitions:
            raise AppError("VALIDATION_ERROR", "不支持的挽损流转操作", 422)
        source, target, label = transitions[action]
        if status != source:
            raise AppError("INVALID_STATUS_TRANSITION", f"当前状态不能执行 {action}", 409)
        if action in {"business_confirm", "return"}:
            self._required(data, {"note": "确认说明" if action == "business_confirm" else "退回原因"})
        record = deepcopy(recovery)
        record.update({"statusCode": target, "status": label,
                       "confirmedAt": date.today().isoformat() if target == "confirmed" else ""})
        event = {"action": action, "operator": self.actor.name, "note": str(data.get("note") or ""),
                 "createdAt": datetime.now(timezone.utc).isoformat()}
        if model:
            model.status = target
            model.confirmed_at = date.today() if target == "confirmed" else None
            model.activity_json = [*(model.activity_json or []), event]
            db.session.commit()
            record = self._recovery_record(model)
        return {"persisted": bool(model), "record": record, "event": event}

    @staticmethod
    def _recovery_record(item: AuditRecovery) -> dict:
        labels = {"pending_business": "待业务确认", "pending_audit": "待审计复核", "confirmed": "已确认", "returned": "已退回"}
        return {"code": item.code, "projectCode": item.project_code, "projectName": item.project_name,
                "period": item.period, "type": item.recovery_type,
                "typeLabel": "直接挽损" if item.recovery_type == "direct" else "降本挽损",
                "amount": float(item.amount), "basis": item.basis, "confirmer": item.confirmer,
                "auditor": item.auditor or "", "statusCode": item.status,
                "status": labels.get(item.status, item.status), "evidenceCount": item.evidence_count,
                "confirmedAt": item.confirmed_at.isoformat() if item.confirmed_at else ""}

    def preview_attachment(self, file, data: dict) -> dict:
        self._required(data, {"objectType": "业务类型", "objectCode": "业务编号", "category": "附件分类"})
        object_type = str(data["objectType"])
        object_code = str(data["objectCode"]).strip()
        if object_type not in {"project", "issue", "rectification", "recovery"}:
            raise AppError("VALIDATION_ERROR", "业务类型不支持", 422)
        if not user_can_access_audit_object(self.actor, object_type, object_code):
            raise AppError("PERMISSION_DENIED", "无权向该审计对象上传附件", 403)
        if object_type == "project" and not db.session.scalar(db.select(AuditProject.id).where(AuditProject.code == object_code)):
            if db.session.scalar(db.select(db.func.count(AuditProject.id))):
                raise AppError("AUDIT_PROJECT_NOT_FOUND", "审计项目不存在", 404)
        elif object_type == "issue" and not db.session.scalar(db.select(AuditIssue.id).where(AuditIssue.code == object_code)):
            if db.session.scalar(db.select(db.func.count(AuditIssue.id))):
                raise AppError("AUDIT_ISSUE_NOT_FOUND", "审计问题不存在", 404)
        elif object_type == "rectification" and not db.session.scalar(db.select(AuditRectification.id).where(AuditRectification.code == object_code)):
            if db.session.scalar(db.select(db.func.count(AuditRectification.id))):
                raise AppError("AUDIT_TASK_NOT_FOUND", "整改任务不存在", 404)
        elif object_type == "recovery" and not db.session.scalar(db.select(AuditRecovery.id).where(AuditRecovery.code == object_code)):
            if db.session.scalar(db.select(db.func.count(AuditRecovery.id))):
                raise AppError("AUDIT_RECOVERY_NOT_FOUND", "挽损记录不存在", 404)
        original_name = Path((file.filename or "").replace("\\", "/")).name.strip()
        extension = Path(original_name).suffix.lower().lstrip(".")
        if extension not in {"pdf", "doc", "docx", "xls", "xlsx", "png", "jpg", "jpeg", "zip"}:
            raise AppError("FILE_TYPE_NOT_ALLOWED", "仅支持文档、表格、图片或 ZIP 证据包", 415)
        content = file.read(20 * 1024 * 1024 + 1)
        if not content:
            raise AppError("EMPTY_FILE", "附件内容为空", 422)
        if len(content) > 20 * 1024 * 1024:
            raise AppError("FILE_TOO_LARGE", "单个附件不能超过 20 MB", 422)
        digest = hashlib.sha256(content).hexdigest()
        business_type = f"audit_{object_type}"
        previous = db.session.scalar(db.select(BizAttachment).where(
            BizAttachment.business_type == business_type, BizAttachment.business_id == object_code,
            BizAttachment.category == str(data["category"]), BizAttachment.deleted_at.is_(None),
        ).order_by(BizAttachment.version.desc()))
        version = (previous.version if previous else 0) + 1
        storage_key = f"{business_type}/{uuid4().hex}.{extension}"
        root = Path(current_app.config["UPLOAD_ROOT"]).resolve(); target = (root / storage_key).resolve()
        if root not in target.parents: raise AppError("INVALID_FILE_PATH", "附件路径无效", 400)
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(content)
        model = BizAttachment(business_type=business_type, business_id=object_code, original_name=original_name,
            storage_key=storage_key, mime_type=file.mimetype or "application/octet-stream", size=len(content), sha256=digest,
            category=str(data["category"]), version=version, parent_id=previous.id if previous else None,
            metadata_json={"uploaderName": self.actor.name}, uploader_id=self.actor.id)
        db.session.add(model); db.session.commit()
        return {"persisted": True, "record": self._attachment_record(model)}

    def confirm_import_plan(self, data: dict) -> dict:
        self._required(data, {"originalName": "文件名", "totalCount": "明细总数", "sheetCount": "工作表数量"})
        if int(data.get("errorCount") or 0) > 0:
            raise AppError("IMPORT_HAS_ERRORS", "预检仍有错误，不能生成迁移确认单", 409)
        if int(data["sheetCount"]) != 3:
            raise AppError("IMPORT_SHEET_INCOMPLETE", "项目、问题、整改任务三张表必须全部识别", 409)
        return {"persisted": False, "ticket": {"code": f"AUDIT-IMPORT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                "originalName": str(data["originalName"]), "totalCount": int(data["totalCount"]),
                "status": "awaiting_migration", "statusLabel": "待整体迁移", "createdBy": self.actor.name,
                "createdAt": datetime.now(timezone.utc).isoformat()}}

    @staticmethod
    def import_schema() -> dict:
        return {"templateCode": "audit-project-workbook", "version": "2026.11", "persisted": True,
                "downloadPath": "/api/v2/audit/imports/template",
                "sheets": [
                    {"code": "projects", "aliases": ["项目", "🚩项目"], "required": ["项目编码", "项目名称", "项目状态"],
                     "optional": ["项目负责人", "项目成员", "项目类型", "项目等级", "项目来源", "覆盖部门", "立项时间", "计划结项时间", "项目概述", "实际直接挽损", "实际降本挽损"]},
                    {"code": "issues", "aliases": ["问题", "问题发现", "☑️问题发现"], "required": ["问题编码", "归属项目", "问题概要"],
                     "optional": ["审计项目名称", "审计人员", "一级/二级/三级风险类型", "涉及部门", "问题详情", "风险等级", "问题发现时间", "损失金额", "预计可挽损金额"],
                     "relations": ["归属项目必须存在于项目 Sheet"]},
                    {"code": "rectifications", "aliases": ["整改任务", "⏩️整改任务"], "required": ["任务编码", "归属项目", "任务项"],
                     "optional": ["业务整改负责人", "审计跟进人", "预计完成时间", "整改状态", "归属问题", "预计/实际挽损"],
                     "relations": ["归属项目必须存在", "归属问题可用逗号分隔且应能在问题 Sheet 找到"]},
                ], "rules": ["可下载与现用《审计项目管理系统》一致的三表模板", "编码不可重复", "日期统一为 YYYY-MM-DD", "风险等级支持 H/M/L", "也可直接上传现用台账工作簿"]}

    def add_progress(self, data: dict) -> dict:
        self._required(data, {"taskCode": "整改任务", "content": "进度说明"})
        task_model = db.session.scalar(db.select(AuditRectification).where(AuditRectification.code == str(data["taskCode"])))
        task = ({"code": task_model.code} if task_model else next((item for item in TASKS if item["code"] == data["taskCode"]), None))
        if not task:
            raise AppError("AUDIT_TASK_NOT_FOUND", "整改任务不存在", 404)
        content = str(data["content"]).strip()
        if len(content) > 500:
            raise AppError("VALIDATION_ERROR", "进度说明不能超过 500 字", 422)
        progress = AuditRectificationProgress(task_id=task_model.id, task_code=task_model.code, content=content,
            attachments_json=data.get("attachments") or [], operator_id=self.actor.id, operator_name=self.actor.name) if task_model else None
        if progress: db.session.add(progress); db.session.commit()
        event = {"id": progress.id if progress else f'preview-{task["code"]}-{int(datetime.now().timestamp())}', "taskCode": task["code"],
                 "operator": self.actor.name, "content": content,
                 "createdAt": progress.created_at.replace(tzinfo=timezone.utc).isoformat() if progress else datetime.now(timezone.utc).isoformat(), "attachments": data.get("attachments") or []}
        return {"persisted": bool(progress), "record": event}

    def closure_check(self, project_code: str) -> dict:
        project_model = db.session.scalar(db.select(AuditProject).where(AuditProject.code == project_code))
        project = ({"code": project_model.code} if project_model else next((item for item in PROJECTS if item["code"] == project_code), None))
        if not project:
            raise AppError("AUDIT_PROJECT_NOT_FOUND", "审计项目不存在", 404)
        if project_model:
            issue_rows = db.session.scalars(db.select(AuditIssue).where(AuditIssue.project_code == project_code)).all()
            task_rows = db.session.scalars(db.select(AuditRectification).where(AuditRectification.project_code == project_code)).all()
            issue_blockers = [{"type":"issue","code":item.code,"title":item.summary,"reason":"问题尚未关闭"} for item in issue_rows if (item.raw_json or {}).get("status") != "closed"]
            task_blockers = [{"type":"rectification","code":item.code,"title":item.title,"reason":"整改任务尚未完成"} for item in task_rows if item.status not in {"整改闭环","已完成","整改中止"}]
        else:
            issue_blockers = [{"type": "issue", "code": item["code"], "title": item["summary"], "reason": "问题尚未关闭"} for item in ISSUES if item["projectCode"] == project_code and item["status"] != "closed"]
            task_blockers = [{"type": "rectification", "code": item["code"], "title": item["title"], "reason": "整改任务尚未完成"} for item in TASKS if item["projectCode"] == project_code and item["status"] not in {"completed", "cancelled"}]
        blockers = issue_blockers + task_blockers
        return {"projectCode": project_code, "canClose": not blockers, "blockerCount": len(blockers),
                "blockers": blockers, "checkedAt": datetime.now(timezone.utc).isoformat(), "persisted": bool(project_model)}

    @staticmethod
    def _attachment_record(item: BizAttachment) -> dict:
        object_type = item.business_type.removeprefix("audit_")
        return {"id": item.id, "objectType": object_type, "objectCode": item.business_id,
                "category": item.category, "name": item.original_name, "mimeType": item.mime_type,
                "size": item.size, "sha256": item.sha256, "version": item.version,
                "parentVersion": item.version - 1 if item.parent_id else None,
                "uploader": (item.metadata_json or {}).get("uploaderName", ""),
                "uploadedAt": item.created_at.replace(tzinfo=timezone.utc).isoformat(), "persisted": True}

    @staticmethod
    def _required(data: dict, fields: dict[str, str]) -> None:
        missing = [label for key, label in fields.items() if not str(data.get(key) or "").strip()]
        if missing:
            raise AppError("VALIDATION_ERROR", f'请填写：{"、".join(missing)}', 422, {"missing": missing})

    @staticmethod
    def _date(value, label: str) -> date:
        try:
            return date.fromisoformat(str(value))
        except ValueError as error:
            raise AppError("VALIDATION_ERROR", f"{label}必须为 YYYY-MM-DD", 422) from error

    @staticmethod
    def _amount(value, label: str) -> float:
        try:
            amount = float(value or 0)
        except (TypeError, ValueError) as error:
            raise AppError("VALIDATION_ERROR", f"{label}必须是数字", 422) from error
        if amount < 0:
            raise AppError("VALIDATION_ERROR", f"{label}不能小于 0", 422)
        return amount

    def _can_view_all(self) -> bool:
        return user_can_view_all_audit(self.actor)

    @staticmethod
    def _summary(projects: list[dict], issues: list[dict], tasks: list[dict]) -> dict:
        project_codes = {item["code"] for item in projects}
        issue_codes = {item["code"] for item in issues}
        linked = sum(bool(issue_codes.intersection(item.get("issueCodes", []))) for item in tasks)
        direct = sum(float(item["directRecovery"]) for item in projects)
        cost = sum(float(item["costRecovery"]) for item in projects)
        return {
            "projectCount": len(projects),
            "activeProjectCount": sum(
                item.get("statusCode", item.get("status")) == "active" for item in projects
            ),
            "issueCount": len(issues), "highRiskIssueCount": sum(item["risk"] == "H" for item in issues),
            "pendingDetailCount": sum(
                item.get("statusCode", item.get("status")) == "pending_detail" for item in issues
            ),
            "taskCount": len(tasks),
            "overdueTaskCount": sum(
                item.get("statusCode", item.get("status")) == "overdue" for item in tasks
            ),
            "taskCompletionRate": round(
                sum(item.get("statusCode", item.get("status")) == "completed" for item in tasks)
                / len(tasks) * 100, 1
            ) if tasks else 0,
            "linkedTaskCount": linked, "directRecovery": direct, "costRecovery": cost,
            "projectCoverageCount": len(project_codes),
        }
