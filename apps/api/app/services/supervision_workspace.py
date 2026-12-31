from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timezone
import hashlib
from pathlib import Path
import re
from typing import Any
from collections import defaultdict
from uuid import uuid4

from flask import current_app

from app.common.audit import write_operation
from app.common.errors import AppError
from app.extensions import db
from app.models import (
    BizAttachment, SupervisionCase, SupervisionCaseDocument, SupervisionCaseObject, SupervisionCasePenalty,
    SupervisionCaseRisk, SupervisionCaseTimeline, SupervisionClue, SupervisionVisit,
)


CASES = [
    {
        "code": "JC2026065", "name": "关于材料商原材料质量偏离的案件", "source": "举报",
        "category": "合作商违规", "nature": "非案件", "line": "产品线", "lead": "罗丝粉",
        "assistants": "生豪", "members": ["罗丝粉", "生豪"], "accessList": ["罗丝粉", "生豪", "周敏"],
        "acceptDate": "2026-09-10", "department": "产品中心", "statusCode": "conclusion_review",
        "status": "待发布结论", "stage": 4, "classification": "confidential", "classificationLabel": "机密",
        "description": "品质部反馈床垫布来料克重异常，监察人员对供应商和相关业务流程展开调查。",
        "conclusion": "供应商生产质量存在偏离，构成原材料供应商违约处理规则 B 级违约。",
        "suggestion": "建议给予合作商违约处罚，并按业务部门核定结果扣回差异金额。",
        "objects": [{"type": "合作商", "name": "贝卡特纺织品（无锡）有限公司", "detail": "原材料供应商", "risk": True}],
        "risks": [{"code": "FX2026-06501", "type": "供应商质量风险", "urgent": True, "description": "来料克重偏离合同及质量标准。", "action": "完成批次复检并完善入厂检测机制。", "department": "产品中心", "dueDate": "2026-11-20", "status": "进行中"}],
        "penalties": [{"name": "贝卡特纺织品（无锡）有限公司", "type": "合作商", "suggestion": "B级违约处罚", "actual": "待审批", "amount": 100000, "status": "审批中"}],
        "documents": [{"type": "立案", "no": "AJLA260929190308", "name": "案件立案审批单", "status": "审批通过", "category": "审批单据", "version": 1}, {"type": "证据", "no": "EVD-065-01", "name": "来料质检报告.xlsx", "status": "已归档", "category": "调查证据", "version": 2}],
        "activities": [{"title": "调查结论已提交审核", "content": "完成规则比对和处罚建议拟定。", "user": "罗丝粉", "time": "2026-10-27 18:34"}],
        "penaltyAmount": 100000, "directPeople": 0, "accountabilityPeople": 2, "openedDays": 61,
    },
    {
        "code": "JC2026067", "name": "关于定制业务多家经销商业绩转移的案件", "source": "交办",
        "category": "经销商违规", "nature": "非案件", "line": "渠道线", "lead": "嫣嫣",
        "assistants": "嘲风、老凯", "members": ["嫣嫣", "嘲风", "老凯"], "accessList": ["嫣嫣", "嘲风", "老凯", "周敏"],
        "acceptDate": "2026-09-29", "department": "大家居新零售事业部", "statusCode": "investigating",
        "status": "调查中", "stage": 2, "classification": "internal", "classificationLabel": "内部",
        "description": "调取全量定制订单数据，调查经销商业绩转移情况。", "conclusion": "", "suggestion": "",
        "objects": [{"type": "合作商", "name": "杭州某经销商", "detail": "订单归属核查", "risk": True}],
        "risks": [], "penalties": [],
        "documents": [{"type": "证据", "no": "EVD-067-01", "name": "定制订单全量分析.xlsx", "status": "调查中", "category": "调查证据", "version": 1}],
        "activities": [{"title": "完成异常订单初筛", "content": "形成首批需访谈门店名单。", "user": "嫣嫣", "time": "2026-11-05 10:20"}],
        "penaltyAmount": 0, "directPeople": 0, "accountabilityPeople": 0, "openedDays": 42,
    },
    {
        "code": "JC2026058", "name": "门店费用真实性专项调查", "source": "模型移送",
        "category": "员工违规", "nature": "稽核", "line": "渠道线", "lead": "生豪", "assistants": "何静",
        "members": ["生豪", "何静"], "accessList": ["生豪", "何静", "周敏"], "acceptDate": "2026-06-18",
        "department": "渠道运营中心", "statusCode": "closed", "status": "已结案", "stage": 6,
        "classification": "internal", "classificationLabel": "内部", "closedAt": "2026-09-01", "description": "核查门店服务费用真实性及审批依据。",
        "conclusion": "确认两笔费用缺少有效履约证据。", "suggestion": "完善影像验收和异常费用拦截。",
        "objects": [{"type": "员工", "name": "李某", "detail": "区域运营岗位", "risk": True}], "risks": [],
        "penalties": [{"name": "李某", "type": "员工", "suggestion": "书面警告", "actual": "书面警告", "amount": 0, "status": "已执行"}],
        "documents": [{"type": "案件报告", "no": "RPT-058-02", "name": "门店费用调查报告.pdf", "status": "已归档", "category": "案件报告", "version": 2}],
        "activities": [{"title": "完成结案归档", "content": "报告、证据和处理结果归档完成。", "user": "生豪", "time": "2026-09-01 16:30"}],
        "penaltyAmount": 0, "directPeople": 1, "accountabilityPeople": 2, "openedDays": 75,
    },
]

CLUES = [
    {"code": "XL2026-041", "title": "匿名举报合作商利益输送", "source": "线上举报", "receivedAt": "2026-11-03", "reporterType": "匿名", "sensitivity": "major", "sensitivityLabel": "重大敏感", "credibility": 92, "statusCode": "pending_assessment", "status": "待研判", "owner": "何静", "department": "采购中心", "deadline": "2026-11-11", "summary": "举报采购人员与材料供应商存在非正常利益往来。", "relatedObjects": ["采购员工张某", "广州某材料商"], "caseCode": "", "feedback": "", "ageDays": 7},
    {"code": "XL2026-039", "title": "客户投诉门店虚假承诺", "source": "投诉热线", "receivedAt": "2026-11-01", "reporterType": "实名", "sensitivity": "high", "sensitivityLabel": "较高", "credibility": 78, "statusCode": "investigating", "status": "初核中", "owner": "生豪", "department": "渠道运营中心", "deadline": "2026-11-13", "summary": "客户反映门店销售承诺赠品及售后服务未兑现。", "relatedObjects": ["佛山禅城门店", "销售顾问李某"], "caseCode": "", "feedback": "", "ageDays": 9},
    {"code": "XL2026-035", "title": "员工反映费用报销违规", "source": "内部转办", "receivedAt": "2026-10-30", "reporterType": "实名", "sensitivity": "high", "sensitivityLabel": "高", "credibility": 86, "statusCode": "pending_assignment", "status": "待分派", "owner": "", "department": "财经中心", "deadline": "2026-11-09", "summary": "反映部门存在拆分报销、附件复用及审批流规避情况。", "relatedObjects": ["报销员工4人", "费用单据12笔"], "caseCode": "", "feedback": "", "ageDays": 11},
    {"code": "XL2026-028", "title": "供应商投诉招标不公", "source": "邮件举报", "receivedAt": "2026-10-18", "reporterType": "实名", "sensitivity": "major", "sensitivityLabel": "重大敏感", "credibility": 88, "statusCode": "converted", "status": "已转案件", "owner": "罗丝粉", "department": "采购中心", "deadline": "2026-10-25", "summary": "供应商反映招标评分和结果通知存在异常。", "relatedObjects": ["供应商A", "采购项目B"], "caseCode": "JC2026065", "feedback": "已告知举报人受理情况", "ageDays": 23},
]

VISITS = [
    {"code": "ZF2026-031", "date": "2026-11-06", "type": "案件调查", "object": "贝卡特纺织品（无锡）有限公司", "region": "江苏无锡", "caseCode": "JC2026065", "purpose": "核查原材料生产和质检流程", "participants": ["罗丝粉", "生豪"], "owner": "罗丝粉", "summary": "完成生产线、仓储和质检环节现场核查。", "conclusion": "部分批次质检记录与来料数据不一致，需补充原始记录。", "followUps": ["补充原始质检记录", "核对问题批次差异金额"], "statusCode": "submitted", "status": "已提交", "attachmentCount": 5},
    {"code": "ZF2026-032", "date": "2026-11-08", "type": "日常走访", "object": "华东区域三家门店", "region": "浙江杭州", "caseCode": "", "purpose": "了解补贴政策执行和费用真实性", "participants": ["陈立", "何静"], "owner": "陈立", "summary": "访谈店长和财务人员，抽查活动费用凭证。", "conclusion": "两家门店资料完整，一家需补充活动验收影像。", "followUps": ["11月12日前补充验收影像"], "statusCode": "draft", "status": "草稿", "attachmentCount": 3},
]

CASE_ALL_VIEW_ROLE_CODES = {
    "platform_admin", "admin", "test_admin",
    "inspector", "supervision_lead", "inspection_lead",
    "audit_supervision_lead", "manager",
}
CASE_ALL_VIEW_ROLE_NAMES = {"平台管理员", "管理员", "监察人员", "监察负责人", "监察组", "审监负责人", "管理者"}
CASE_STATUS = {"registered": "受理登记", "pending_filing": "待立案", "investigating": "调查中", "conclusion_review": "待发布结论", "penalty_execution": "处罚执行", "closed": "已结案"}
CLUE_STATUS = {"pending_assessment": "待研判", "pending_assignment": "待分派", "investigating": "初核中", "transferred": "已转办", "converted": "已转案件", "feedback": "待反馈", "closed": "已办结"}


def user_can_view_all_cases(user) -> bool:
    """监察组、管理者和管理员查看全部监察案件。"""
    codes = set(getattr(user, "permission_codes", set()))
    if "*" in codes or "supervision:workspace:all" in codes:
        return True
    roles = list(getattr(user, "roles", []) or [])
    role_codes = {role.code for role in roles}
    role_names = {role.name for role in roles}
    return bool(role_codes & CASE_ALL_VIEW_ROLE_CODES or role_names & CASE_ALL_VIEW_ROLE_NAMES)


class SupervisionWorkspaceService:
    """Sprint 7 migration-first contract. It never writes the legacy database."""

    def __init__(self, actor):
        self.actor = actor

    def build(self) -> dict:
        persisted = db.session.scalars(db.select(SupervisionCase).order_by(SupervisionCase.accepted_at.desc(), SupervisionCase.code.desc())).all()
        clue_models = db.session.scalars(db.select(SupervisionClue).order_by(SupervisionClue.received_at.desc(), SupervisionClue.code.desc())).all()
        visit_models = db.session.scalars(db.select(SupervisionVisit).order_by(SupervisionVisit.visited_at.desc(), SupervisionVisit.code.desc())).all()
        if persisted or clue_models or visit_models:
            detail_maps = self._detail_maps()
            cases = [self._persistent_case(item, detail_maps) for item in persisted]
            clues = [self._clue_record(item) for item in clue_models]
            visits = [self._persistent_visit(item) for item in visit_models]
            if not self._can_view_all_cases():
                cases = [item for item in cases if self._can_access_case(item)]
            if not self._can_view_all():
                clues = [item for item in clues if item["owner"] == self.actor.name]
                visits = [item for item in visits if self.actor.name in item["participants"]]
            return {"source": "database", "migrationPending": False, "persisted": True,
                    "scope": "all" if self._can_view_all_cases() else "self", "cases": cases, "clues": clues, "visits": visits,
                    "summary": self._summary(cases, clues, visits), "caseWorkflow": list(CASE_STATUS.values()),
                    "clueWorkflow": list(CLUE_STATUS.values()), "security": self.security_contract()}
        cases = [self._visible_case(item) for item in CASES if self._can_access_case(item)]
        clues = deepcopy(CLUES if self._can_view_all() else [item for item in CLUES if item["owner"] == self.actor.name])
        visits = deepcopy(VISITS if self._can_view_all() else [item for item in VISITS if self.actor.name in item["participants"]])
        return {"source": "migration-preview", "migrationPending": True, "persisted": False,
                "scope": "all" if self._can_view_all_cases() else "self", "cases": cases, "clues": clues, "visits": visits,
                "summary": self._summary(cases, clues, visits), "caseWorkflow": list(CASE_STATUS.values()),
                "clueWorkflow": list(CLUE_STATUS.values()), "security": self.security_contract()}

    @staticmethod
    def _persistent_case(item: SupervisionCase, detail_maps: dict | None = None) -> dict:
        status_map = {"受理登记": ("registered", 0), "待立案": ("pending_filing", 1),
                      "已结案": ("closed", 6), "待整改": ("penalty_execution", 5), "处罚执行": ("penalty_execution", 5),
                      "调查中": ("investigating", 2), "待发布结论": ("conclusion_review", 4)}
        status_code, stage = status_map.get(item.status, ("registered", 0))
        accepted = item.accepted_at or date.today()
        normalized_sections = set((item.raw_header_json or {}).get("detailsNormalizedSections", []))
        objects = []
        for value in ([] if "objects" in normalized_sections else item.objects_json or []):
            detail = value.get("detail") or " · ".join(filter(None, [value.get("department"), value.get("position"), value.get("category")]))
            objects.append({**value, "detail": detail})
        risks = [{**value, "dueDate": value.get("dueDate") or "", "department": value.get("department") or ""}
                 for value in ([] if "risks" in normalized_sections else item.risks_json or [])]
        penalties = [{**value, "amount": float(value.get("amount") or 0)}
                     for value in ([] if "penalties" in normalized_sections else item.penalties_json or [])]
        documents = [] if "documents" in normalized_sections else list(item.documents_json or [])
        if detail_maps:
            objects.extend(SupervisionWorkspaceService._object_record(value) for value in detail_maps["objects"].get(item.id, []))
            risks.extend(SupervisionWorkspaceService._risk_record(value) for value in detail_maps["risks"].get(item.id, []))
            penalties.extend(SupervisionWorkspaceService._penalty_record(value) for value in detail_maps["penalties"].get(item.id, []))
            documents.extend(SupervisionWorkspaceService._document_record(value, detail_maps.get("attachments", {}).get(value.attachment_id)) for value in detail_maps["documents"].get(item.id, []))
        legacy_penalty_count = 0 if "penalties" in normalized_sections else len(item.penalties_json or [])
        child_penalty_amount = sum(value["amount"] for value in penalties[legacy_penalty_count:])
        child_direct_people = sum(value.direct_people for value in detail_maps["penalties"].get(item.id, [])) if detail_maps else 0
        child_accountability_people = sum(value.accountability_people for value in detail_maps["penalties"].get(item.id, [])) if detail_maps else 0
        classification = (item.raw_header_json or {}).get("classification", "internal")
        return {"code": item.code, "name": item.name, "source": item.source or "", "category": item.case_type or "其他",
                "nature": item.nature or "", "line": item.investigation_line or "", "lead": item.lead or "",
                "assistants": item.assistants or "", "members": [value for value in re.split(r"[,，、]", f"{item.lead or ''}、{item.assistants or ''}") if value],
                "accessList": (item.raw_header_json or {}).get("accessList", []), "acceptDate": accepted.isoformat(), "department": item.department or "",
                "statusCode": status_code, "status": item.status, "stage": stage, "classification": classification,
                "classificationLabel": {"internal":"内部","confidential":"机密","secret":"秘密"}.get(classification, "内部"), "description": item.description or "", "conclusion": item.conclusion or "",
                "suggestion": item.suggestion or "", "objects": objects, "risks": risks, "penalties": penalties,
                "documents": documents, "activities": item.activities_json or [],
                "closedAt": item.closed_at.isoformat() if item.closed_at else "",
                "penaltyAmount": (0 if "penalties" in normalized_sections else float(item.penalty_amount or 0)) + child_penalty_amount,
                "directPeople": (0 if "penalties" in normalized_sections else (item.direct_people or 0)) + child_direct_people,
                "accountabilityPeople": (0 if "penalties" in normalized_sections else (item.accountability_people or 0)) + child_accountability_people,
                "openedDays": max((date.today() - accepted).days, 0)}

    @staticmethod
    def _group(items: list) -> dict:
        result = defaultdict(list)
        for item in items: result[item.case_id].append(item)
        return result

    def _detail_maps(self) -> dict:
        attachments = db.session.scalars(db.select(BizAttachment).where(
            BizAttachment.business_type == "supervision_case", BizAttachment.deleted_at.is_(None),
        )).all()
        return {
            "objects": self._group(db.session.scalars(db.select(SupervisionCaseObject).order_by(SupervisionCaseObject.created_at)).all()),
            "risks": self._group(db.session.scalars(db.select(SupervisionCaseRisk).order_by(SupervisionCaseRisk.created_at)).all()),
            "penalties": self._group(db.session.scalars(db.select(SupervisionCasePenalty).order_by(SupervisionCasePenalty.created_at)).all()),
            "documents": self._group(db.session.scalars(db.select(SupervisionCaseDocument).order_by(SupervisionCaseDocument.created_at)).all()),
            "attachments": {item.id: item for item in attachments},
        }

    def _case_record(self, item: SupervisionCase) -> dict:
        maps = {name: defaultdict(list) for name in ("objects", "risks", "penalties", "documents")}
        maps["objects"][item.id] = db.session.scalars(db.select(SupervisionCaseObject).where(SupervisionCaseObject.case_id == item.id)).all()
        maps["risks"][item.id] = db.session.scalars(db.select(SupervisionCaseRisk).where(SupervisionCaseRisk.case_id == item.id)).all()
        maps["penalties"][item.id] = db.session.scalars(db.select(SupervisionCasePenalty).where(SupervisionCasePenalty.case_id == item.id)).all()
        maps["documents"][item.id] = db.session.scalars(db.select(SupervisionCaseDocument).where(SupervisionCaseDocument.case_id == item.id)).all()
        attachment_ids = [value.attachment_id for value in maps["documents"][item.id] if value.attachment_id]
        maps["attachments"] = {value.id: value for value in db.session.scalars(
            db.select(BizAttachment).where(BizAttachment.id.in_(attachment_ids), BizAttachment.deleted_at.is_(None))
        ).all()} if attachment_ids else {}
        return self._persistent_case(item, maps)

    def validate_case(self, data: dict) -> dict:
        self._required(data, {"name": "案件名称", "source": "案件来源", "category": "案件类别", "line": "业务条线",
                              "lead": "主办人", "acceptDate": "受理日期", "department": "涉及部门", "description": "案件描述",
                              "classification": "密级"})
        accepted = self._date(data["acceptDate"], "受理日期")
        if data["classification"] not in {"internal", "confidential", "secret"}:
            raise AppError("VALIDATION_ERROR", "案件密级不支持", 422)
        year = accepted.year
        from app.services.parameter_store import get_parameter

        pattern = str(get_parameter("business.case_code", f"JC{{YYYY}}{{####}}") or f"JC{{YYYY}}{{####}}")
        # Resolve year tokens; remaining #### / ### become zero-padded sequence width.
        prefix_template = (
            pattern.replace("{YYYY}", str(year))
            .replace("{yyyy}", str(year))
            .replace("{YY}", str(year)[-2:])
            .replace("{MM}", f"{accepted.month:02d}")
        )
        seq_match = re.search(r"\{(#+)\}", prefix_template)
        width = len(seq_match.group(1)) if seq_match else 3
        prefix = re.sub(r"\{#+\}", "", prefix_template)
        like_prefix = prefix.replace("%", r"\%")
        stored = db.session.scalars(
            db.select(SupervisionCase.code).where(SupervisionCase.code.like(f"{like_prefix}%"))
        ).all()
        numbers = [
            int(match.group(1))
            for code in [*[item["code"] for item in CASES], *stored]
            if (match := re.fullmatch(rf"{re.escape(prefix)}(\d{{{width}}})", code))
        ]
        code = f"{prefix}{max(numbers, default=0) + 1:0{width}d}"
        members = self._list(data.get("members"))
        assistants = [name for name in members if name != str(data["lead"]).strip()]
        model = SupervisionCase(code=code, name=str(data["name"]).strip(), source=str(data["source"]).strip(),
            case_type=str(data["category"]).strip(), investigation_line=str(data["line"]).strip(), lead=str(data["lead"]).strip(),
            assistants="、".join(assistants), accepted_at=accepted, description=str(data["description"]).strip(),
            department=str(data["department"]).strip(), status=CASE_STATUS["registered"], objects_json=[], risks_json=[],
            penalties_json=[], documents_json=[], activities_json=[], raw_header_json={"origin":"online", "classification":data["classification"], "accessList":self._list(data.get("accessList"))},
            created_by=self.actor.id)
        db.session.add(model); db.session.commit()
        return {"persisted": True, "record": self._case_record(model)}

    def update_case(self, case_code: str, data: dict) -> dict:
        model = self._case_model(case_code)
        self._require_case_access(model)
        self._required(data, {"lead": "主办人", "acceptDate": "受理日期", "department": "涉及部门", "description": "案件描述"})
        model.name = str(data.get("name") or model.name).strip()
        model.lead = str(data["lead"]).strip(); model.assistants = str(data.get("assistants") or "").strip()
        model.accepted_at = self._date(data["acceptDate"], "受理日期")
        model.department = str(data["department"]).strip(); model.description = str(data["description"]).strip()
        model.nature = str(data.get("nature") or model.nature or "").strip()
        model.investigation_line = str(data.get("line") or model.investigation_line or "").strip()
        model.conclusion = str(data.get("conclusion") or model.conclusion or "").strip()
        model.suggestion = str(data.get("suggestion") or model.suggestion or "").strip()
        self._append_activity(model, "案件主档已更新", str(data.get("note") or "更新案件基本信息"))
        db.session.commit()
        return {"persisted": True, "record": self._case_record(model)}

    def add_case_object(self, case_code: str, data: dict) -> dict:
        model = self._case_model(case_code)
        self._require_case_access(model)
        self._required(data, {"type": "对象类型", "name": "对象名称", "detail": "对象说明"})
        record = SupervisionCaseObject(case_id=model.id, case_code=model.code, object_type=str(data["type"]).strip(),
            name=str(data["name"]).strip(), detail=str(data["detail"]).strip(), risk_flag=bool(data.get("risk")),
            profile_type=str(data.get("profileType") or "").strip() or None, profile_id=str(data.get("profileId") or "").strip() or None,
            status=str(data.get("status") or "investigating"), created_by=self.actor.id)
        db.session.add(record); self._append_activity(model, "新增调查对象", record.name); db.session.commit()
        return {"persisted": True, "record": self._object_record(record), "case": self._case_record(model)}

    def add_case_risk(self, case_code: str, data: dict) -> dict:
        model = self._case_model(case_code)
        self._require_case_access(model)
        self._required(data, {"type": "风险类型", "description": "风险描述", "action": "整改要求",
                              "department": "责任部门", "dueDate": "计划完成日期"})
        due = self._date(data["dueDate"], "计划完成日期")
        year = date.today().year
        codes = db.session.scalars(db.select(SupervisionCaseRisk.code).where(SupervisionCaseRisk.code.like(f"FX{year}-%"))).all()
        numbers = [int(match.group(1)) for code in codes if (match := re.fullmatch(rf"FX{year}-(\d+)", code))]
        record = SupervisionCaseRisk(code=f"FX{year}-{max(numbers, default=0)+1:04d}", case_id=model.id, case_code=model.code,
            risk_type=str(data["type"]).strip(), urgent=bool(data.get("urgent")), description=str(data["description"]).strip(),
            action=str(data["action"]).strip(), department=str(data["department"]).strip(), due_date=due,
            status=str(data.get("status") or "进行中"), progress_json=[], created_by=self.actor.id)
        model.has_risk = True; db.session.add(record); self._append_activity(model, "登记案件风险", record.description); db.session.commit()
        return {"persisted": True, "record": self._risk_record(record), "case": self._case_record(model)}

    def transition_case_risk(self, case_code: str, risk_code: str, data: dict) -> dict:
        model = self._case_model(case_code)
        self._require_case_access(model)
        risk = db.session.scalar(db.select(SupervisionCaseRisk).where(SupervisionCaseRisk.case_id == model.id, SupervisionCaseRisk.code == risk_code))
        if not risk: raise AppError("CASE_RISK_NOT_FOUND", "案件风险不存在", 404)
        action = str(data.get("action") or "")
        targets = {"complete": "已完成", "reopen": "进行中", "pause": "已暂停", "update": risk.status}
        if action not in targets: raise AppError("VALIDATION_ERROR", "不支持的风险整改操作", 422)
        self._required(data, {"note": "办理说明"})
        event = self._event(action, data["note"]); risk.status = targets[action]
        risk.progress_json = [*(risk.progress_json or []), event]
        if data.get("dueDate"): risk.due_date = self._date(data["dueDate"], "计划完成日期")
        self._append_activity(model, f"风险整改：{risk.status}", str(data["note"])); db.session.commit()
        return {"persisted": True, "record": self._risk_record(risk), "case": self._case_record(model)}

    def add_case_penalty(self, case_code: str, data: dict) -> dict:
        model = self._case_model(case_code)
        self._require_case_access(model)
        self._required(data, {"name": "处罚对象", "type": "对象类型", "suggestion": "建议处罚"})
        amount = self._amount(data.get("amount"), "经济处罚金额")
        year = date.today().year
        codes = db.session.scalars(db.select(SupervisionCasePenalty.code).where(SupervisionCasePenalty.code.like(f"CF{year}-%"))).all()
        numbers = [int(match.group(1)) for code in codes if (match := re.fullmatch(rf"CF{year}-(\d+)", code))]
        record = SupervisionCasePenalty(code=f"CF{year}-{max(numbers, default=0)+1:04d}", case_id=model.id, case_code=model.code,
            subject_name=str(data["name"]).strip(), subject_type=str(data["type"]).strip(), suggestion=str(data["suggestion"]).strip(),
            actual=str(data.get("actual") or "待审批").strip(), amount=amount, status=str(data.get("status") or "待审批"),
            direct_people=max(int(data.get("directPeople") or 0), 0), accountability_people=max(int(data.get("accountabilityPeople") or 0), 0),
            executed_at=self._date(data["executedAt"], "执行日期") if data.get("executedAt") else None, created_by=self.actor.id)
        db.session.add(record); self._append_activity(model, "新增处罚记录", f"{record.subject_name}：{record.suggestion}"); db.session.commit()
        return {"persisted": True, "record": self._penalty_record(record), "case": self._case_record(model)}

    def add_case_document(self, case_code: str, data: dict) -> dict:
        model = self._case_model(case_code)
        self._require_case_access(model)
        self._required(data, {"type": "文档类型", "name": "文档名称", "category": "文档分类"})
        year = date.today().year
        codes = db.session.scalars(db.select(SupervisionCaseDocument.code).where(SupervisionCaseDocument.code.like(f"WD{year}-%"))).all()
        numbers = [int(match.group(1)) for code in codes if (match := re.fullmatch(rf"WD{year}-(\d+)", code))]
        prior = db.session.scalar(db.select(db.func.max(SupervisionCaseDocument.version)).where(
            SupervisionCaseDocument.case_id == model.id, SupervisionCaseDocument.name == str(data["name"]).strip())) or 0
        record = SupervisionCaseDocument(code=f"WD{year}-{max(numbers, default=0)+1:04d}", case_id=model.id, case_code=model.code,
            document_type=str(data["type"]).strip(), name=str(data["name"]).strip(), status=str(data.get("status") or "已归档"),
            category=str(data["category"]).strip(), version=int(prior)+1,
            attachment_id=str(data.get("attachmentId") or "").strip() or None, created_by=self.actor.id)
        db.session.add(record); self._append_activity(model, "归档案件文档", record.name); db.session.commit()
        return {"persisted": True, "record": self._document_record(record), "case": self._case_record(model)}

    def upload_case_document(self, case_code: str, file, data: dict) -> dict:
        model = self._case_model(case_code)
        self._require_case_access(model)
        self._required(data, {"type": "文档类型", "category": "文档分类"})
        original_name = Path((file.filename or "").replace("\\", "/")).name.strip()
        extension = Path(original_name).suffix.lower().lstrip(".")
        if not original_name or extension not in current_app.config["ALLOWED_UPLOAD_EXTENSIONS"]:
            raise AppError("FILE_TYPE_NOT_ALLOWED", "仅支持文档、表格、图片或 ZIP 证据包", 415)
        max_size = int(current_app.config.get("MAX_IMPORT_FILE_SIZE", 20 * 1024 * 1024))
        content = file.read(max_size + 1)
        if not content:
            raise AppError("EMPTY_FILE", "案件文件内容为空", 422)
        if len(content) > max_size:
            raise AppError("FILE_TOO_LARGE", "单个案件文件不能超过 20 MB", 422)
        category = str(data["category"]).strip()
        previous = db.session.scalar(db.select(BizAttachment).where(
            BizAttachment.business_type == "supervision_case", BizAttachment.business_id == model.code,
            BizAttachment.category == category, BizAttachment.original_name == original_name,
            BizAttachment.deleted_at.is_(None),
        ).order_by(BizAttachment.version.desc()))
        version = (previous.version if previous else 0) + 1
        storage_key = f"supervision_case/{uuid4().hex}.{extension}"
        root = Path(current_app.config["UPLOAD_ROOT"]).resolve()
        target = (root / storage_key).resolve()
        if root not in target.parents:
            raise AppError("INVALID_FILE_PATH", "附件路径无效", 400)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        attachment = BizAttachment(
            business_type="supervision_case", business_id=model.code, original_name=original_name,
            storage_key=storage_key, mime_type=file.mimetype or "application/octet-stream", size=len(content),
            sha256=hashlib.sha256(content).hexdigest(), category=category, version=version,
            parent_id=previous.id if previous else None,
            metadata_json={"uploaderName": self.actor.name, "classification": (model.raw_header_json or {}).get("classification", "internal")},
            uploader_id=self.actor.id,
        )
        year = date.today().year
        codes = db.session.scalars(db.select(SupervisionCaseDocument.code).where(SupervisionCaseDocument.code.like(f"WD{year}-%"))).all()
        numbers = [int(match.group(1)) for code in codes if (match := re.fullmatch(rf"WD{year}-(\d+)", code))]
        document = SupervisionCaseDocument(
            code=f"WD{year}-{max(numbers, default=0)+1:04d}", case_id=model.id, case_code=model.code,
            document_type=str(data["type"]).strip(), name=original_name,
            status=str(data.get("status") or "已归档"), category=category, version=version,
            attachment_id=attachment.id, created_by=self.actor.id,
        )
        db.session.add_all([attachment, document])
        db.session.flush()
        document.attachment_id = attachment.id
        self._append_activity(model, "上传案件文件", f"{original_name}（V{version}）")
        write_operation(self.actor.id, "upload", "supervision_case_attachment", attachment.id, {"caseCode": model.code, "category": category})
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            target.unlink(missing_ok=True)
            raise
        return {"persisted": True, "record": self._document_record(document, attachment), "case": self._case_record(model)}

    def transition_case(self, case_code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(SupervisionCase).where(SupervisionCase.code == case_code))
        if model:
            self._require_case_access(model)
        case = self._case_record(model) if model else self._case(case_code, data)
        current = str(data.get("currentStatus") or case["statusCode"])
        action = str(data.get("action") or "")
        transitions = {"submit_filing": ("registered", "pending_filing"), "approve_filing": ("pending_filing", "investigating"),
                       "submit_conclusion": ("investigating", "conclusion_review"), "approve_conclusion": ("conclusion_review", "penalty_execution"),
                       "archive": ("penalty_execution", "closed"), "return_investigation": ("conclusion_review", "investigating")}
        if action not in transitions:
            raise AppError("VALIDATION_ERROR", "不支持的案件流转操作", 422)
        self._require_transition_permission(action)
        source, target = transitions[action]
        if current != source:
            raise AppError("INVALID_STATUS_TRANSITION", "当前案件状态不能执行该操作", 409, {"current": current, "required": source})
        if action in {"submit_conclusion", "approve_conclusion", "archive", "return_investigation"}:
            self._required(data, {"note": "办理说明"})
        event = self._event(action, data.get("note"))
        record = {**case, "statusCode": target, "status": CASE_STATUS[target], "stage": 6 if target == "closed" else list(CASE_STATUS).index(target)}
        if model:
            model.status = CASE_STATUS[target]; model.closed_at = date.today() if target == "closed" else None
            model.activities_json = [*(model.activities_json or []), {"title": CASE_STATUS[target], "content": event["note"] or "案件状态已更新", "user": self.actor.name, "time": event["createdAt"]}]
            timeline = SupervisionCaseTimeline(case_id=model.id, case_code=model.code, event_type="transition",
                title=CASE_STATUS[target], content=event["note"] or f"案件流转至{CASE_STATUS[target]}", attachment_count=0,
                operator_id=self.actor.id, operator_name=self.actor.name)
            db.session.add(timeline); db.session.commit(); record = self._case_record(model)
        return {"persisted": bool(model), "record": record, "event": event}

    def add_case_timeline(self, case_code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(SupervisionCase).where(SupervisionCase.code == case_code))
        if not model: self._case(case_code, data)
        if model: self._require_case_access(model)
        self._required(data, {"title": "记录类型", "content": "办理内容"})
        timeline = SupervisionCaseTimeline(case_id=model.id, case_code=model.code, event_type=str(data.get("eventType") or "progress"),
            title=str(data["title"]), content=str(data["content"]), attachment_count=int(data.get("attachmentCount") or 0),
            operator_id=self.actor.id, operator_name=self.actor.name) if model else None
        if timeline:
            db.session.add(timeline); db.session.flush()
            model.activities_json = [{"id":timeline.id, "title":timeline.title, "content":timeline.content, "user":self.actor.name,
                                      "time":datetime.now(timezone.utc).isoformat(), "attachmentCount":timeline.attachment_count}, *(model.activities_json or [])]
            db.session.commit()
        return {"persisted": bool(timeline), "record": {"id": timeline.id if timeline else f"CASE-EVENT-{int(datetime.now().timestamp())}", "caseCode": case_code,
                "title": str(data["title"]), "content": str(data["content"]), "user": self.actor.name,
                "time": datetime.now(timezone.utc).isoformat(), "attachmentCount": int(data.get("attachmentCount") or 0)}}

    def validate_clue(self, data: dict) -> dict:
        self._required(data, {"title": "线索标题", "source": "来源渠道", "receivedAt": "接收日期", "reporterType": "举报类型",
                              "sensitivity": "敏感程度", "summary": "线索内容", "deadline": "办理时限"})
        self._date(data["receivedAt"], "接收日期"); self._date(data["deadline"], "办理时限")
        if data["sensitivity"] not in {"normal", "high", "major"}:
            raise AppError("VALIDATION_ERROR", "敏感程度不支持", 422)
        year = date.today().year
        stored_codes = db.session.scalars(db.select(SupervisionClue.code).where(SupervisionClue.code.like(f"XL{year}-%"))).all()
        all_codes = [item["code"] for item in CLUES] + list(stored_codes)
        numbers = [int(code[-3:]) for code in all_codes if re.fullmatch(rf"XL{year}-\d{{3}}", code)]
        clue = SupervisionClue(
            code=f"XL{year}-{max(numbers, default=0) + 1:03d}", title=str(data["title"]).strip(),
            source=str(data["source"]).strip(), received_at=self._date(data["receivedAt"], "接收日期"),
            reporter_type=str(data["reporterType"]).strip(),
            reporter_identity=str(data.get("reporterIdentity") or "").strip(),
            contact=str(data.get("contact") or "").strip(),
            sensitivity=str(data["sensitivity"]),
            credibility=max(0, min(int(data.get("credibility") or 50), 100)), status="pending_assessment",
            owner=str(data.get("owner") or "").strip(), department=str(data.get("department") or "").strip(),
            deadline=self._date(data["deadline"], "办理时限"), summary=str(data["summary"]).strip(),
            related_objects_json=self._list(data.get("relatedObjects")), case_code=None, feedback=None,
            activity_json=[], created_by=self.actor.id,
        )
        db.session.add(clue)
        db.session.commit()
        return {"persisted": True, "record": self._clue_record(clue)}

    def transition_clue(self, clue_code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(SupervisionClue).where(SupervisionClue.code == clue_code))
        clue = self._clue_record(model) if model else next((deepcopy(item) for item in CLUES if item["code"] == clue_code), None)
        if not clue:
            required = {"title": "线索标题", "source": "来源", "receivedAt": "接收日期", "summary": "线索内容", "deadline": "时限"}
            self._required(data, required); clue = {key: data[key] for key in required} | {"code": clue_code, "statusCode": data.get("currentStatus"), "status": "", "owner": data.get("owner", ""), "caseCode": "", "feedback": ""}
        current = str(data.get("currentStatus") or clue.get("statusCode") or "")
        action = str(data.get("action") or "")
        transitions = {"assess_valid": ({"pending_assessment"}, "pending_assignment"), "assign": ({"pending_assignment"}, "investigating"),
                       "transfer": ({"pending_assessment", "pending_assignment", "investigating"}, "transferred"),
                       "convert_case": ({"investigating"}, "converted"), "request_feedback": ({"investigating", "transferred"}, "feedback"),
                       "close": ({"feedback", "transferred", "converted"}, "closed")}
        if action not in transitions:
            raise AppError("VALIDATION_ERROR", "不支持的线索办理操作", 422)
        allowed, target = transitions[action]
        if current not in allowed:
            raise AppError("INVALID_STATUS_TRANSITION", "当前线索状态不能执行该操作", 409)
        if action == "assign": self._required(data, {"owner": "承办人"})
        if action == "transfer": self._required(data, {"targetDepartment": "转办部门", "note": "转办说明"})
        if action == "convert_case": self._required(data, {"caseName": "拟立案件名", "note": "转案说明"})
        if action in {"assess_valid", "request_feedback", "close"}: self._required(data, {"note": "办理意见"})
        record = {**clue, "statusCode": target, "status": CLUE_STATUS[target]}
        if action == "assign": record["owner"] = data["owner"]
        if action == "convert_case":
            if model and model.case_code:
                record["caseCode"] = model.case_code
            elif model:
                year = date.today().year
                codes = db.session.scalars(db.select(SupervisionCase.code).where(SupervisionCase.code.like(f"JC{year}%"))).all()
                numbers = [int(match.group(1)) for code in [*[item["code"] for item in CASES], *codes]
                           if (match := re.fullmatch(rf"JC{year}(\d{{3}})", code))]
                case_code = f"JC{year}{max(numbers, default=0) + 1:03d}"
                case_model = SupervisionCase(code=case_code, name=str(data["caseName"]).strip(), source="举报投诉线索转案",
                    case_type="线索转案", investigation_line="待完善", lead=model.owner or self.actor.name,
                    accepted_at=date.today(), description=model.summary, department=model.department or "待完善",
                    status=CASE_STATUS["registered"], objects_json=[{"type":"线索对象","name":value} for value in (model.related_objects_json or [])],
                    risks_json=[], penalties_json=[], documents_json=[], activities_json=[{"title":"由线索转为案件","content":str(data["note"]),"user":self.actor.name,"time":datetime.now(timezone.utc).isoformat()}],
                    raw_header_json={"origin":"clue_conversion","clueCode":model.code,"classification":"confidential" if model.sensitivity == "major" else "internal"},
                    created_by=self.actor.id)
                db.session.add(case_model); db.session.flush()
                db.session.add(SupervisionCaseTimeline(case_id=case_model.id, case_code=case_code, event_type="clue_conversion",
                    title="由线索转为案件", content=str(data["note"]), attachment_count=0,
                    operator_id=self.actor.id, operator_name=self.actor.name))
                record["caseCode"] = case_code
            else:
                record["caseCode"] = f"PREVIEW-{clue_code}"
        if action == "request_feedback": record["feedback"] = str(data["note"])
        event = self._event(action, data.get("note"))
        if model:
            model.status = target
            model.owner = str(record.get("owner") or "")
            model.department = str(data.get("targetDepartment") or record.get("department") or "")
            model.case_code = str(record.get("caseCode") or "") or None
            model.feedback = str(record.get("feedback") or "") or None
            model.activity_json = [*(model.activity_json or []), event]
            db.session.commit()
            record = self._clue_record(model)
        return {"persisted": bool(model), "record": record, "event": event}

    def validate_visit(self, data: dict) -> dict:
        self._required(data, {"date": "走访日期", "type": "走访类型", "object": "走访对象", "region": "地区", "purpose": "走访目的",
                              "participants": "参与人员", "owner": "负责人", "summary": "过程纪要", "conclusion": "走访结论"})
        self._date(data["date"], "走访日期")
        year = date.today().year
        stored_codes = db.session.scalars(db.select(SupervisionVisit.code).where(SupervisionVisit.code.like(f"ZF{year}-%"))).all()
        all_codes = [item["code"] for item in VISITS] + list(stored_codes)
        numbers = [int(code[-3:]) for code in all_codes if re.fullmatch(rf"ZF{year}-\d{{3}}", code)]
        visit = SupervisionVisit(
            code=f"ZF{year}-{max(numbers, default=0) + 1:03d}", visited_at=self._date(data["date"], "走访日期"),
            visit_type=str(data["type"]).strip(), visit_object=str(data["object"]).strip(), region=str(data["region"]).strip(),
            case_code=str(data.get("caseCode") or "").strip() or None, purpose=str(data["purpose"]).strip(),
            participants_json=self._list(data["participants"]), owner=str(data["owner"]).strip(),
            summary=str(data["summary"]).strip(), conclusion=str(data["conclusion"]).strip(),
            follow_ups_json=self._list(data.get("followUps")), status="submitted",
            attachment_count=int(data.get("attachmentCount") or 0), created_by=self.actor.id,
        )
        db.session.add(visit)
        db.session.commit()
        return {"persisted": True, "record": self._persistent_visit(visit)}

    def dashboard(self, mode: str, filters: dict | None = None) -> dict:
        if mode not in {"audit", "inspection"}:
            raise AppError("VALIDATION_ERROR", "看板类型不支持", 422)
        if mode == "audit":
            return self._audit_dashboard()
        workspace = self.build()
        visible_cases = workspace["cases"]
        cases = self._filter_dashboard_cases(visible_cases, filters or {})
        clues = workspace["clues"]
        active_cases = [item for item in cases if item.get("statusCode") != "closed"]
        closed_cases = [item for item in cases if item.get("statusCode") == "closed" or item.get("status") == "已结案"]
        metrics = {
            **workspace["summary"],
            "caseCount": len(cases),
            "activeCases": len(active_cases),
            "closedCases": len(closed_cases),
            "penaltyAmount": sum(float(item.get("penaltyAmount") or 0) for item in cases),
            "overdueActiveCases": sum(item.get("openedDays", 0) > 60 for item in active_cases),
        }
        priorities = sorted(
            active_cases,
            key=lambda item: (item.get("openedDays", 0) <= 60, -self._date_ord(item.get("acceptDate")), item.get("code") or ""),
        )
        return {"persisted": workspace["persisted"], "scope": workspace["scope"], "metrics": metrics,
                "subjects": sorted({str(item.get("name") or "") for item in visible_cases if item.get("name")}),
                "owners": sorted({str(item.get("lead") or "") for item in visible_cases if item.get("lead")}),
                "funnel": self._counts(cases, "status"), "clueFunnel": self._counts(clues, "status"),
                "sources": self._counts(cases, "source"), "categories": self._counts(cases, "category"),
                "ageBuckets": self._age_buckets(active_cases, "openedDays"), "workload": self._workload(cases, clues),
                "trend": self._case_trend(cases),
                "priorities": priorities[:5],
                "drilldowns": {"cases": "/inspection/cases", "clues": "/supervision/clues", "visits": "/inspection/visits"}}

    def _filter_dashboard_cases(self, cases: list, filters: dict) -> list:
        period = str(filters.get("period") or "").strip()
        owner = str(filters.get("owner") or "").strip()
        subject = str(filters.get("subject") or "").strip()
        scope = str(filters.get("scope") or "").strip()
        start, end = self._period_bounds(period) if period and period != "全部" else (None, None)
        result = []
        for item in cases:
            accepted = str(item.get("acceptDate") or "")
            if start and (not accepted or accepted < start or accepted > end):
                continue
            if owner and owner not in {"全部人员", "全部"} and owner not in str(item.get("lead") or ""):
                continue
            if subject and not subject.startswith("全部") and subject not in {str(item.get("name") or ""), str(item.get("code") or "")}:
                continue
            if scope == "仅看本人负责" and self.actor.name not in str(item.get("lead") or ""):
                continue
            if scope == "仅看需关注" and not (item.get("statusCode") != "closed" and int(item.get("openedDays") or 0) > 60):
                continue
            result.append(item)
        return result

    @staticmethod
    def _period_bounds(label: str) -> tuple[str, str]:
        today = date.today()
        if label == "本月":
            start = today.replace(day=1)
        elif label == "本季度":
            start = date(today.year, ((today.month - 1) // 3) * 3 + 1, 1)
        else:
            start = date(today.year, 1, 1)
        return start.isoformat(), today.isoformat()

    @staticmethod
    def _date_ord(value: object) -> int:
        text = str(value or "")
        try:
            return date.fromisoformat(text[:10]).toordinal()
        except ValueError:
            return 0

    def _audit_dashboard(self) -> dict:
        from app.services.audit_workspace import AuditWorkspaceService

        workspace = AuditWorkspaceService(self.actor).build()
        projects = workspace.get("projects") or []
        issues = workspace.get("issues") or []
        tasks = workspace.get("tasks") or []
        recoveries = workspace.get("recoveries") or []
        summary = workspace.get("summary") or {}
        persisted = workspace.get("source") == "database"

        active_projects = [item for item in projects if item.get("statusCode") == "active" or item.get("status") == "进行中"]
        high_risk = [item for item in issues if item.get("risk") == "H"]
        overdue_tasks = [item for item in tasks if item.get("statusCode") == "overdue"]
        open_tasks = [item for item in tasks if item.get("statusCode") not in {"completed", "cancelled"}]
        closed_tasks = [item for item in tasks if item.get("statusCode") == "completed"]
        confirmed = [
            item for item in recoveries
            if item.get("statusCode") == "confirmed" or item.get("status") in {"已确认", "confirmed"}
        ]
        confirmed_amount = sum(float(item.get("amount") or 0) for item in confirmed)
        if not confirmed_amount:
            confirmed_amount = float(summary.get("directRecovery") or 0) + float(summary.get("costRecovery") or 0)

        today = date.today()

        def task_age_days(item: dict) -> int:
            raw = str(item.get("dueDate") or "")[:10]
            if not raw:
                return 0
            try:
                due = date.fromisoformat(raw)
            except ValueError:
                return 0
            return max(0, (today - due).days)

        aged_tasks = []
        for item in open_tasks:
            days = task_age_days(item)
            if item.get("statusCode") == "overdue" or days > 0:
                aged_tasks.append({**item, "openedDays": days})

        workload_map: dict[str, dict[str, Any]] = {}
        for item in projects:
            owner = str(item.get("owner") or "").strip() or "未指定"
            row = workload_map.setdefault(owner, {"owner": owner, "count": 0, "overdue": 0, "cases": 0, "clues": 0})
            row["count"] += 1
            row["cases"] += 1
            if item.get("statusCode") == "active" and item.get("endDate"):
                try:
                    if date.fromisoformat(str(item["endDate"])[:10]) < today:
                        row["overdue"] += 1
                except ValueError:
                    pass
        for item in overdue_tasks:
            owner = str(item.get("owner") or item.get("auditor") or "").strip() or "未指定"
            row = workload_map.setdefault(owner, {"owner": owner, "count": 0, "overdue": 0, "cases": 0, "clues": 0})
            row["overdue"] += 1

        priorities = sorted(
            [
                {
                    "code": item.get("code"),
                    "name": item.get("title") or item.get("name"),
                    "owner": item.get("owner") or item.get("auditor") or "",
                    "dueDate": item.get("dueDate") or item.get("endDate") or "",
                    "status": item.get("status"),
                    "statusCode": item.get("statusCode"),
                    "openedDays": task_age_days(item) if "dueDate" in item else 0,
                }
                for item in (overdue_tasks + active_projects)
            ],
            key=lambda item: (-int(item.get("openedDays") or 0), str(item.get("code") or "")),
        )[:5]

        return {
            "persisted": persisted,
            "scope": workspace.get("scope") or ("all" if self.actor and "*" in getattr(self.actor, "permission_codes", set()) else "self"),
            "source": workspace.get("source"),
            "metrics": {
                "projectCount": len(projects),
                "activeProjectCount": len(active_projects),
                "highRiskIssues": len(high_risk),
                "overdueTasks": len(overdue_tasks),
                "taskCompletionRate": summary.get("taskCompletionRate", 0),
                "confirmedRecovery": confirmed_amount,
                "issueCount": len(issues),
                "taskCount": len(tasks),
            },
            "funnel": [
                {"label": "在审项目", "value": len(active_projects)},
                {"label": "高风险问题", "value": len(high_risk)},
                {"label": "整改处理中", "value": len(open_tasks)},
                {"label": "已关闭验证", "value": len(closed_tasks)},
            ],
            "riskStructure": [
                {"label": "高风险", "value": sum(item.get("risk") == "H" for item in issues)},
                {"label": "中风险", "value": sum(item.get("risk") == "M" for item in issues)},
                {"label": "低风险", "value": sum(item.get("risk") == "L" for item in issues)},
            ],
            "ageBuckets": self._age_buckets(aged_tasks, "openedDays"),
            "workload": sorted(workload_map.values(), key=lambda item: (-item["count"], -item["overdue"], item["owner"])),
            "trend": self._audit_trend(issues, closed_tasks),
            "priorities": priorities,
            "drilldowns": {
                "projects": "/audit/projects",
                "issues": "/audit/issues",
                "rectifications": "/audit/rectifications",
                "recoveries": "/audit/recoveries",
            },
        }

    @staticmethod
    def _audit_trend(issues: list, closed_tasks: list) -> dict:
        today = date.today().replace(day=1)
        months, discovered, closed = [], [], []
        for offset in range(5, -1, -1):
            month_index = today.year * 12 + today.month - 1 - offset
            year, month = divmod(month_index, 12)
            key = f"{year:04d}-{month + 1:02d}"
            months.append(f"{month + 1}月")
            discovered.append(sum(str(item.get("date") or "").startswith(key) for item in issues))
            closed.append(sum(
                str(item.get("lastProgressAt") or item.get("dueDate") or "").startswith(key)
                for item in closed_tasks
            ))
        return {"months": months, "discovered": discovered, "closed": closed, "accepted": discovered}

    @staticmethod
    def security_contract() -> dict:
        return {"classifications": [{"code": "internal", "label": "内部", "rule": "监察人员可见"},
                                    {"code": "confidential", "label": "机密", "rule": "案件成员和访问名单可见"},
                                    {"code": "secret", "label": "秘密", "rule": "仅主办人、监察负责人和显式授权人可见"}],
                "sensitiveFields": ["举报人身份", "联系方式", "证件号", "银行账号", "谈话原文"],
                "attachmentRules": ["继承案件密级", "下载单独鉴权", "记录预览与下载日志", "秘密材料禁止批量导出"]}

    @staticmethod
    def import_schema() -> dict:
        return {"persisted": False, "templateCode": "supervision-case-archive", "version": "2026.11-preview",
                "sheets": [{"code": "cases", "required": ["案件编号", "案件名称", "受理日期", "案件来源", "主办人", "案件状态", "密级"]},
                           {"code": "objects", "required": ["案件编号", "对象类型", "对象名称"]},
                           {"code": "documents", "required": ["案件编号", "材料名称", "材料分类", "版本"]},
                           {"code": "clues", "required": ["线索编号", "接收日期", "来源渠道", "线索内容", "办理状态"]}],
                "rules": ["案件和线索编号唯一", "关联案件必须存在", "日期统一为 YYYY-MM-DD", "附件只迁移索引与校验摘要"]}

    def _case(self, code: str, data: dict) -> dict:
        model = db.session.scalar(db.select(SupervisionCase).where(SupervisionCase.code == code))
        if model: return self._case_record(model)
        case = next((deepcopy(item) for item in CASES if item["code"] == code), None)
        if case: return case
        self._required(data, {"name": "案件名称", "lead": "主办人", "acceptDate": "受理日期", "description": "案件描述"})
        return {**data, "code": code, "statusCode": data.get("currentStatus"), "status": "", "stage": 0}

    @staticmethod
    def _object_record(item: SupervisionCaseObject) -> dict:
        return {"id": item.id, "type": item.object_type, "name": item.name, "detail": item.detail or "",
                "risk": item.risk_flag, "profileType": item.profile_type or "", "profileId": item.profile_id or "",
                "status": item.status}

    @staticmethod
    def _risk_record(item: SupervisionCaseRisk) -> dict:
        return {"id": item.id, "code": item.code, "type": item.risk_type, "urgent": item.urgent,
                "description": item.description, "action": item.action, "department": item.department,
                "dueDate": item.due_date.isoformat(), "status": item.status, "progress": item.progress_json or []}

    @staticmethod
    def _penalty_record(item: SupervisionCasePenalty) -> dict:
        return {"id": item.id, "code": item.code, "name": item.subject_name, "type": item.subject_type,
                "suggestion": item.suggestion, "actual": item.actual or "", "amount": float(item.amount or 0),
                "status": item.status, "directPeople": item.direct_people,
                "accountabilityPeople": item.accountability_people,
                "executedAt": item.executed_at.isoformat() if item.executed_at else ""}

    @staticmethod
    def _document_record(item: SupervisionCaseDocument, attachment: BizAttachment | None = None) -> dict:
        return {"id": item.id, "type": item.document_type, "no": item.code, "name": item.name,
                "status": item.status, "category": item.category, "version": item.version,
                "attachmentId": item.attachment_id or "", "mimeType": attachment.mime_type if attachment else "",
                "size": attachment.size if attachment else 0, "sha256": attachment.sha256 if attachment else "",
                "uploadedAt": attachment.created_at.isoformat() if attachment and attachment.created_at else ""}

    @staticmethod
    def _amount(value: Any, label: str) -> float:
        try: amount = float(value or 0)
        except (TypeError, ValueError) as error: raise AppError("VALIDATION_ERROR", f"{label}必须为数字", 422) from error
        if amount < 0: raise AppError("VALIDATION_ERROR", f"{label}不能小于0", 422)
        return amount

    def _append_activity(self, model: SupervisionCase, title: str, content: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        model.activities_json = [{"title": title, "content": content, "user": self.actor.name,
                                  "time": now}, *(model.activities_json or [])]
        db.session.add(SupervisionCaseTimeline(case_id=model.id, case_code=model.code, event_type="business_update",
            title=title, content=content, attachment_count=0, operator_id=self.actor.id, operator_name=self.actor.name))

    @staticmethod
    def _case_model(code: str) -> SupervisionCase:
        model = db.session.scalar(db.select(SupervisionCase).where(SupervisionCase.code == code))
        if not model: raise AppError("SUPERVISION_CASE_NOT_FOUND", "监察案件不存在", 404)
        return model

    def _require_case_access(self, model: SupervisionCase) -> None:
        if self._can_view_all_cases():
            return
        header = model.raw_header_json or {}
        members = {value.strip() for value in re.split(r"[,，、]", f"{model.lead or ''}、{model.assistants or ''}") if value.strip()}
        members.update(str(value).strip() for value in header.get("accessList", []) if str(value).strip())
        if self.actor.name not in members:
            raise AppError("PERMISSION_DENIED", "当前账号不在该案件成员或授权名单中", 403)

    def _require_transition_permission(self, action: str) -> None:
        codes = set(self.actor.permission_codes)
        if "*" in codes:
            return
        required = None
        if action in {"approve_filing", "approve_conclusion", "return_investigation"}:
            required = "supervision:case:approve"
        elif action == "archive":
            required = "supervision:case:archive"
        if required and required not in codes:
            raise AppError("PERMISSION_DENIED", "当前角色无权执行该案件审批操作", 403, {"required": [required]})

    @staticmethod
    def _persistent_clue(item: SupervisionClue) -> dict:
        return {"code": item.code, "title": item.title, "source": item.source,
                "receivedAt": item.received_at.isoformat(), "reporterType": item.reporter_type,
                "reporterIdentity": getattr(item, "reporter_identity", "") or "",
                "contact": getattr(item, "contact", "") or "",
                "sensitivity": item.sensitivity,
                "sensitivityLabel": {"normal": "一般", "high": "较高", "major": "重大敏感"}.get(item.sensitivity, item.sensitivity),
                "credibility": item.credibility, "statusCode": item.status,
                "status": CLUE_STATUS.get(item.status, item.status), "owner": item.owner or "",
                "department": item.department or "", "deadline": item.deadline.isoformat(),
                "summary": item.summary, "relatedObjects": item.related_objects_json or [],
                "caseCode": item.case_code or "", "feedback": item.feedback or "",
                "ageDays": max((date.today() - item.received_at).days, 0),
                "sensitiveMasked": False}

    def _can_view_clue_sensitive(self) -> bool:
        codes = set(self.actor.permission_codes)
        return "*" in codes or "supervision:clue:sensitive" in codes

    def _clue_record(self, item: SupervisionClue) -> dict:
        record = self._persistent_clue(item)
        if self._can_view_clue_sensitive():
            record["sensitiveMasked"] = False
            return record
        identity = record.get("reporterIdentity") or ""
        contact = record.get("contact") or ""
        if (identity or contact) and not getattr(self, "_clue_mask_logged", False):
            write_operation(
                self.actor.id,
                "mask",
                "supervision_clue_sensitive",
                item.code,
                {"fields": ["reporterIdentity", "contact"], "reason": "missing supervision:clue:sensitive"},
            )
            db.session.commit()
            self._clue_mask_logged = True
        record["reporterIdentity"] = "***" if identity else ""
        record["contact"] = "***" if contact else ""
        record["sensitiveMasked"] = True
        return record

    @staticmethod
    def _persistent_visit(item: SupervisionVisit) -> dict:
        return {"code": item.code, "date": item.visited_at.isoformat(), "type": item.visit_type,
                "object": item.visit_object, "region": item.region, "caseCode": item.case_code or "",
                "purpose": item.purpose, "participants": item.participants_json or [], "owner": item.owner,
                "summary": item.summary, "conclusion": item.conclusion, "followUps": item.follow_ups_json or [],
                "statusCode": item.status, "status": {"draft": "草稿", "submitted": "已提交"}.get(item.status, item.status),
                "attachmentCount": item.attachment_count}

    def _visible_case(self, item: dict) -> dict:
        result = deepcopy(item)
        if item["classification"] in {"confidential", "secret"} and not self._can_view_sensitive(item):
            result.update({"description": "该案件内容受密级控制", "conclusion": "***", "suggestion": "***", "objects": [], "documents": []})
        return result

    def _can_access_case(self, item: dict) -> bool:
        return self._can_view_all_cases() or self.actor.name in set(item["members"] + item["accessList"])

    def _can_view_sensitive(self, item: dict) -> bool:
        return self._can_view_all_cases() or self.actor.name == item["lead"] or self.actor.name in item["accessList"]

    def _can_view_all_cases(self) -> bool:
        return user_can_view_all_cases(self.actor)

    def _can_view_all(self) -> bool:
        codes = set(self.actor.permission_codes)
        roles = {role.code for role in self.actor.roles}
        return "*" in codes or "supervision:workspace:all" in codes or bool(roles & {"admin", "inspection_lead", "test_admin"})

    @staticmethod
    def _summary(cases: list, clues: list, visits: list) -> dict:
        return {"caseCount": len(cases), "activeCases": sum(item["statusCode"] != "closed" for item in cases),
                "closedCases": sum(item["statusCode"] == "closed" for item in cases),
                "pendingClues": sum(item["statusCode"] in {"pending_assessment", "pending_assignment"} for item in clues),
                "majorClues": sum(item.get("sensitivity") == "major" for item in clues),
                "visitCount": len(visits), "penaltyAmount": sum(item["penaltyAmount"] for item in cases)}

    @staticmethod
    def _counts(items: list, field: str) -> list:
        values: dict[str, int] = {}
        for item in items: values[item[field]] = values.get(item[field], 0) + 1
        return [{"label": key, "value": value} for key, value in values.items()]

    @staticmethod
    def _case_trend(cases: list) -> dict:
        today = date.today().replace(day=1)
        months = []
        accepted, closed = [], []
        for offset in range(5, -1, -1):
            month_index = today.year * 12 + today.month - 1 - offset
            year, month = divmod(month_index, 12)
            key = f"{year:04d}-{month + 1:02d}"
            months.append(f"{month + 1}月")
            accepted.append(sum(str(item.get("acceptDate") or "").startswith(key) for item in cases))
            closed.append(sum(item.get("statusCode") == "closed" and str(item.get("closedAt") or item.get("acceptDate") or "").startswith(key) for item in cases))
        return {"months": months, "accepted": accepted, "closed": closed}

    @staticmethod
    def _age_buckets(items: list, field: str) -> list:
        return [{"label": "30天内", "value": sum(item[field] <= 30 for item in items)},
                {"label": "31-60天", "value": sum(30 < item[field] <= 60 for item in items)},
                {"label": "60天以上", "value": sum(item[field] > 60 for item in items)}]

    @staticmethod
    def _workload(cases: list, clues: list) -> list:
        owners: dict[str, dict[str, Any]] = {}
        for item in cases:
            row = owners.setdefault(item["lead"], {"owner": item["lead"], "cases": 0, "clues": 0, "overdue": 0}); row["cases"] += 1; row["overdue"] += item["openedDays"] > 60 and item["statusCode"] != "closed"
        for item in clues:
            if not item["owner"]: continue
            row = owners.setdefault(item["owner"], {"owner": item["owner"], "cases": 0, "clues": 0, "overdue": 0}); row["clues"] += 1; row["overdue"] += item["ageDays"] > 10 and item["statusCode"] != "closed"
        return sorted(owners.values(), key=lambda item: (-(item["cases"] + item["clues"]), item["owner"]))

    def _event(self, action: str, note: Any) -> dict:
        return {"action": action, "operator": self.actor.name, "note": str(note or ""), "createdAt": datetime.now(timezone.utc).isoformat()}

    @staticmethod
    def _required(data: dict, fields: dict[str, str]) -> None:
        missing = [label for key, label in fields.items() if not str(data.get(key) or "").strip()]
        if missing: raise AppError("VALIDATION_ERROR", f"请填写：{'、'.join(missing)}", 422, {"missing": missing})

    @staticmethod
    def _date(value: Any, label: str) -> date:
        try: return date.fromisoformat(str(value))
        except ValueError as error: raise AppError("VALIDATION_ERROR", f"{label}必须为 YYYY-MM-DD", 422) from error

    @staticmethod
    def _list(value: Any) -> list[str]:
        if isinstance(value, list): return [str(item).strip() for item in value if str(item).strip()]
        return [item.strip() for item in str(value or "").replace("，", ",").replace("、", ",").split(",") if item.strip()]
