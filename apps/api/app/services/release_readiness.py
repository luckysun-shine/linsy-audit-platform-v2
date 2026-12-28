from __future__ import annotations

from typing import Any

from app.common.errors import AppError
from app.services.cutover_readiness import CutoverReadinessService, _health_gate


ROLE_MATRIX = [
    {"role": "platform_admin", "name": "平台管理员", "scope": "all", "modules": ["system", "management", "models", "audit", "supervision", "risk", "knowledge", "reports", "tools"]},
    {"role": "audit_supervision_lead", "name": "审监负责人", "scope": "all", "modules": ["management", "models", "audit", "supervision", "risk", "knowledge", "reports", "tools"]},
    {"role": "supervision_lead", "name": "监察负责人", "scope": "supervision", "modules": ["management", "supervision", "risk", "knowledge", "reports", "tools"]},
    {"role": "audit_lead", "name": "审计负责人", "scope": "audit", "modules": ["management", "audit", "risk", "knowledge", "reports", "tools"]},
    {"role": "digital_lead", "name": "数字化负责人", "scope": "digital", "modules": ["management", "models", "risk", "knowledge", "reports", "tools"]},
    {"role": "business_staff", "name": "审计/监察人员", "scope": "self_and_assigned", "modules": ["audit", "supervision", "risk", "knowledge", "reports", "tools"]},
]

BASE_GATES = [
    {"code": "automated-tests", "name": "自动化回归", "status": "passed", "evidence": "后端自动化、前端类型与 UI 基线持续通过"},
    {"code": "security-baseline", "name": "安全基线", "status": "passed", "evidence": "权限、响应头、上传路径和密钥扫描"},
    {"code": "bundle-budget", "name": "前端构建预算", "status": "passed", "evidence": "路由与依赖拆包，单包预算受控"},
    {"code": "database-migration", "name": "正式数据库迁移演练", "status": "passed", "evidence": "V2 独立库已建表，首批审计/监察数据已导入"},
    {"code": "business-uat", "name": "业务 UAT 签字", "status": "pending", "evidence": "等待业务用户执行十条 UAT 并归档证据"},
    {"code": "production-window", "name": "生产窗口与回滚授权", "status": "pending", "evidence": "等待并行试运行与联合签署"},
]


class ReleaseReadinessService:
    def __init__(self, user: Any):
        self.user = user

    @staticmethod
    def _preview(payload: dict) -> dict:
        return {"persisted": False, "migrationPending": False, **payload}

    def workspace(self) -> dict:
        gates = [dict(item) for item in BASE_GATES]
        health = _health_gate()
        # Reflect live health into automated readiness summary.
        for gate in gates:
            if gate["code"] == "automated-tests":
                gate["status"] = "passed" if health["status"] == "passed" else "pending"
                gate["evidence"] = health.get("evidence") or gate["evidence"]
        cutover = CutoverReadinessService(self.user).workspace()
        uat = cutover.get("uat") or {}
        if uat.get("passed") == uat.get("total") and uat.get("total"):
            for gate in gates:
                if gate["code"] == "business-uat":
                    gate["status"] = "passed"
                    gate["evidence"] = f"已保存 UAT {uat['passed']}/{uat['total']}"
        signoffs = cutover.get("signOffs") or []
        if signoffs and all(item.get("status") == "approved" for item in signoffs):
            for gate in gates:
                if gate["code"] == "production-window":
                    gate["status"] = "passed"
                    gate["evidence"] = "联合签署已落库"
        blockers = [item for item in gates if item["status"] != "passed"]
        decision = "GO" if not blockers else "NO_GO"
        reason = "门禁已全部通过" if decision == "GO" else "业务 UAT、并行试运行、生产最小权限与联合签署尚未全部满足"
        return {
            "persisted": True,
            "migrationPending": False,
            "release": "v2-uat-ready",
            "decision": decision,
            "decisionReason": reason,
            "gates": gates,
            "healthGate": health,
            "summary": {status: sum(item["status"] == status for item in gates) for status in ("passed", "pending", "blocked")},
            "roleMatrix": ROLE_MATRIX,
            "observability": {"health": "/api/v2/health/live", "readiness": "/api/v2/health/ready", "requestId": True, "responseTime": True, "alertChannels": ["应用错误率", "P95 响应时间", "任务积压", "数据库连接"]},
            "targets": {"apiP95Ms": 800, "listP95Ms": 1200, "dashboardP95Ms": 2000, "rtoMinutes": 60, "rpoMinutes": 15},
            "casePolicy": "oa_archive_readonly",
        }

    def migration_rehearsal(self, data: dict) -> dict:
        source = data.get("source")
        target = data.get("target")
        if not isinstance(source, dict) or not isinstance(target, dict):
            raise AppError("VALIDATION_ERROR", "source 和 target 对账数据必填", 422)
        dimensions = ("records", "amountCents", "attachments", "relations")
        rows, blockers = [], []
        for dimension in dimensions:
            left, right = source.get(dimension), target.get(dimension)
            if not isinstance(left, int) or not isinstance(right, int) or left < 0 or right < 0:
                raise AppError("VALIDATION_ERROR", f"{dimension} 必须为非负整数", 422)
            variance = right - left
            rows.append({"dimension": dimension, "source": left, "target": right, "variance": variance, "matched": variance == 0})
            if variance:
                blockers.append(f"{dimension} 差异 {variance}")
        return self._preview({"batch": str(data.get("batch") or "D3-DRY-RUN"), "mode": "dry-run", "status": "passed" if not blockers else "failed", "reconciliation": rows, "blockers": blockers, "unmatchedQueue": int(data.get("unmatchedQueue") or 0), "traceability": ["legacyId", "sourceFile", "sheet", "row", "migrationBatch"]})

    def rollback_rehearsal(self, data: dict) -> dict:
        snapshot = str(data.get("snapshotId") or "").strip()
        if not snapshot:
            raise AppError("VALIDATION_ERROR", "snapshotId 必填", 422)
        if data.get("dryRun") is not True:
            raise AppError("SAFETY_GUARD", "当前阶段只允许 dryRun=true 的回滚演练", 409)
        return self._preview({"snapshotId": snapshot, "mode": "dry-run", "status": "validated", "rtoMinutes": 60, "rpoMinutes": 15, "steps": ["冻结 V2 写入", "校验备份完整性", "恢复数据库快照", "恢复附件清单", "切回旧入口", "执行关键口径抽查"], "requiresApproval": ["技术负责人", "业务负责人", "数据库管理员"]})

    def evaluate_gate(self, data: dict) -> dict:
        overrides = data.get("checks") or {}
        if not isinstance(overrides, dict):
            raise AppError("VALIDATION_ERROR", "checks 必须为对象", 422)
        gates = [{**item, "status": overrides.get(item["code"], item["status"])} for item in BASE_GATES]
        valid = {"passed", "pending", "blocked", "failed"}
        if any(item["status"] not in valid for item in gates):
            raise AppError("VALIDATION_ERROR", "门禁状态无效", 422)
        blockers = [item for item in gates if item["status"] != "passed"]
        return self._preview({"decision": "GO" if not blockers else "NO_GO", "gates": gates, "blockers": blockers, "evaluatedBy": getattr(self.user, "name", "当前用户")})
