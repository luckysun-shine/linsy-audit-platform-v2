from __future__ import annotations

from typing import Any

from app.common.errors import AppError


UAT_CASES = [
    {"code": "UAT-01", "role": "平台管理员", "scenario": "用户、角色、范围和风险配置", "status": "passed", "owner": "系统管理员", "evidence": "自动化与预演记录"},
    {"code": "UAT-02", "role": "审监负责人", "scenario": "管理驾驶舱与台账下钻", "status": "pending", "owner": "审监负责人", "evidence": ""},
    {"code": "UAT-03", "role": "审计负责人", "scenario": "审计项目完整闭环", "status": "pending", "owner": "审计负责人", "evidence": ""},
    {"code": "UAT-04", "role": "监察负责人", "scenario": "线索、案件和调查闭环", "status": "pending", "owner": "监察负责人", "evidence": ""},
    {"code": "UAT-05", "role": "数字化负责人", "scenario": "模型、SQL、周期和运行记录", "status": "pending", "owner": "数字化负责人", "evidence": ""},
    {"code": "UAT-06", "role": "业务人员", "scenario": "月度台账填报与月份联动", "status": "pending", "owner": "业务代表", "evidence": ""},
    {"code": "UAT-07", "role": "管理者", "scenario": "邮箱同步、AI 分析和复核", "status": "pending", "owner": "管理者代表", "evidence": ""},
    {"code": "UAT-08", "role": "全员", "scenario": "知识检索、草稿和发布流程", "status": "pending", "owner": "知识管理员", "evidence": ""},
    {"code": "UAT-09", "role": "授权用户", "scenario": "报表订阅、导出和任务控制", "status": "pending", "owner": "报表用户", "evidence": ""},
    {"code": "UAT-10", "role": "授权用户", "scenario": "四项工具额度、任务和结果", "status": "pending", "owner": "工具用户", "evidence": ""},
]

SIGN_OFFS = [
    {"role": "business", "name": "业务负责人", "status": "pending"},
    {"role": "product", "name": "产品负责人", "status": "pending"},
    {"role": "technology", "name": "技术负责人", "status": "approved"},
    {"role": "security", "name": "安全负责人", "status": "approved"},
    {"role": "operations", "name": "运维负责人", "status": "pending"},
]

PRODUCTION_CHECKS = [
    {"code": "secrets", "name": "生产密钥独立且达标", "status": "passed", "source": "启动强校验"},
    {"code": "cookies", "name": "HTTPS 与安全 Cookie", "status": "passed", "source": "生产配置强校验"},
    {"code": "cors", "name": "CORS 精确白名单", "status": "passed", "source": "生产配置强校验"},
    {"code": "database", "name": "数据库账号最小权限", "status": "pending", "source": "等待 DBA 确认"},
    {"code": "storage", "name": "附件存储与备份路径", "status": "pending", "source": "等待运维确认"},
    {"code": "alerts", "name": "监控告警接收人", "status": "pending", "source": "等待值班表"},
]


class CutoverReadinessService:
    def __init__(self, user: Any): self.user = user

    @staticmethod
    def _preview(payload: dict) -> dict: return {"persisted": False, "migrationPending": True, **payload}

    def workspace(self) -> dict:
        cases, signoffs, checks = [dict(item) for item in UAT_CASES], [dict(item) for item in SIGN_OFFS], [dict(item) for item in PRODUCTION_CHECKS]
        return self._preview({
            "release": "v2-cutover-candidate", "decision": "NO_GO", "phase": "uat-preparation",
            "defects": {"blocker": 0, "high": 0, "medium": 3, "low": 7},
            "uat": {"cases": cases, "passed": sum(item["status"] == "passed" for item in cases), "total": len(cases)},
            "productionChecks": checks,
            "initialization": {"mode": "preview", "users": 128, "roles": 8, "organizations": 36, "dataScopes": 164, "unmatched": 4},
            "migration": {"batch": "D4", "baseline": "blocked", "incremental": "blocked", "reason": "尚未获授权创建 V2 表和执行正式迁移"},
            "parallelRun": {"status": "not_started", "requiredDays": 7, "completedDays": 0, "targets": ["管理看板", "审计看板", "监察看板", "风险覆盖率", "高频报表"]},
            "rollout": [
                {"stage": "internal", "name": "项目组内测", "traffic": 5, "durationHours": 4, "status": "ready"},
                {"stage": "leaders", "name": "负责人灰度", "traffic": 20, "durationHours": 8, "status": "blocked"},
                {"stage": "business", "name": "业务人员灰度", "traffic": 50, "durationHours": 24, "status": "blocked"},
                {"stage": "full", "name": "全量切换", "traffic": 100, "durationHours": 168, "status": "blocked"},
            ],
            "legacyEntries": {"current": "read_write", "planned": "readonly_then_redirect", "rollbackWindowHours": 24},
            "signOffs": signoffs,
            "blockers": ["D4 正式迁移未授权", "9 项业务 UAT 未完成", "生产参数仍有 3 项待确认", "并行试运行尚未开始", "联合签署未完成"],
        })

    def record_uat(self, case_code: str, data: dict) -> dict:
        case = next((dict(item) for item in UAT_CASES if item["code"] == case_code), None)
        if not case: raise AppError("NOT_FOUND", "UAT 用例不存在", 404)
        status = str(data.get("status") or "")
        if status not in {"passed", "failed", "blocked"}: raise AppError("VALIDATION_ERROR", "UAT 结果状态无效", 422)
        evidence = str(data.get("evidence") or "").strip()
        if not evidence: raise AppError("VALIDATION_ERROR", "UAT 证据或说明必填", 422)
        case.update(status=status, evidence=evidence, tester=str(data.get("tester") or getattr(self.user, "name", "当前用户")))
        return self._preview({"case": case})

    def production_preflight(self, data: dict) -> dict:
        supplied = data.get("checks")
        if not isinstance(supplied, dict): raise AppError("VALIDATION_ERROR", "checks 必须为对象", 422)
        rows = []
        for item in PRODUCTION_CHECKS:
            status = supplied.get(item["code"], item["status"])
            if status not in {"passed", "pending", "failed"}: raise AppError("VALIDATION_ERROR", f"{item['code']} 状态无效", 422)
            rows.append({**item, "status": status})
        blockers = [item for item in rows if item["status"] != "passed"]
        return self._preview({"status": "passed" if not blockers else "blocked", "checks": rows, "blockers": blockers})

    def initialization_preview(self, data: dict) -> dict:
        fields = ("users", "roles", "organizations", "dataScopes")
        counts = {}
        for field in fields:
            value = data.get(field)
            if not isinstance(value, int) or value < 0: raise AppError("VALIDATION_ERROR", f"{field} 必须为非负整数", 422)
            counts[field] = value
        unmatched = data.get("unmatched", 0)
        if not isinstance(unmatched, int) or unmatched < 0: raise AppError("VALIDATION_ERROR", "unmatched 必须为非负整数", 422)
        return self._preview({"mode": "preview", "counts": counts, "unmatched": unmatched, "status": "passed" if unmatched == 0 else "needs_confirmation", "writeOperations": 0})

    def rollout_preview(self, data: dict) -> dict:
        stages = data.get("stages")
        if not isinstance(stages, list) or not stages: raise AppError("VALIDATION_ERROR", "stages 必须为非空数组", 422)
        previous = 0
        for item in stages:
            traffic = item.get("traffic") if isinstance(item, dict) else None
            if not isinstance(traffic, int) or traffic <= previous or traffic > 100: raise AppError("VALIDATION_ERROR", "灰度流量必须递增且不超过 100", 422)
            previous = traffic
        if previous != 100: raise AppError("VALIDATION_ERROR", "最终阶段流量必须为 100", 422)
        return self._preview({"status": "validated", "stages": stages, "thresholds": {"errorRatePercent": 2, "apiP95Ms": 1600, "taskBacklogGrowthMinutes": 15}, "automaticRollback": False, "requiresManualApproval": True})

    def legacy_mode_preview(self, data: dict) -> dict:
        mode = str(data.get("mode") or "")
        if mode not in {"readonly", "redirect"}: raise AppError("VALIDATION_ERROR", "旧入口模式仅支持 readonly 或 redirect", 422)
        if data.get("dryRun") is not True: raise AppError("SAFETY_GUARD", "当前只允许 dryRun=true 的旧入口切换预演", 409)
        return self._preview({"mode": mode, "status": "validated", "applied": False, "rollbackWindowHours": 24, "rollbackMode": "read_write"})

    def sign_off(self, role: str, data: dict) -> dict:
        item = next((dict(row) for row in SIGN_OFFS if row["role"] == role), None)
        if not item: raise AppError("NOT_FOUND", "签署角色不存在", 404)
        decision = str(data.get("decision") or "")
        if decision not in {"approved", "rejected"}: raise AppError("VALIDATION_ERROR", "签署结论无效", 422)
        note = str(data.get("note") or "").strip()
        if not note: raise AppError("VALIDATION_ERROR", "签署说明必填", 422)
        item.update(status=decision, note=note, signer=getattr(self.user, "name", "当前用户"))
        return self._preview({"signOff": item})

    def cutover_evaluation(self, data: dict) -> dict:
        required = ("zeroBlockers", "productionReady", "migrationPassed", "uatPassed", "parallelRunPassed", "allSigned")
        checks = {key: data.get(key) is True for key in required}
        blockers = [key for key, passed in checks.items() if not passed]
        return self._preview({"decision": "GO" if not blockers else "NO_GO", "checks": checks, "blockers": blockers, "productionMutationAuthorized": False})
