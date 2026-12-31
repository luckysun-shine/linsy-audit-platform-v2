from __future__ import annotations

from collections import Counter
from datetime import date, datetime

from app.extensions import db
from app.models import (
    AuditIssue, AuditProject, AuditRecovery, AuditRectification,
    DataRequirement, ManagementConsultation, ManagementMonthlyPlan, ManagementWorkDetail,
    ModelProject, ModelRunRecord, SupervisionCase, WeeklyReport,
)


ROLE_KEYS = {"chief", "inspectionLead", "auditLead", "digitalLead", "inspector", "auditor"}
ROLE_NAMES = {
    "chief": "审监负责人", "inspectionLead": "监察负责人", "auditLead": "审计负责人",
    "digitalLead": "数字化负责人", "inspector": "监察人员", "auditor": "审计人员",
}
ROLE_CODE_MAP = {
    "chief": {"platform_admin", "audit_supervision_lead", "management_lead", "chief"},
    "inspectionLead": {"inspection_lead", "supervision_lead"},
    "auditLead": {"audit_lead"},
    "digitalLead": {"digital_lead", "model_admin"},
    "inspector": {"inspector", "supervision_staff"},
    "auditor": {"auditor", "audit_staff", "legacy_auditor"},
}


def resolve_dashboard_role(user, requested: str | None = None) -> tuple[str, bool]:
    can_switch = "*" in user.permission_codes
    if can_switch and requested in ROLE_KEYS:
        return requested, True
    codes = {role.code for role in user.roles}
    for key in ("chief", "inspectionLead", "auditLead", "digitalLead", "inspector", "auditor"):
        if codes & ROLE_CODE_MAP[key]:
            return key, can_switch
    role_names = " ".join(role.name for role in user.roles)
    for keyword, key in (("审监负责人", "chief"), ("监察负责人", "inspectionLead"), ("审计负责人", "auditLead"),
                         ("数字化负责人", "digitalLead"), ("监察人员", "inspector"), ("审计人员", "auditor")):
        if keyword in role_names:
            return key, can_switch
    permissions = user.permission_codes
    if "models:project:read" in permissions and "management:ledger:read" not in permissions:
        return "digitalLead", can_switch
    return "chief", can_switch


def _months(period: str, count: int = 6) -> list[str]:
    year, month = map(int, period.split("-"))
    result = []
    for offset in range(count - 1, -1, -1):
        value = year * 12 + month - 1 - offset
        result.append(f"{value // 12:04d}-{value % 12 + 1:02d}")
    return result


def _scope_months(period: str, scope: str) -> list[str]:
    year, month = map(int, period.split("-"))
    if scope == "year":
        return [f"{year:04d}-{value:02d}" for value in range(1, month + 1)]
    if scope == "quarter":
        start = (month - 1) // 3 * 3 + 1
        return [f"{year:04d}-{value:02d}" for value in range(start, min(start + 3, month + 1))]
    return [period]


def _month_label(value: str) -> str:
    return f"{int(value[-2:])}月"


def _percent(part: int, total: int) -> int:
    return round(part / total * 100) if total else 0


def _metric(key: str, label: str, value: str, note: str, path: str, tone: str = "blue") -> dict:
    return {"key": key, "label": label, "value": value, "note": note, "path": path, "tone": tone}


def _focus(title: str, meta: str, status: str, tone: str, path: str) -> dict:
    return {"title": title, "meta": meta, "status": status, "tone": tone, "path": path}


class ManagementDashboardService:
    def __init__(self, user, role_key: str, period: str, scope: str = "month"):
        self.user, self.role_key, self.period, self.scope = user, role_key, period, scope
        self.today = date.today()
        self.months = _scope_months(period, scope)
        self.trend_months = _months(period)
        self.person_only = role_key in {"inspector", "auditor"}

    def build(self, can_switch: bool) -> dict:
        plans = self._plans()
        consultations = self._consultations()
        requirements = self._requirements()
        work_details = self._work_details()
        reports = self._reports()
        projects = self._projects()
        runs = self._runs(projects)
        metrics = self._metrics(plans, consultations, requirements, work_details, reports, projects, runs)
        return {
            "roleKey": self.role_key, "roleName": ROLE_NAMES[self.role_key], "canSwitchRole": can_switch,
            "user": self.user.name, "scope": self._scope_text(), "period": self.period, "periodScope": self.scope,
            "updatedAt": self._updated_at(plans + consultations + requirements + work_details + reports + projects + runs),
            "metrics": metrics,
            "trend": self._trend(plans, requirements, reports),
            "focus": self._focus_items(plans, consultations, requirements, reports, projects, runs),
            "pipeline": self._pipeline(plans, consultations, requirements, work_details, projects),
            "workload": self._workload(plans, consultations, requirements, work_details),
        }

    def _plans(self):
        rows = db.session.scalars(db.select(ManagementMonthlyPlan).where(
            ManagementMonthlyPlan.period.in_(self.months), ManagementMonthlyPlan.deleted_at.is_(None)
        )).all()
        if self.role_key in {"auditLead", "auditor"}:
            rows = [row for row in rows if "审计" in row.module]
        elif self.role_key in {"inspectionLead", "inspector"}:
            rows = [row for row in rows if "监察" in row.module]
        elif self.role_key == "digitalLead":
            rows = [row for row in rows if any(key in row.module for key in ("数字", "模型", "数据"))]
        if self.person_only:
            rows = [row for row in rows if row.owner == self.user.name or self.user.name in (row.collaborators or "")]
        return rows

    def _consultations(self):
        rows = db.session.scalars(db.select(ManagementConsultation).where(
            ManagementConsultation.period.in_(self.months), ManagementConsultation.deleted_at.is_(None)
        )).all()
        if self.person_only:
            rows = [row for row in rows if row.handler == self.user.name]
        return rows

    def _requirements(self):
        rows = db.session.scalars(db.select(DataRequirement).where(DataRequirement.deleted_at.is_(None))).all()
        rows = [row for row in rows if row.requested_on.strftime("%Y-%m") in self.months]
        if self.person_only:
            rows = [row for row in rows if row.assignee == self.user.name or row.requester == self.user.name]
        return rows

    def _work_details(self):
        rows = db.session.scalars(db.select(ManagementWorkDetail).where(ManagementWorkDetail.period.in_(self.months))).all()
        if self.role_key in {"auditLead", "auditor"}:
            rows = [row for row in rows if row.detail_type == "audit_recovery"]
        elif self.role_key in {"inspectionLead", "inspector"}:
            rows = [row for row in rows if row.detail_type in {"inspection", "major_risk"}]
        elif self.role_key == "digitalLead":
            rows = [row for row in rows if row.detail_type == "digital"]
        if self.person_only:
            rows = [row for row in rows if row.owner == self.user.name]
        return rows

    def _reports(self):
        rows = db.session.scalars(db.select(WeeklyReport).where(WeeklyReport.deleted_at.is_(None))).all()
        if self.role_key in {"auditLead", "auditor"}:
            rows = [row for row in rows if "审计" in row.department]
        elif self.role_key in {"inspectionLead", "inspector"}:
            rows = [row for row in rows if "监察" in row.department]
        elif self.role_key == "digitalLead":
            rows = [row for row in rows if "数字" in row.department]
        return rows[:200]

    def _projects(self):
        rows = db.session.scalars(db.select(ModelProject).where(ModelProject.deleted_at.is_(None))).all()
        if self.person_only:
            rows = [row for row in rows if row.owner == self.user.name]
        return rows

    def _runs(self, projects):
        project_ids = [row.id for row in projects]
        if not project_ids:
            return []
        return db.session.scalars(db.select(ModelRunRecord).where(ModelRunRecord.project_id.in_(project_ids))).all()

    def _metrics(self, plans, consultations, requirements, work_details, reports, projects, runs):
        plan_done = sum(row.status == "completed" for row in plans)
        req_done = sum(row.status == "completed" for row in requirements)
        consult_done = sum(row.status == "completed" for row in consultations)
        total = len(plans) + len(requirements) + len(consultations)
        done = plan_done + req_done + consult_done
        overdue = sum(bool(row.end_date and row.end_date < self.today and row.status not in {"completed", "cancelled"}) for row in plans)
        overdue += sum(bool(row.expected_date and row.expected_date < self.today and row.status not in {"completed", "cancelled"}) for row in requirements)
        risk_reports = sum(row.risk_count > 0 for row in reports)
        failed_runs = sum(row.status in {"failed", "error"} for row in runs)
        success_runs = sum(row.status in {"success", "completed"} for row in runs)
        if self.role_key == "digitalLead":
            return [
                _metric("models", "运行模型", str(sum(row.status != "disabled" for row in projects)), f"共备案 {len(projects)} 个项目", "/models/projects", "blue"),
                _metric("success", "模型运行成功率", f"{_percent(success_runs, len(runs))}%", f"失败任务 {failed_runs} 次", "/models/projects", "green"),
                _metric("requirements", "待交付数据需求", str(len(requirements) - req_done), f"{overdue} 项已逾期", "/models/data-requirements", "orange"),
                _metric("warnings", "运行与交付预警", str(failed_runs + overdue), "失败任务与逾期需求合计", "/models/projects", "red"),
            ]
        if self.role_key in {"auditLead", "auditor"}:
            audit = self._audit_ledger_metrics()
            amount = audit["confirmedRecovery"]
            if amount <= 0:
                amount = sum(float(row.amount or 0) for row in work_details)
            recovery_note = (
                f"台账确认 {audit['confirmedCount']} 笔"
                if audit["projectCount"]
                else f"部门台账 {len(work_details)} 笔记录"
            )
            return [
                _metric(
                    "projects",
                    "在审项目",
                    str(audit["activeProjects"] or len(plans)),
                    f"台账项目 {audit['projectCount']} · 计划 {len(plans)} 项" if audit["projectCount"] else f"已完成计划 {plan_done} 项",
                    "/audit/projects",
                    "blue",
                ),
                _metric(
                    "issues",
                    "高风险问题",
                    str(audit["highRiskIssues"]),
                    f"逾期整改 {audit['overdueTasks']} 项",
                    "/audit/issues",
                    "red",
                ),
                _metric("focus", "待处理事项", str(total - done + audit["overdueTasks"]), f"周报风险 {risk_reports} 项", "/management/weekly-overview", "orange"),
                _metric("recovery", "确认挽损", f"{amount / 10000:.1f}万", recovery_note, "/audit/recoveries", "purple"),
            ]
        if self.role_key in {"inspectionLead", "inspector"}:
            inspection = self._inspection_ledger_metrics()
            active_details = sum(row.status not in {"completed", "closed", "cancelled"} for row in work_details)
            active_cases = inspection["activeCases"] if inspection["caseCount"] else active_details
            return [
                _metric(
                    "cases",
                    "监察在办案件",
                    str(active_cases),
                    f"台账案件 {inspection['caseCount']} 件" if inspection["caseCount"] else f"部门台账 {len(work_details)} 项",
                    "/inspection/cases",
                    "red",
                ),
                _metric("plans", "本期监察计划", str(len(plans)), f"完成率 {_percent(plan_done, len(plans))}%", "/management/monthly-plan", "blue"),
                _metric("risks", "周报风险关注", str(risk_reports), f"共同步 {len(reports)} 份周报", "/management/weekly-overview", "orange"),
                _metric("overdue", "逾期协调事项", str(overdue + inspection["overdueCases"]), "计划与案件统一口径", "/management/department-ledger", "purple"),
            ]
        audit = self._audit_ledger_metrics()
        inspection = self._inspection_ledger_metrics()
        business_active = audit["activeProjects"] + inspection["activeCases"]
        return [
            _metric(
                "active",
                "在办审监事项",
                str(total - done + business_active),
                f"计划/咨询/需求 {total - done} · 项目/案件 {business_active}",
                "/management/department-ledger",
                "blue",
            ),
            _metric("closure", "审监任务闭环率", f"{_percent(done, total)}%", f"已闭环 {done} 项", "/management/department-ledger", "green"),
            _metric("risks", "风险与协调关注", str(risk_reports + overdue + audit["overdueTasks"] + inspection["overdueCases"]), f"计划逾期 {overdue} · 审计逾期 {audit['overdueTasks']} · 案件超期 {inspection['overdueCases']}", "/management/weekly-overview", "red"),
            _metric("digital", "模型与数据需求", f"{len(projects)} / {len(requirements)}", f"失败运行 {failed_runs} 次", "/models/projects", "purple"),
        ]

    def _audit_ledger_metrics(self) -> dict:
        projects = db.session.scalars(db.select(AuditProject)).all()
        if self.person_only:
            name = self.user.name
            projects = [row for row in projects if name in f"{row.owner or ''}、{row.members or ''}"]
        project_codes = {row.code for row in projects}
        issues = db.session.scalars(db.select(AuditIssue)).all()
        tasks = db.session.scalars(db.select(AuditRectification)).all()
        recoveries = db.session.scalars(db.select(AuditRecovery)).all()
        if project_codes:
            issues = [row for row in issues if row.project_code in project_codes]
            tasks = [row for row in tasks if row.project_code in project_codes]
            recoveries = [row for row in recoveries if row.project_code in project_codes]
        elif self.person_only:
            issues, tasks, recoveries = [], [], []
        active_statuses = {"进行中", "结项中", "active", "closing"}
        closed_statuses = {"结项", "已结项", "已取消", "closed", "cancelled"}
        active_projects = sum(row.status in active_statuses or row.status not in closed_statuses for row in projects)
        # Prefer explicit active labels when present.
        labeled_active = sum(row.status in {"进行中", "结项中", "active", "closing"} for row in projects)
        if labeled_active or any(row.status in closed_statuses for row in projects):
            active_projects = labeled_active
        overdue_tasks = 0
        for row in tasks:
            status = row.status or ""
            if status in {"整改闭环", "已完成", "整改中止", "已取消"}:
                continue
            if status in {"已逾期"} or (row.due_date and row.due_date < self.today):
                overdue_tasks += 1
        confirmed = [
            row for row in recoveries
            if (row.status or "") in {"已确认", "confirmed"} or getattr(row, "confirmed_at", None)
        ]
        return {
            "projectCount": len(projects),
            "activeProjects": active_projects,
            "highRiskIssues": sum((row.risk_level or "") == "H" for row in issues),
            "overdueTasks": overdue_tasks,
            "confirmedRecovery": sum(float(row.amount or 0) for row in confirmed),
            "confirmedCount": len(confirmed),
        }

    def _inspection_ledger_metrics(self) -> dict:
        cases = db.session.scalars(db.select(SupervisionCase)).all()
        if self.person_only:
            name = self.user.name
            cases = [
                row for row in cases
                if name in f"{row.lead or ''}、{row.assistants or ''}"
                or name in ((row.raw_header_json or {}).get("accessList") or [])
                or name in ((row.raw_header_json or {}).get("members") or [])
            ]
        closed = {"已结案", "closed", "结案"}
        active_cases = sum((row.status or "") not in closed for row in cases)
        overdue_cases = 0
        for row in cases:
            if (row.status or "") in closed:
                continue
            accepted = row.accepted_at
            if accepted and (self.today - accepted).days > 60:
                overdue_cases += 1
        return {"caseCount": len(cases), "activeCases": active_cases, "overdueCases": overdue_cases}

    def _trend(self, plans, requirements, reports):
        if self.role_key == "digitalLead":
            total = [sum(row.requested_on.strftime("%Y-%m") == month for row in requirements) for month in self.trend_months]
            complete = [sum(row.requested_on.strftime("%Y-%m") == month and row.status == "completed" for row in requirements) for month in self.trend_months]
            return {"title": "数据需求受理与交付趋势", "seriesA": "受理需求", "seriesB": "完成交付", "labels": list(map(_month_label, self.trend_months)), "a": total, "b": complete}
        total = [sum(row.period == month for row in plans) for month in self.trend_months]
        complete = [sum(row.period == month and row.status == "completed" for row in plans) for month in self.trend_months]
        return {"title": "计划任务与闭环趋势", "seriesA": "计划任务", "seriesB": "完成任务", "labels": list(map(_month_label, self.trend_months)), "a": total, "b": complete}

    def _focus_items(self, plans, consultations, requirements, reports, projects, runs):
        items = []
        for row in sorted(plans, key=lambda item: (item.status not in {"risk", "overdue"}, item.end_date or date.max)):
            if row.status in {"completed", "cancelled"}:
                continue
            is_late = bool(row.end_date and row.end_date < self.today)
            items.append(_focus(row.primary_project, f"{row.module} · {row.owner}", "已逾期" if is_late else f"进度 {row.progress}%", "danger" if is_late else "warning", "/management/monthly-plan"))
        for row in requirements:
            if row.status in {"completed", "cancelled"}:
                continue
            late = bool(row.expected_date and row.expected_date < self.today)
            items.append(_focus(row.title, f"数据需求 · {row.assignee or '待分配'}", "已逾期" if late else "待交付", "danger" if late else "info", "/models/data-requirements"))
        for row in reports:
            if row.risk_count:
                items.append(_focus(row.subject, f"{row.department} · 风险 {row.risk_count} 项", "待关注", "warning", "/management/weekly-overview"))
        for row in runs:
            if row.status in {"failed", "error"}:
                project = next((item for item in projects if item.id == row.project_id), None)
                items.append(_focus(project.name if project else row.run_code, row.message or "模型运行失败", "需处理", "danger", "/models/projects"))
        if not items:
            for row in consultations:
                if row.status != "completed":
                    items.append(_focus(row.content[:80], f"咨询类工作 · {row.handler or '待分配'}", "待处理", "info", "/management/consultations"))
        return items[:5]

    def _pipeline(self, plans, consultations, requirements, work_details, projects):
        if self.role_key == "digitalLead":
            values = [
                ("规划 / 开发", sum(row.status in {"planning", "developing"} for row in projects), "模型项目"),
                ("正常运行", sum(row.status in {"active", "running"} for row in projects), "模型项目"),
                ("需求处理中", sum(row.status == "processing" for row in requirements), "数据需求"),
                ("等待验收", sum(row.status == "acceptance" for row in requirements), "数据需求"),
            ]
        else:
            all_statuses = [row.status for row in plans] + [row.status for row in consultations] + [row.status for row in requirements] + [row.status for row in work_details]
            values = [
                ("待确认", sum(value in {"pending", "supplement"} for value in all_statuses), "尚未开始"),
                ("推进中", sum(value in {"active", "processing", "in_progress"} for value in all_statuses), "正常推进"),
                ("风险 / 逾期", sum(value in {"risk", "overdue", "blocked"} for value in all_statuses), "计划、咨询、需求和部门台账"),
                ("已完成", sum(value in {"completed", "closed"} for value in all_statuses), "本期闭环"),
            ]
        tones = ["purple", "blue", "orange", "green"]
        return [{"label": label, "count": count, "note": note, "tone": tones[index]} for index, (label, count, note) in enumerate(values)]

    def _workload(self, plans, consultations, requirements, work_details):
        counter = Counter()
        for row in plans:
            if row.owner:
                counter[row.owner] += 1
        for row in consultations:
            if row.handler:
                counter[row.handler] += 1
        for row in requirements:
            if row.assignee:
                counter[row.assignee] += 1
        for row in work_details:
            if row.owner:
                counter[row.owner] += 1
        top = counter.most_common(5)
        maximum = max((count for _, count in top), default=1)
        return [{"label": name, "note": f"{count} 项在本统计周期", "value": round(count / maximum * 100)} for name, count in top]

    def _scope_text(self):
        if self.person_only:
            return f"仅本人负责或参与事项（{self.user.name}）"
        if self.role_key == "digitalLead":
            return "模型项目、数据需求和运行记录"
        if self.role_key in {"auditLead", "inspectionLead"}:
            return f"全部{ROLE_NAMES[self.role_key][:2]}条线数据"
        return "全公司审监业务汇总数据"

    @staticmethod
    def _updated_at(rows):
        values = [row.updated_at for row in rows if getattr(row, "updated_at", None)]
        return max(values).isoformat() if values else datetime.now().isoformat(timespec="seconds")
