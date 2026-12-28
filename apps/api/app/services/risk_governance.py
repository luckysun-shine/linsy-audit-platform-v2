from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import func, text

from app.common.errors import AppError
from app.extensions import db
from app.models import (
    AuditIssue, AuditRectification, RiskCoverageSnapshot, RiskType, RiskTypeHistory, SupervisionCaseRisk,
)
from app.models.system import utcnow

DEPARTMENT_COVERAGE_BASE = 10
CLOSED_ISSUE_STATUSES = {"closed", "已关闭", "整改闭环"}
CLOSED_TASK_STATUSES = {"completed", "closed", "整改闭环", "已完成", "已关闭"}
OPEN_TASK_STATUSES = {"overdue", "已逾期", "整改跟进", "进行中", "待开始", "pending", "in_progress", "reviewing", "待复核"}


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
    """Risk taxonomy and coverage snapshots are persisted. Employee/partner model config stay previews."""

    def __init__(self, actor):
        self.actor = actor
        self._references: tuple[dict, dict, dict] | None = None

    def workspace(self) -> dict:
        return {"source": "migration-preview", "migrationPending": True, "persisted": False,
                "taxonomyPersisted": True, "taxonomySource": "database",
                "taxonomy": [self._to_record(row) for row in self._types()],
                "taxonomyHistory": {},
                "configs": deepcopy(CONFIGS), "assessmentTasks": deepcopy(ASSESSMENT_TASKS),
                "coverage": self.coverage(), "permissions": {"scope": "all" if self._can_view_all() else "self"}}

    def upsert_taxonomy(self, data: dict) -> dict:
        record_id = int(data.get("id") or 0)
        fields = {"level1": "一级风险", "level2": "二级风险", "level3": "三级风险类型"}
        if record_id:
            fields["modifyDescription"] = "调整说明"
        self._required(data, fields)
        current = self._active(record_id) if record_id else None
        previous = self._to_record(current) if current else None
        values = self._values(data, current)
        self._ensure_unique(values["level1_risk"], values["level2_risk"], values["level3_risk"], current.id if current else None)
        now = utcnow()
        if current:
            self._archive(current, "update", now)
            self._apply(current, values, current.version + 1, now)
            record = current
        else:
            record = RiskType(version=1, is_active=True, created_at=now, updated_at=now, **values)
            db.session.add(record)
        db.session.commit()
        return {"persisted": True, "record": self._to_record(record), "previous": previous}

    def disable_taxonomy(self, risk_id: int, data: dict) -> dict:
        current = self._active(risk_id)
        record = self._to_record(current)
        if record["referenceCount"] > 0 and data.get("action") == "delete":
            raise AppError("RISK_TYPE_IN_USE", "风险类型已被业务引用，只能停用不能删除", 409, {"referenceCount": record["referenceCount"]})
        self._required(data, {"reason": "停用原因"})
        now = utcnow()
        self._archive(current, "delete", now)
        current.is_active = False
        current.modify_description = str(data["reason"]).strip()
        current.adjuster = self._adjuster(data, current.adjuster)
        current.updated_at = now
        db.session.commit()
        return {"persisted": True, "record": self._to_record(current)}

    def rollback_taxonomy(self, risk_id: int, data: dict) -> dict:
        current = self._active(risk_id)
        target_version = int(data.get("targetVersion") or 0)
        history_id = int(data.get("historyId") or 0)
        if history_id:
            target = db.session.get(RiskTypeHistory, history_id)
            if not target or target.risk_type_id != current.id:
                target = None
        else:
            target = db.session.scalar(
                db.select(RiskTypeHistory)
                .where(RiskTypeHistory.risk_type_id == current.id, RiskTypeHistory.version == target_version)
                .order_by(RiskTypeHistory.created_at.desc())
            )
        if not target:
            raise AppError("RISK_VERSION_NOT_FOUND", "目标历史版本不存在", 404)
        target_version = target.version
        self._ensure_unique(target.level1_risk, target.level2_risk, target.level3_risk, current.id)
        now = utcnow()
        description = f"由 V{current.version} 回滚至 V{target_version}"
        self._archive(current, "update", now)
        self._apply(current, {
            "level1_risk": target.level1_risk, "level2_risk": target.level2_risk, "level3_risk": target.level3_risk,
            "remark": target.remark, "example": target.example, "modify_description": description,
            "adjuster": self.actor.name,
        }, current.version + 1, now)
        db.session.commit()
        return {"persisted": True, "record": self._to_record(current)}

    def taxonomy_history(self, risk_id: int) -> dict:
        current = db.session.get(RiskType, risk_id)
        if not current:
            raise AppError("RISK_TYPE_NOT_FOUND", "风险类型不存在", 404)
        rows = db.session.scalars(
            db.select(RiskTypeHistory).where(RiskTypeHistory.risk_type_id == risk_id).order_by(RiskTypeHistory.version.desc())
        ).all()
        return {"persisted": True, "current": self._to_record(current), "items": [self._history_record(current, row) for row in rows]}

    def import_workbook(self, stream, filename: str) -> dict:
        if not str(filename or "").lower().endswith(".xlsx"):
            raise AppError("VALIDATION_ERROR", "请上传 .xlsx 文件", 422)
        try:
            workbook = load_workbook(stream, read_only=True, data_only=True)
            sheet = workbook.active
            rows = list(sheet.iter_rows(values_only=True))
        except Exception as error:
            raise AppError("VALIDATION_ERROR", "Excel 文件无法读取", 422) from error
        if not rows:
            raise AppError("VALIDATION_ERROR", "导入文件没有表头", 422)
        header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
        missing = [name for name in ("一级风险", "二级风险", "三级风险") if name not in header]
        if missing:
            raise AppError("VALIDATION_ERROR", f"文件缺少必需列: {'、'.join(missing)}", 422)
        indexes = {name: header.index(name) for name in header if name}
        created = updated = 0
        errors: list[str] = []
        for offset, raw in enumerate(rows[1:], start=2):
            if raw is None or all(cell is None or str(cell).strip() == "" for cell in raw):
                continue
            try:
                payload = {
                    "level1": self._cell(raw, indexes, "一级风险"),
                    "level2": self._cell(raw, indexes, "二级风险"),
                    "level3": self._cell(raw, indexes, "三级风险"),
                    "remark": self._cell(raw, indexes, "备注"),
                    "example": self._cell(raw, indexes, "例子") or self._cell(raw, indexes, "典型案例"),
                    "modifyDescription": "批量导入",
                    "adjuster": self.actor.name,
                }
                if not payload["level1"] or not payload["level2"] or not payload["level3"]:
                    raise AppError("VALIDATION_ERROR", "一级风险、二级风险、三级风险不能为空", 422)
                with db.session.begin_nested():
                    existing = self._find_active(payload["level1"], payload["level2"], payload["level3"])
                    self._write_import_row(existing, payload)
                if existing:
                    updated += 1
                else:
                    created += 1
            except AppError as error:
                errors.append(f"第{offset}行: {error.message}")
        db.session.commit()
        return {"persisted": True, "created": created, "updated": updated, "failed": len(errors), "errors": errors[:20]}

    def copy_legacy(self, rows: list[dict], histories: list[dict], refresh: bool = False) -> dict:
        inserted = skipped = refreshed = 0
        history_inserted = history_skipped = 0
        warnings: list[str] = []
        existing_ids = set(db.session.scalars(db.select(RiskType.id)).all())
        for row in rows:
            risk_id = int(row["id"])
            values = self._legacy_type_values(row)
            if not values["level1_risk"] or not values["level2_risk"] or not values["level3_risk"]:
                skipped += 1
                warnings.append(f"风险类型 {risk_id} 缺少三级分类，已跳过")
                continue
            if risk_id in existing_ids and not refresh:
                skipped += 1
                continue
            if risk_id in existing_ids:
                current = db.session.get(RiskType, risk_id)
                for key, value in values.items():
                    setattr(current, key, value)
                current.legacy_id = risk_id
                refreshed += 1
            else:
                db.session.add(RiskType(id=risk_id, legacy_id=risk_id, **values))
                existing_ids.add(risk_id)
                inserted += 1
        db.session.flush()
        known_history = set(db.session.scalars(
            db.select(RiskTypeHistory.legacy_id).where(RiskTypeHistory.legacy_id.is_not(None))
        ).all())
        for row in histories:
            history_id = int(row["id"]) if row.get("id") is not None else None
            risk_id = int(row["risk_type_id"])
            if risk_id not in existing_ids:
                history_skipped += 1
                continue
            if history_id is not None and history_id in known_history and not refresh:
                history_skipped += 1
                continue
            payload = self._legacy_history_values(row, risk_id, history_id)
            if history_id is not None and history_id in known_history:
                current = db.session.scalar(db.select(RiskTypeHistory).where(RiskTypeHistory.legacy_id == history_id))
                for key, value in payload.items():
                    setattr(current, key, value)
            else:
                db.session.add(RiskTypeHistory(**payload))
                history_inserted += 1
                if history_id is not None:
                    known_history.add(history_id)
        db.session.commit()
        self._sync_autoincrement()
        return {
            "inserted": inserted, "refreshed": refreshed, "skipped": skipped,
            "historyInserted": history_inserted, "historySkipped": history_skipped,
            "warnings": warnings[:20],
        }

    @staticmethod
    def taxonomy_template() -> BytesIO:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "风险类型"
        sheet.append(["一级风险", "二级风险", "三级风险", "备注", "例子"])
        sheet.append(["经营管理风险", "渠道管理", "经销商业绩跨区域转移", "识别通过调整订单归属转移业绩的行为", "将 A 区域订单录入 B 区域门店"])
        buffer = BytesIO()
        workbook.save(buffer)
        buffer.seek(0)
        return buffer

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
        ledger = self._coverage_from_ledger()
        if ledger is not None:
            payload = ledger
        else:
            cases = deepcopy(
                COVERAGE_CASES if self._can_view_all()
                else [item for item in COVERAGE_CASES if item["owner"] == self.actor.name]
            )
            case_ids = {item["id"] for item in cases}
            rectifications = deepcopy([item for item in COVERAGE_RECTIFICATIONS if item["caseId"] in case_ids])
            payload = self._coverage_payload(cases, rectifications, persisted=False, source="contract_preview")
        return self._attach_snapshot_history(payload)

    def create_snapshot(self, data: dict) -> dict:
        self._required(data, {"period": "统计期间", "formulaVersion": "口径版本"})
        current = self.coverage()
        now = utcnow()
        code = f"COVERAGE-{now.strftime('%Y%m%d%H%M%S')}"
        if db.session.scalar(db.select(RiskCoverageSnapshot).where(RiskCoverageSnapshot.code == code)):
            code = f"{code}-{str(getattr(self.actor, 'id', '') or 'x')[:4]}"
        row = RiskCoverageSnapshot(
            code=code,
            period=str(data["period"]).strip(),
            formula_version=str(data["formulaVersion"]).strip() or "COV-2.1",
            as_of=now,
            scope=str(current.get("scope") or "all"),
            source=str(current.get("source") or "database"),
            created_by=getattr(self.actor, "id", None),
            created_by_name=getattr(self.actor, "name", "") or "",
            summary_json=deepcopy(current.get("summary") or {}),
            formula_json=deepcopy(current.get("formula") or {}),
            department_cards_json=deepcopy(current.get("departmentCards") or []),
            risk_structure_json=deepcopy(current.get("riskStructure") or []),
            note=str(data.get("note") or "")[:500],
        )
        db.session.add(row)
        db.session.commit()
        snapshot = row.to_api_dict()
        return {
            "persisted": True,
            "snapshotPersisted": True,
            "snapshot": {
                "code": snapshot["code"],
                "asOf": snapshot["asOf"],
                "period": snapshot["period"],
                "formulaVersion": snapshot["formulaVersion"],
                "createdBy": snapshot["createdBy"],
                "createdAt": snapshot["createdAt"],
                "source": snapshot["source"],
                "scope": snapshot["scope"],
            },
            "summary": snapshot["summary"],
            "record": snapshot,
        }

    def list_snapshots(self, limit: int = 20) -> dict:
        rows = db.session.scalars(
            db.select(RiskCoverageSnapshot)
            .order_by(RiskCoverageSnapshot.as_of.desc(), RiskCoverageSnapshot.created_at.desc())
            .limit(max(1, min(int(limit or 20), 100)))
        ).all()
        items = [row.to_api_dict() for row in rows]
        return {
            "persisted": True,
            "snapshotPersisted": True,
            "count": len(items),
            "items": items,
        }

    def drilldown(self, dimension: str, value: str) -> dict:
        if dimension not in {"department", "risk", "source", "status", "owner"}:
            raise AppError("VALIDATION_ERROR", "不支持的下钻维度", 422)
        field = {"risk": "level1"}.get(dimension, dimension)
        coverage = self.coverage()
        rows = [item for item in coverage["cases"] if str(item.get(field) or "") == value]
        return {
            "persisted": coverage.get("persisted", False),
            "dimension": dimension,
            "value": value,
            "count": len(rows),
            "rows": rows,
            "relatedRectifications": [
                item for item in coverage["rectifications"]
                if item["caseId"] in {row["id"] for row in rows}
            ],
        }

    def _coverage_from_ledger(self) -> dict | None:
        issue_models = list(db.session.scalars(db.select(AuditIssue).order_by(AuditIssue.found_at.desc(), AuditIssue.code)).all())
        case_risk_models = list(
            db.session.scalars(db.select(SupervisionCaseRisk).order_by(SupervisionCaseRisk.due_date.desc(), SupervisionCaseRisk.code)).all()
        )
        task_models = list(
            db.session.scalars(db.select(AuditRectification).order_by(AuditRectification.due_date.desc(), AuditRectification.code)).all()
        )
        if not issue_models and not case_risk_models:
            return None

        if not self._can_view_all():
            name = self.actor.name
            issue_models = [row for row in issue_models if name in (row.auditor or "")]
            # SupervisionCaseRisk 无主办人字段：self 范围仅保留审计问题与本人相关整改。
            case_risk_models = []
            task_models = [
                row for row in task_models
                if name in f"{row.owner or ''}、{row.auditor or ''}、{row.collaborators or ''}"
            ]
            if not issue_models and not task_models:
                return None

        cases: list[dict] = []
        for index, row in enumerate(issue_models, start=1):
            status_raw = str((row.raw_json or {}).get("status") or "")
            status = "已关闭" if status_raw in CLOSED_ISSUE_STATUSES else ("跟进中" if status_raw else "跟进中")
            if status_raw in {"pending_detail"}:
                status = "跟进中"
            department = "、".join(filter(None, [row.department_l1, row.department_l2])) or "未归口部门"
            cases.append({
                "id": index,
                "code": row.code,
                "description": row.summary,
                "date": row.found_at.isoformat() if row.found_at else "",
                "source": "审计项目",
                "level1": row.risk_l1 or "未分类风险",
                "level2": row.risk_l2 or "",
                "level3": row.risk_l3 or row.summary,
                "department": department,
                "status": status,
                "owner": row.auditor or "",
                "detail": row.detail or row.summary,
                "projectCode": row.project_code,
                "riskLevel": row.risk_level or "",
            })

        audit_case_count = len(cases)
        code_to_case_id = {item["code"]: item["id"] for item in cases}
        for offset, row in enumerate(case_risk_models, start=1):
            status = "已关闭" if (row.status or "") in CLOSED_TASK_STATUSES | {"已完成"} else "跟进中"
            cases.append({
                "id": audit_case_count + offset,
                "code": row.code,
                "description": row.description,
                "date": row.due_date.isoformat() if row.due_date else "",
                "source": "监察案件",
                "level1": self._infer_level1(row.risk_type),
                "level2": "",
                "level3": row.risk_type,
                "department": row.department or "未归口部门",
                "status": status,
                "owner": "",
                "detail": row.action or row.description,
                "caseCode": row.case_code,
                "urgent": bool(row.urgent),
            })

        rectifications: list[dict] = []
        for index, row in enumerate(task_models, start=1):
            linked_codes = row.issue_codes_json or []
            case_id = next((code_to_case_id[code] for code in linked_codes if code in code_to_case_id), None)
            if case_id is None and row.project_code:
                case_id = next(
                    (item["id"] for item in cases if item.get("projectCode") == row.project_code and item["source"] == "审计项目"),
                    None,
                )
            status = "已关闭" if (row.status or "") in CLOSED_TASK_STATUSES else "跟进中"
            if (row.status or "") in {"不纳入闭环统计"}:
                status = "不纳入闭环统计"
            rectifications.append({
                "id": index,
                "caseId": case_id or 0,
                "suggestion": row.title,
                "reportDate": row.updated_at.date().isoformat() if row.updated_at else "",
                "source": "审计项目",
                "category": row.rectification_type or "流程优化",
                "department": "、".join(filter(None, [row.department_l1, row.department_l2])) or (row.owner or "未归口部门"),
                "dueDate": row.due_date.isoformat() if row.due_date else "",
                "status": status,
                "owner": row.owner or row.auditor or "",
                "code": row.code,
                "projectCode": row.project_code,
            })

        for offset, row in enumerate(case_risk_models, start=1):
            status = "已关闭" if (row.status or "") in CLOSED_TASK_STATUSES | {"已完成"} else "跟进中"
            case_id = next((item["id"] for item in cases if item.get("code") == row.code), 0)
            rectifications.append({
                "id": len(task_models) + offset,
                "caseId": case_id,
                "suggestion": row.action or row.description,
                "reportDate": row.due_date.isoformat() if row.due_date else "",
                "source": "监察案件",
                "category": "风险整改",
                "department": row.department or "未归口部门",
                "dueDate": row.due_date.isoformat() if row.due_date else "",
                "status": status,
                "owner": "",
                "code": row.code,
                "caseCode": row.case_code,
            })

        return self._coverage_payload(cases, rectifications, persisted=True, source="database")

    def _attach_snapshot_history(self, payload: dict) -> dict:
        latest = db.session.scalars(
            db.select(RiskCoverageSnapshot)
            .order_by(RiskCoverageSnapshot.as_of.desc(), RiskCoverageSnapshot.created_at.desc())
            .limit(1)
        ).first()
        recent = db.session.scalars(
            db.select(RiskCoverageSnapshot)
            .order_by(RiskCoverageSnapshot.as_of.desc(), RiskCoverageSnapshot.created_at.desc())
            .limit(10)
        ).all()
        payload["snapshotPersisted"] = True
        payload["latestSnapshot"] = latest.to_api_dict() if latest else None
        payload["snapshots"] = [row.to_api_dict() for row in recent]
        if latest:
            # Keep live asOf/summary, but surface last saved formula version & period for UI.
            payload["snapshot"] = {
                **payload.get("snapshot", {}),
                "lastSavedCode": latest.code,
                "lastSavedPeriod": latest.period,
                "lastSavedFormulaVersion": latest.formula_version,
                "lastSavedAt": latest.as_of.strftime("%Y-%m-%d %H:%M") if latest.as_of else "",
                "lastSavedBy": latest.created_by_name,
            }
        return payload

    def _coverage_payload(self, cases: list, rectifications: list, *, persisted: bool, source: str) -> dict:
        risk_total = self._active_level1_count()
        covered_risks = len({item["level1"] for item in cases if item.get("level1")})
        covered_departments = len({item["department"] for item in cases if item.get("department")})
        department_base = max(DEPARTMENT_COVERAGE_BASE, covered_departments)
        tracked = [item for item in rectifications if item.get("status") != "不纳入闭环统计"]
        closed_count = sum(item.get("status") == "已关闭" for item in tracked)
        now = datetime.now(timezone.utc)
        return {
            "persisted": persisted,
            "source": source,
            "scope": "all" if self._can_view_all() else "self",
            "snapshot": {
                "code": f"COVERAGE-{now.strftime('%Y%m%d')}",
                "asOf": now.strftime("%Y-%m-%d %H:%M"),
                "period": "台账累计" if persisted else "2026-06~2026-11",
                "formulaVersion": "COV-2.1",
            },
            "formula": {
                "riskCoverage": "已发生一级风险数 / 生效一级风险总数",
                "departmentCoverage": "已发现风险一级部门数 / 纳入口径一级部门总数",
                "closureRate": "已验证关闭整改数 / 纳入闭环整改总数",
            },
            "summary": {
                "caseCount": len(cases),
                "rectificationCount": len(rectifications),
                "riskCoverage": round(covered_risks / max(risk_total, 1) * 100),
                "departmentCoverage": round(covered_departments / max(department_base, 1) * 100),
                "closedCount": closed_count,
                "closureRate": round(closed_count / max(len(tracked), 1) * 100),
                "riskTotal": risk_total,
                "coveredRisks": covered_risks,
                "departmentBase": department_base,
                "coveredDepartments": covered_departments,
            },
            "departmentCards": self._department_cards(cases, rectifications),
            "riskStructure": self._risk_structure(cases),
            "cases": cases,
            "rectifications": rectifications,
        }

    def _active_level1_count(self) -> int:
        rows = db.session.scalars(db.select(RiskType).where(RiskType.is_active.is_(True))).all()
        names = {row.level1_risk for row in rows if row.level1_risk}
        if names:
            return len(names)
        return len({item["level1"] for item in RISK_TYPES if item["status"] == "active"})

    def _infer_level1(self, risk_type: str) -> str:
        text_value = str(risk_type or "")
        rows = db.session.scalars(db.select(RiskType).where(RiskType.is_active.is_(True))).all()
        for row in rows:
            if row.level3_risk and row.level3_risk in text_value:
                return row.level1_risk
            if row.level2_risk and row.level2_risk in text_value:
                return row.level1_risk
        for item in RISK_TYPES:
            if item["level3"] in text_value or item["level2"] in text_value:
                return item["level1"]
        for keyword, level1 in (
            ("廉洁", "廉洁风险"), ("贿赂", "廉洁风险"), ("关联", "廉洁风险"),
            ("财务", "财务合规风险"), ("费用", "财务合规风险"), ("资金", "财务合规风险"),
            ("信息", "信息安全风险"), ("数据", "信息安全风险"), ("权限", "信息安全风险"),
            ("采购", "经营管理风险"), ("渠道", "经营管理风险"), ("经营", "经营管理风险"),
        ):
            if keyword in text_value:
                return level1
        return "未分类风险"

    def _config(self, subject: str, data: dict) -> dict:
        if subject not in CONFIGS: raise AppError("RISK_SUBJECT_NOT_SUPPORTED", "风险配置对象不支持", 404)
        return {**deepcopy(CONFIGS[subject]), **{key: deepcopy(data[key]) for key in ("weights", "thresholds", "indicators", "name") if key in data}}

    def _types(self) -> list[RiskType]:
        return list(db.session.scalars(db.select(RiskType).order_by(RiskType.updated_at.desc(), RiskType.id.desc())).all())

    def _active(self, risk_id: int) -> RiskType:
        row = db.session.get(RiskType, int(risk_id))
        if not row or not row.is_active:
            raise AppError("RISK_TYPE_NOT_FOUND", "风险类型不存在", 404)
        return row

    def _find_active(self, level1: str, level2: str, level3: str) -> RiskType | None:
        return db.session.scalar(
            db.select(RiskType).where(
                RiskType.is_active.is_(True), RiskType.level1_risk == level1,
                RiskType.level2_risk == level2, RiskType.level3_risk == level3,
            )
        )

    def _ensure_unique(self, level1: str, level2: str, level3: str, exclude_id: int | None) -> None:
        current = self._find_active(level1, level2, level3)
        if current and current.id != exclude_id:
            raise AppError("RISK_TYPE_DUPLICATE", "一级风险+二级风险+三级风险的组合已存在", 409)

    def _values(self, data: dict, current: RiskType | None) -> dict[str, str]:
        limits = (("level1", "level1_risk", "一级风险", 255), ("level2", "level2_risk", "二级风险", 255), ("level3", "level3_risk", "三级风险类型", 500))
        values = {}
        for key, column, label, limit in limits:
            raw = data.get(key)
            if raw is None and current is not None:
                raw = getattr(current, column)
            value = str(raw or "").strip()
            if not value:
                raise AppError("VALIDATION_ERROR", f"请填写：{label}", 422)
            if len(value) > limit:
                raise AppError("VALIDATION_ERROR", f"{label}不能超过 {limit} 个字", 422)
            values[column] = value
        for key, column in (("remark", "remark"), ("example", "example"), ("modifyDescription", "modify_description")):
            raw = data.get(key)
            if raw is None and current is not None:
                raw = getattr(current, column)
            values[column] = str(raw or "").strip()
        values["adjuster"] = self._adjuster(data, current.adjuster if current else "")
        if not values["modify_description"]:
            values["modify_description"] = "创建风险类型"
        return values

    def _adjuster(self, data: dict, fallback: str) -> str:
        typed = str(data.get("adjuster") or "").strip()
        return typed or getattr(self.actor, "name", "") or fallback or "系统"

    def _write_import_row(self, existing: RiskType | None, payload: dict) -> None:
        values = self._values(payload, existing)
        now = utcnow()
        if existing:
            self._archive(existing, "update", now)
            self._apply(existing, values, existing.version + 1, now)
            return
        db.session.add(RiskType(version=1, is_active=True, created_at=now, updated_at=now, **values))

    @staticmethod
    def _apply(row: RiskType, values: dict[str, str], version: int, now: datetime) -> None:
        for key, value in values.items():
            setattr(row, key, value)
        row.version = version
        row.is_active = True
        row.updated_at = now

    @staticmethod
    def _archive(row: RiskType, change_type: str, now: datetime) -> None:
        db.session.add(RiskTypeHistory(
            risk_type_id=row.id, level1_risk=row.level1_risk, level2_risk=row.level2_risk, level3_risk=row.level3_risk,
            remark=row.remark or "", example=row.example or "", modify_description=row.modify_description or "",
            adjuster=row.adjuster or "", version=row.version, change_type=change_type, created_at=now,
        ))

    def _to_record(self, row: RiskType) -> dict:
        return {
            "id": row.id, "level1": row.level1_risk, "level2": row.level2_risk, "level3": row.level3_risk,
            "remark": row.remark or "", "example": row.example or "", "modifyDescription": row.modify_description or "",
            "adjuster": row.adjuster or "", "version": row.version, "updatedAt": self._day(row.updated_at),
            "status": "active" if row.is_active else "disabled", "referenceCount": self._reference_count(row),
        }

    def _history_record(self, current: RiskType, row: RiskTypeHistory) -> dict:
        return {
            "id": current.id, "level1": row.level1_risk, "level2": row.level2_risk, "level3": row.level3_risk,
            "remark": row.remark or "", "example": row.example or "", "modifyDescription": row.modify_description or "",
            "adjuster": row.adjuster or "", "version": row.version, "updatedAt": self._day(row.created_at),
            "status": "active", "referenceCount": 0, "changeType": row.change_type, "historyId": row.id,
        }

    def _reference_count(self, row: RiskType) -> int:
        exact, loose, cases = self._reference_maps()
        return exact.get((row.level1_risk, row.level2_risk, row.level3_risk), 0) + loose.get(row.level3_risk, 0) + cases.get(row.level3_risk, 0)

    def _reference_maps(self) -> tuple[dict, dict, dict]:
        if self._references is None:
            exact: dict[tuple[str, str, str], int] = {}
            loose: dict[str, int] = {}
            for level1, level2, level3, count in db.session.execute(
                db.select(AuditIssue.risk_l1, AuditIssue.risk_l2, AuditIssue.risk_l3, func.count()).group_by(
                    AuditIssue.risk_l1, AuditIssue.risk_l2, AuditIssue.risk_l3
                )
            ):
                key = (level1 or "", level2 or "", level3 or "")
                if key[0] or key[1]:
                    exact[key] = exact.get(key, 0) + int(count)
                elif key[2]:
                    loose[key[2]] = loose.get(key[2], 0) + int(count)
            cases = {
                str(name): int(count)
                for name, count in db.session.execute(
                    db.select(SupervisionCaseRisk.risk_type, func.count()).group_by(SupervisionCaseRisk.risk_type)
                )
                if name
            }
            self._references = (exact, loose, cases)
        return self._references

    @staticmethod
    def _cell(raw, indexes: dict[str, int], name: str) -> str:
        index = indexes.get(name)
        if index is None or index >= len(raw) or raw[index] is None:
            return ""
        return str(raw[index]).strip()

    @staticmethod
    def _day(value: datetime | None) -> str:
        return value.strftime("%Y-%m-%d") if value else ""

    @staticmethod
    def _clip(value: Any, limit: int) -> str:
        return ("" if value is None else str(value).strip())[:limit]

    def _legacy_type_values(self, row: dict) -> dict:
        created_at = row.get("created_at") or utcnow()
        updated_at = row.get("updated_at") or created_at
        return {
            "level1_risk": self._clip(row.get("level1_risk"), 255),
            "level2_risk": self._clip(row.get("level2_risk"), 255),
            "level3_risk": self._clip(row.get("level3_risk"), 500),
            "remark": "" if row.get("remark") is None else str(row.get("remark")),
            "example": "" if row.get("example") is None else str(row.get("example")),
            "modify_description": "" if row.get("modify_description") is None else str(row.get("modify_description")),
            "adjuster": self._clip(row.get("adjuster"), 128),
            "version": int(row.get("version") or 1),
            "is_active": bool(int(row.get("is_active") or 0)),
            "created_at": created_at,
            "updated_at": updated_at,
        }

    def _legacy_history_values(self, row: dict, risk_id: int, history_id: int | None) -> dict:
        return {
            "legacy_id": history_id,
            "risk_type_id": risk_id,
            "level1_risk": self._clip(row.get("level1_risk"), 255),
            "level2_risk": self._clip(row.get("level2_risk"), 255),
            "level3_risk": self._clip(row.get("level3_risk"), 500),
            "remark": "" if row.get("remark") is None else str(row.get("remark")),
            "example": "" if row.get("example") is None else str(row.get("example")),
            "modify_description": "" if row.get("modify_description") is None else str(row.get("modify_description")),
            "adjuster": self._clip(row.get("adjuster"), 128),
            "version": int(row.get("version") or 1),
            "change_type": self._clip(row.get("change_type") or "update", 16) or "update",
            "created_at": row.get("created_at") or utcnow(),
        }

    @staticmethod
    def _sync_autoincrement() -> None:
        if db.engine.dialect.name != "mysql":
            return
        for table, model in (("v2_risk_type", RiskType), ("v2_risk_type_history", RiskTypeHistory)):
            current = db.session.scalar(db.select(func.max(model.id))) or 0
            db.session.execute(text(f"ALTER TABLE {table} AUTO_INCREMENT = {int(current) + 1}"))
        db.session.commit()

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
