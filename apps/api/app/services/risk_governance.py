from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timezone
from typing import Any

from app.common.errors import AppError


RISK_TYPES = [
    {"id": 1, "level1": "廉洁风险", "level2": "利益冲突", "level3": "员工与供应商存在未申报关联关系", "remark": "适用于采购、招商和合作商管理。", "example": "员工近亲属控制的企业参与公司采购。", "modifyDescription": "初始化风险分类口径", "adjuster": "林智远", "version": 3, "updatedAt": "2026-11-02", "status": "active", "referenceCount": 18},
    {"id": 2, "level1": "廉洁风险", "level2": "商业贿赂", "level3": "收受合作方财物或不当利益", "remark": "识别员工利用职务便利收受不当利益。", "example": "供应商通过购物卡影响采购决策。", "modifyDescription": "补充识别案例", "adjuster": "何静", "version": 2, "updatedAt": "2026-10-28", "status": "active", "referenceCount": 12},
    {"id": 3, "level1": "经营管理风险", "level2": "渠道管理", "level3": "经销商业绩跨区域转移", "remark": "识别调整订单归属转移业绩。", "example": "将 A 区域订单录入 B 区域。", "modifyDescription": "新增渠道管理分类", "adjuster": "阿元", "version": 1, "updatedAt": "2026-10-25", "status": "active", "referenceCount": 9},
    {"id": 4, "level1": "经营管理风险", "level2": "采购管理", "level3": "采购询比价过程不充分", "remark": "适用于寻源、询价和定标过程。", "example": "采购项目仅有单一报价。", "modifyDescription": "调整分类表述", "adjuster": "林智远", "version": 4, "updatedAt": "2026-11-01", "status": "active", "referenceCount": 24},
    {"id": 5, "level1": "财务合规风险", "level2": "费用真实性", "level3": "虚构业务事项报销费用", "remark": "识别报销事项与实际业务不一致。", "example": "未实际出差但提交住宿发票。", "modifyDescription": "初始化风险分类口径", "adjuster": "何静", "version": 2, "updatedAt": "2026-10-20", "status": "active", "referenceCount": 31},
    {"id": 6, "level1": "财务合规风险", "level2": "资金安全", "level3": "违规占用或挪用公司资金", "remark": "适用于备用金和项目资金。", "example": "长期占用备用金且无业务凭证。", "modifyDescription": "补充适用范围", "adjuster": "陈凯", "version": 3, "updatedAt": "2026-10-30", "status": "active", "referenceCount": 7},
    {"id": 7, "level1": "信息安全风险", "level2": "数据安全", "level3": "敏感经营数据未经授权对外传输", "remark": "覆盖客户、价格和经营报表。", "example": "使用个人网盘发送经营数据。", "modifyDescription": "新增信息安全类型", "adjuster": "阿元", "version": 1, "updatedAt": "2026-11-03", "status": "active", "referenceCount": 16},
    {"id": 8, "level1": "信息安全风险", "level2": "账号权限", "level3": "离职或转岗人员权限未及时回收", "remark": "适用于系统、数据库和邮箱账号。", "example": "员工离职后仍可登录系统。", "modifyDescription": "优化风险名称", "adjuster": "阿元", "version": 2, "updatedAt": "2026-10-31", "status": "active", "referenceCount": 22},
]

RISK_HISTORY = {
    1: [{"version": 2, "level3": "员工与合作方存在未申报关联", "remark": "原适用口径。", "modifyDescription": "历史有效版本", "adjuster": "何静", "updatedAt": "2026-09-30"}],
    4: [{"version": 3, "level3": "采购询价不充分", "remark": "旧名称。", "modifyDescription": "历史有效版本", "adjuster": "林智远", "updatedAt": "2026-09-18"}],
}

CONFIGS = {
    "partner": {"subject": "partner", "versionCode": "PARTNER-3.1", "status": "published", "name": "合作商五维风险模型", "weights": {"基础信息": 15, "财务经营": 20, "交易行为": 30, "人员关系": 25, "供应链": 10}, "thresholds": {"medium": 45, "high": 75}, "indicators": [{"code": "P-REL-01", "name": "内部人员关联", "dimension": "人员关系", "weight": 22, "threshold": 1, "enabled": True}, {"code": "P-TRADE-01", "name": "价格偏离", "dimension": "交易行为", "weight": 18, "threshold": 15, "enabled": True}], "publishedAt": "2026-11-01", "publishedBy": "林智远"},
    "employee": {"subject": "employee", "versionCode": "EMP-3.2", "status": "published", "name": "员工动态风险模型", "weights": {"岗位固有风险": 35, "动态行为风险": 40, "关联与历史风险": 25}, "thresholds": {"medium": 45, "high": 75}, "indicators": [{"code": "E-ATT-01", "name": "异常考勤", "dimension": "动态行为风险", "weight": 8, "threshold": 5, "enabled": True}, {"code": "E-REL-01", "name": "合作商关联", "dimension": "关联与历史风险", "weight": 20, "threshold": 1, "enabled": True}], "publishedAt": "2026-11-02", "publishedBy": "何静"},
    "position": {"subject": "position", "versionCode": "V2026.11", "status": "published", "name": "岗位固有风险模型", "weights": {"管理权限": 25, "资金价格": 25, "外部合作": 20, "敏感数据": 20, "特殊事项": 10}, "thresholds": {"medium": 40, "high": 70}, "indicators": [{"code": "POS-01", "name": "资金审批权限", "dimension": "资金价格", "weight": 15, "threshold": 1, "enabled": True}], "publishedAt": "2026-11-01", "publishedBy": "林智远"},
}

ASSESSMENT_TASKS = [
    {"code": "RISK-TASK-2026111001", "subject": "partner", "mode": "incremental", "modeLabel": "增量评估", "statusCode": "completed", "status": "已完成", "scheduledAt": "2026-11-10 02:00", "startedAt": "2026-11-10 02:00", "finishedAt": "2026-11-10 02:06", "total": 126, "success": 126, "failed": 0, "retryOf": "", "operator": "系统调度"},
    {"code": "RISK-TASK-2026110901", "subject": "partner", "mode": "full", "modeLabel": "全量评估", "statusCode": "failed", "status": "部分失败", "scheduledAt": "2026-11-09 01:00", "startedAt": "2026-11-09 01:00", "finishedAt": "2026-11-09 01:18", "total": 3268, "success": 3251, "failed": 17, "retryOf": "", "operator": "何静"},
]

COVERAGE_CASES = [
    {"id": 1, "description": "经销商业绩跨区域转移", "date": "2026-10-18", "source": "监察案件", "level1": "经营管理风险", "level2": "渠道管理", "level3": "业绩归属不真实", "department": "大家居新零售事业部", "status": "跟进中", "owner": "嫣嫣", "detail": "订单履约门店与归属门店不一致。"},
    {"id": 2, "description": "采购询比价过程不充分", "date": "2026-10-12", "source": "审计项目", "level1": "经营管理风险", "level2": "采购管理", "level3": "采购询比价过程不充分", "department": "采购中心", "status": "跟进中", "owner": "鲁大师", "detail": "部分项目只有单一报价。"},
    {"id": 3, "description": "员工使用个人网盘传输经营数据", "date": "2026-09-28", "source": "监察案件", "level1": "信息安全风险", "level2": "数据安全", "level3": "敏感数据违规外传", "department": "信息与数字化中心", "status": "已关闭", "owner": "生豪", "detail": "敏感经营数据未经审批对外传输。"},
    {"id": 4, "description": "费用附件重复使用", "date": "2026-10-30", "source": "审计项目", "level1": "财务合规风险", "level2": "费用真实性", "level3": "虚构业务事项报销费用", "department": "财经中心", "status": "跟进中", "owner": "凳33", "detail": "多笔报销影像特征一致。"},
    {"id": 5, "description": "员工与供应商存在未申报关系", "date": "2026-11-03", "source": "监察案件", "level1": "廉洁风险", "level2": "利益冲突", "level3": "员工与供应商存在未申报关联关系", "department": "采购中心", "status": "跟进中", "owner": "何静", "detail": "紧急联系人与供应商历史联系人一致。"},
]

COVERAGE_RECTIFICATIONS = [
    {"id": 1, "caseId": 1, "suggestion": "完善订单业绩归属校验规则", "source": "监察案件", "category": "系统控制", "department": "大家居新零售事业部", "dueDate": "2026-11-30", "status": "跟进中", "owner": "嫣嫣"},
    {"id": 2, "caseId": 2, "suggestion": "完善采购比价和例外审批", "source": "审计项目", "category": "流程优化", "department": "采购中心", "dueDate": "2026-11-20", "status": "跟进中", "owner": "鲁大师"},
    {"id": 3, "caseId": 3, "suggestion": "上线敏感数据外发审批", "source": "监察案件", "category": "系统控制", "department": "信息与数字化中心", "dueDate": "2026-10-30", "status": "已关闭", "owner": "阿元"},
]


class RiskGovernanceService:
    """Sprint 8 contract adapter; all mutations are session previews only."""

    def __init__(self, actor): self.actor = actor

    def workspace(self) -> dict:
        return {"source": "migration-preview", "migrationPending": True, "persisted": False,
                "taxonomy": deepcopy(RISK_TYPES), "taxonomyHistory": deepcopy(RISK_HISTORY),
                "configs": deepcopy(CONFIGS), "assessmentTasks": deepcopy(ASSESSMENT_TASKS),
                "coverage": self.coverage(), "permissions": {"scope": "all" if self._can_view_all() else "self"}}

    def upsert_taxonomy(self, data: dict) -> dict:
        self._required(data, {"level1": "一级风险", "level2": "二级风险", "level3": "三级风险类型", "modifyDescription": "调整说明"})
        record_id = int(data.get("id") or 0)
        current = next((deepcopy(item) for item in RISK_TYPES if item["id"] == record_id), None)
        duplicate = next((item for item in RISK_TYPES if item["id"] != record_id and all(item[key] == str(data[key]).strip() for key in ("level1", "level2", "level3"))), None)
        if duplicate: raise AppError("RISK_TYPE_DUPLICATE", "相同三级风险类型已经存在", 409)
        if current:
            record = {**current, **{key: str(data.get(key) or "").strip() for key in ("level1", "level2", "level3", "remark", "example", "modifyDescription")},
                      "version": current["version"] + 1, "adjuster": self.actor.name, "updatedAt": date.today().isoformat()}
        else:
            record = {"id": max(item["id"] for item in RISK_TYPES) + 1, **{key: str(data.get(key) or "").strip() for key in ("level1", "level2", "level3", "remark", "example", "modifyDescription")},
                      "adjuster": self.actor.name, "version": 1, "updatedAt": date.today().isoformat(), "status": "active", "referenceCount": 0}
        return {"persisted": False, "record": record, "previous": current}

    def disable_taxonomy(self, risk_id: int, data: dict) -> dict:
        current = self._risk(risk_id)
        if current["referenceCount"] > 0 and data.get("action") == "delete":
            raise AppError("RISK_TYPE_IN_USE", "风险类型已被业务引用，只能停用不能删除", 409, {"referenceCount": current["referenceCount"]})
        self._required(data, {"reason": "停用原因"})
        return {"persisted": False, "record": {**current, "status": "disabled", "version": current["version"] + 1,
                "modifyDescription": str(data["reason"]), "adjuster": self.actor.name, "updatedAt": date.today().isoformat()}}

    def rollback_taxonomy(self, risk_id: int, data: dict) -> dict:
        current = self._risk(risk_id); target_version = int(data.get("targetVersion") or 0)
        history = RISK_HISTORY.get(risk_id, [])
        target = next((item for item in history if item["version"] == target_version), None)
        if not target: raise AppError("RISK_VERSION_NOT_FOUND", "目标历史版本不存在", 404)
        return {"persisted": False, "record": {**current, **target, "id": current["id"], "version": current["version"] + 1,
                "modifyDescription": f"由 V{current['version']} 回滚至 V{target_version}", "adjuster": self.actor.name, "updatedAt": date.today().isoformat()}}

    def validate_config(self, subject: str, data: dict) -> dict:
        config = self._config(subject, data)
        weights = config.get("weights") or {}
        if not isinstance(weights, dict) or sum(float(value) for value in weights.values()) != 100:
            raise AppError("RISK_WEIGHT_INVALID", "风险权重合计必须为 100%", 422)
        thresholds = config.get("thresholds") or {}
        medium, high = int(thresholds.get("medium") or 0), int(thresholds.get("high") or 0)
        if not 0 < medium < high <= 100: raise AppError("RISK_THRESHOLD_INVALID", "风险阈值必须满足 0 < 中风险 < 高风险 ≤ 100", 422)
        indicators = config.get("indicators") or []
        if not indicators: raise AppError("RISK_INDICATOR_REQUIRED", "至少配置一个风险指标", 422)
        codes = [str(item.get("code") or "") for item in indicators]
        if any(not code for code in codes) or len(codes) != len(set(codes)): raise AppError("RISK_INDICATOR_DUPLICATE", "指标编码必填且不能重复", 422)
        return {"persisted": False, "valid": True, "subject": subject, "summary": {"weightTotal": 100, "indicatorCount": len(indicators), "thresholds": thresholds}}

    def simulate_config(self, subject: str, data: dict) -> dict:
        config = self._config(subject, data); self.validate_config(subject, config)
        samples = data.get("samples") or [{"code": "SAMPLE-001", "signals": 3}, {"code": "SAMPLE-002", "signals": 1}, {"code": "SAMPLE-003", "signals": 0}]
        if not isinstance(samples, list) or not 1 <= len(samples) <= 500: raise AppError("VALIDATION_ERROR", "试算样本应为 1 至 500 条", 422)
        medium, high = int(config["thresholds"]["medium"]), int(config["thresholds"]["high"])
        results = []
        for index, sample in enumerate(samples):
            score = min(100, int(sample.get("score") or int(sample.get("signals") or 0) * 24 + (index * 7) % 23))
            level = "high" if score >= high else "medium" if score >= medium else "low"
            results.append({"code": str(sample.get("code") or f"SAMPLE-{index + 1:03d}"), "score": score, "level": level})
        return {"persisted": False, "subject": subject, "sampleCount": len(results), "distribution": {level: sum(item["level"] == level for item in results) for level in ("high", "medium", "low")}, "results": results}

    def publish_config(self, subject: str, data: dict) -> dict:
        self._required(data, {"versionCode": "版本编码", "publishNote": "发布说明"})
        config = self._config(subject, data); self.validate_config(subject, config)
        return {"persisted": False, "record": {**config, "subject": subject, "status": "published", "versionCode": str(data["versionCode"]),
                "publishedAt": datetime.now(timezone.utc).isoformat(), "publishedBy": self.actor.name, "publishNote": str(data["publishNote"])}}

    def schedule_assessment(self, data: dict) -> dict:
        self._required(data, {"mode": "评估模式", "scheduledAt": "计划执行时间"})
        if data["mode"] not in {"full", "incremental"}: raise AppError("VALIDATION_ERROR", "评估模式仅支持全量或增量", 422)
        self._datetime(data["scheduledAt"], "计划执行时间")
        code = f"RISK-TASK-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        return {"persisted": False, "record": {"code": code, "subject": "partner", "mode": data["mode"],
                "modeLabel": "全量评估" if data["mode"] == "full" else "增量评估", "statusCode": "scheduled", "status": "待执行",
                "scheduledAt": str(data["scheduledAt"]), "startedAt": "", "finishedAt": "", "total": 0, "success": 0, "failed": 0,
                "retryOf": "", "operator": self.actor.name}}

    def retry_assessment(self, task_code: str) -> dict:
        task = next((deepcopy(item) for item in ASSESSMENT_TASKS if item["code"] == task_code), None)
        if not task: raise AppError("RISK_TASK_NOT_FOUND", "评估任务不存在", 404)
        if task["failed"] <= 0: raise AppError("RISK_TASK_NOT_RETRYABLE", "任务没有失败记录，无需重跑", 409)
        return {"persisted": False, "record": {**task, "code": f"{task_code}-R1", "mode": "retry_failed", "modeLabel": "失败重跑",
                "statusCode": "scheduled", "status": "待执行", "scheduledAt": datetime.now(timezone.utc).isoformat(), "startedAt": "", "finishedAt": "",
                "total": task["failed"], "success": 0, "failed": 0, "retryOf": task_code, "operator": self.actor.name}}

    def coverage(self) -> dict:
        cases = deepcopy(COVERAGE_CASES if self._can_view_all() else [item for item in COVERAGE_CASES if item["owner"] == self.actor.name])
        case_ids = {item["id"] for item in cases}; rectifications = deepcopy([item for item in COVERAGE_RECTIFICATIONS if item["caseId"] in case_ids])
        risk_total = len({item["level1"] for item in RISK_TYPES if item["status"] == "active"}); covered_risks = len({item["level1"] for item in cases})
        department_base = 10; covered_departments = len({item["department"] for item in cases})
        return {"persisted": False, "scope": "all" if self._can_view_all() else "self", "snapshot": {"code": "COVERAGE-2026-11-10", "asOf": "2026-11-10 09:30", "period": "2026-06~2026-11", "formulaVersion": "COV-2.1"},
                "formula": {"riskCoverage": "已发生一级风险数 / 生效一级风险总数", "departmentCoverage": "已发现风险一级部门数 / 纳入口径一级部门总数", "closureRate": "已验证关闭整改数 / 纳入闭环整改总数"},
                "summary": {"caseCount": len(cases), "rectificationCount": len(rectifications), "riskCoverage": round(covered_risks / max(risk_total, 1) * 100),
                            "departmentCoverage": round(covered_departments / department_base * 100), "closedCount": sum(item["status"] == "已关闭" for item in rectifications),
                            "closureRate": round(sum(item["status"] == "已关闭" for item in rectifications) / max(len(rectifications), 1) * 100)},
                "departmentCards": self._department_cards(cases, rectifications), "riskStructure": self._risk_structure(cases),
                "cases": cases, "rectifications": rectifications}

    def create_snapshot(self, data: dict) -> dict:
        self._required(data, {"period": "统计期间", "formulaVersion": "口径版本"})
        current = self.coverage()
        return {"persisted": False, "snapshot": {**current["snapshot"], "code": f"COVERAGE-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                "period": str(data["period"]), "formulaVersion": str(data["formulaVersion"]), "createdBy": self.actor.name,
                "createdAt": datetime.now(timezone.utc).isoformat()}, "summary": current["summary"]}

    def drilldown(self, dimension: str, value: str) -> dict:
        if dimension not in {"department", "risk", "source", "status", "owner"}: raise AppError("VALIDATION_ERROR", "不支持的下钻维度", 422)
        field = {"risk": "level1"}.get(dimension, dimension)
        coverage = self.coverage(); rows = [item for item in coverage["cases"] if str(item.get(field) or "") == value]
        return {"persisted": False, "dimension": dimension, "value": value, "count": len(rows), "rows": rows,
                "relatedRectifications": [item for item in coverage["rectifications"] if item["caseId"] in {row["id"] for row in rows}]}

    def _config(self, subject: str, data: dict) -> dict:
        if subject not in CONFIGS: raise AppError("RISK_SUBJECT_NOT_SUPPORTED", "风险配置对象不支持", 404)
        return {**deepcopy(CONFIGS[subject]), **{key: deepcopy(data[key]) for key in ("weights", "thresholds", "indicators", "name") if key in data}}

    @staticmethod
    def _risk(risk_id: int) -> dict:
        record = next((deepcopy(item) for item in RISK_TYPES if item["id"] == risk_id), None)
        if not record: raise AppError("RISK_TYPE_NOT_FOUND", "风险类型不存在", 404)
        return record

    def _can_view_all(self) -> bool:
        codes = set(self.actor.permission_codes); roles = {role.code for role in self.actor.roles}
        return "*" in codes or "risk:governance:all" in codes or bool(roles & {"admin", "platform_admin", "test_admin"})

    @staticmethod
    def _department_cards(cases: list, rectifications: list) -> list:
        names = sorted({item["department"] for item in cases}); result = []
        for name in names:
            items = [item for item in cases if item["department"] == name]; tasks = [item for item in rectifications if item["department"] == name]
            result.append({"department": name, "caseCount": len(items), "highRiskCount": sum(item["level1"] in {"廉洁风险", "信息安全风险"} for item in items),
                           "openCount": sum(item["status"] != "已关闭" for item in items), "rectificationCount": len(tasks),
                           "closureRate": round(sum(item["status"] == "已关闭" for item in tasks) / max(len(tasks), 1) * 100)})
        return sorted(result, key=lambda item: (-item["caseCount"], item["department"]))

    @staticmethod
    def _risk_structure(cases: list) -> list:
        names = sorted({item["level1"] for item in cases}); return [{"risk": name, "count": sum(item["level1"] == name for item in cases),
                "openCount": sum(item["level1"] == name and item["status"] != "已关闭" for item in cases)} for name in names]

    @staticmethod
    def _required(data: dict, fields: dict[str, str]) -> None:
        missing = [label for key, label in fields.items() if not str(data.get(key) or "").strip()]
        if missing: raise AppError("VALIDATION_ERROR", f"请填写：{'、'.join(missing)}", 422, {"missing": missing})

    @staticmethod
    def _datetime(value: Any, label: str) -> datetime:
        try: return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError as error: raise AppError("VALIDATION_ERROR", f"{label}格式无效", 422) from error
