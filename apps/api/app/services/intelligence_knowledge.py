from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone

from app.common.errors import AppError
from app.services.policy_catalog import policy_documents, policy_facets, policy_file_path, policy_haystack, policy_source


EMPLOYEES = [
    {"id":"EP-001","code":"RY2026-018","name":"张某｜采购中心","short":"张某","category":"关键采购岗位","description":"负责原材料采购及供应商准入，近期出现合作商关联和异常业务集中信号。","meta":"采购中心 · 采购经理","department":"采购中心","position":"采购经理","status":"高风险","score":88,"tone":"danger","source":"员工主数据/岗位风险/业务监测/监察案件","facts":[{"label":"所属部门","value":"采购中心"},{"label":"岗位","value":"采购经理"},{"label":"画像更新时间","value":"2026-11-10 10:30"},{"label":"关注状态","value":"重点关注"}],"signals":[{"title":"合作商关系信号","detail":"紧急联系人与供应商历史联系人重合。","level":"高风险","tone":"danger","source":"关系模型","occurredAt":"2026-11-09"},{"title":"业务集中度异常","detail":"经办供应商订单金额半年增长186%。","level":"高风险","tone":"danger","source":"采购订单模型","occurredAt":"2026-11-08"}],"radar":[86,72,81,78,91,64],"trend":[52,58,63,71,82,88],"relations":[{"type":"合作商","id":"BP-001","name":"广州某材料商","risk":"高"},{"type":"线索","id":"XL2026-041","name":"利益输送线索","risk":"高"}],"events":[{"title":"风险信息完成复核","detail":"核对关联数据及业务反馈。","time":"2026-11-10 10:18","user":"何静"}],"actions":["发起利益冲突专项复核","核验关联合作商工商档案","持续监测订单和价格变化"]},
    {"id":"EP-002","code":"RY2026-026","name":"李某｜渠道运营中心","short":"李某","category":"门店运营岗位","description":"多次涉及门店费用真实性核查，存在异常审批和集中报销信号。","meta":"渠道运营中心 · 区域经理","department":"渠道运营中心","position":"区域经理","status":"中风险","score":72,"tone":"warning","source":"员工主数据/费用模型","facts":[{"label":"所属部门","value":"渠道运营中心"},{"label":"岗位","value":"区域经理"},{"label":"画像更新时间","value":"2026-11-10 09:40"},{"label":"关注状态","value":"持续监测"}],"signals":[{"title":"费用审批异常","detail":"审批门店费用异常率高于部门均值。","level":"中风险","tone":"warning","source":"费用模型","occurredAt":"2026-11-06"}],"radar":[68,76,62,58,70,55],"trend":[44,49,54,62,69,72],"relations":[],"events":[],"actions":["持续监测费用审批","开展岗位廉洁提醒"]},
    {"id":"EP-003","code":"RY2026-031","name":"王某｜财经中心","short":"王某","category":"资金审核岗位","description":"近期补卡、非工作时间登录和大额付款复核行为需要关注。","meta":"财经中心 · 资金专员","department":"财经中心","position":"资金专员","status":"中风险","score":66,"tone":"warning","source":"员工主数据/考勤/登录日志","facts":[{"label":"所属部门","value":"财经中心"},{"label":"岗位","value":"资金专员"},{"label":"画像更新时间","value":"2026-11-09 18:20"},{"label":"关注状态","value":"一般关注"}],"signals":[{"title":"非工作时间系统登录","detail":"近30天出现4次深夜登录。","level":"关注","tone":"info","source":"登录日志","occurredAt":"2026-11-05"}],"radar":[74,62,79,70,48,55],"trend":[39,44,51,58,62,66],"relations":[],"events":[],"actions":["向部门负责人核实异常登录"]},
]

PARTNERS = [
    {"id":"BP-001","masterId":"MDM-S-000128","code":"HZ2026-012","name":"贝卡特纺织品（无锡）有限公司","short":"贝卡特","category":"原材料供应商","description":"床垫布来料克重偏离合同及质量标准，已关联监察案件和违约处罚。","meta":"合作 4.6年 · 年交易 2,860万","status":"高风险","score":91,"tone":"danger","source":"合作商主数据/工商/交易/案件","watchlisted":True,"blacklisted":False,"facts":[{"label":"统一主数据ID","value":"MDM-S-000128"},{"label":"合作类型","value":"原材料供应商"},{"label":"年度交易","value":"2,860万"},{"label":"当前状态","value":"限制合作"}],"signals":[{"title":"质量违约风险","detail":"多个批次来料克重低于合同标准。","level":"高风险","tone":"danger","source":"质量系统","occurredAt":"2026-11-06"},{"title":"关联监察案件","detail":"案件 JC2026065 正在结论审核。","level":"调查中","tone":"warning","source":"监察案件","occurredAt":"2026-11-03"}],"radar":[42,56,78,88,64],"trend":[62,66,72,79,86,91],"relations":[{"type":"法人","id":"P-001","name":"周某","detail":"持股62%"},{"type":"内部员工","id":"EP-001","name":"张某","detail":"联系人交叉"},{"type":"案件","id":"JC2026065","name":"材料质量案件","detail":"办理中"}],"assessmentHistory":[{"version":"PARTNER-3.1","score":91,"level":"高风险","executedAt":"2026-11-10 02:06","taskCode":"RISK-TASK-2026111001"},{"version":"PARTNER-3.0","score":82,"level":"高风险","executedAt":"2026-10-10 02:03","taskCode":"RISK-TASK-2026101001"}],"events":[],"actions":["执行违约处罚审批","完成问题批次差异金额核算","提高后续批次抽检比例"]},
    {"id":"BP-002","masterId":"MDM-S-000219","code":"HZ2026-019","name":"佛山市中深爱的科技有限公司","short":"中深爱的","category":"成品供应商","description":"存在原材料采购脱离指定供应体系的行为，处罚建议正在审批。","meta":"合作 3.2年 · 年交易 1,480万","status":"高风险","score":84,"tone":"danger","source":"合作商主数据/采购/处罚","watchlisted":True,"blacklisted":False,"facts":[{"label":"统一主数据ID","value":"MDM-S-000219"},{"label":"合作类型","value":"成品供应商"},{"label":"年度交易","value":"1,480万"},{"label":"当前状态","value":"整改观察"}],"signals":[{"title":"采购脱管风险","detail":"海绵类材料未向指定供应商下单。","level":"高风险","tone":"danger","source":"采购订单","occurredAt":"2026-11-02"}],"radar":[48,61,80,65,72],"trend":[58,62,69,75,82,84],"relations":[],"assessmentHistory":[],"events":[],"actions":["追溯异常采购批次","三个月整改观察"]},
    {"id":"BP-003","masterId":"MDM-D-000327","code":"HZ2026-027","name":"杭州某经销商","short":"杭州经销商","category":"经销商","description":"跨区域订单和业绩归属存在异常，已纳入定制业务业绩转移调查。","meta":"合作 5.8年 · 年交易 3,120万","status":"中风险","score":74,"tone":"warning","source":"经销商主数据/订单","watchlisted":False,"blacklisted":False,"facts":[{"label":"统一主数据ID","value":"MDM-D-000327"},{"label":"合作类型","value":"经销商"},{"label":"年度交易","value":"3,120万"},{"label":"当前状态","value":"调查中"}],"signals":[{"title":"业绩转移风险","detail":"多个订单实际履约门店与归属门店不一致。","level":"中风险","tone":"warning","source":"订单模型","occurredAt":"2026-10-28"}],"radar":[35,52,76,41,68],"trend":[48,54,59,65,70,74],"relations":[],"assessmentHistory":[],"events":[],"actions":["完成订单归属访谈"]},
]

LIBRARIES = {"policies":"制度库","business-standards":"业务标准库","work-templates":"工作模板库","position-risks":"岗位风险标准库","position-skills":"岗位技能库"}
DOCUMENTS = [
    {"id":"DOC-002","library":"business-standards","code":"BZ-2026-033","title":"经销商补贴核算业务标准","category":"渠道管理","tags":["经销商","补贴"],"version":"V2.1","status":"review","statusLabel":"待审核","owner":"渠道运营中心","effectiveFrom":"2026-12-01","effectiveTo":"2027-11-30","visibility":"指定部门","attachmentCount":3,"source":"业务标准文档","updatedAt":"2026-11-09 16:10","summary":"统一补贴申请、核算、审批和差异追溯口径。"},
    {"id":"DOC-003","library":"work-templates","code":"MB-2026-009","title":"监察案件调查报告模板","category":"监察模板","tags":["案件","报告"],"version":"V1.8","status":"published","statusLabel":"已发布","owner":"监察组","effectiveFrom":"2026-09-01","effectiveTo":"","visibility":"审监人员","attachmentCount":1,"source":"工作模板库","updatedAt":"2026-09-18 10:30","summary":"适用于监察案件事实、证据、定性和处理建议编制。"},
    {"id":"DOC-004","library":"position-risks","code":"GW-2026-021","title":"采购经理岗位风险标准","category":"采购岗位","tags":["关键岗位","采购"],"version":"V4.0","status":"published","statusLabel":"已发布","owner":"审计监察部","effectiveFrom":"2026-11-01","effectiveTo":"2027-10-31","visibility":"全员","attachmentCount":2,"source":"岗位风险配置","updatedAt":"2026-11-01 09:00","summary":"覆盖价格商定、合作商引入、合同和资金审批等岗位风险。"},
    {"id":"DOC-005","library":"position-skills","code":"JN-2026-014","title":"审计项目经理岗位技能指南","category":"审计岗位","tags":["审计","项目管理"],"version":"V2.0","status":"draft","statusLabel":"草稿","owner":"审计组","effectiveFrom":"","effectiveTo":"","visibility":"审监人员","attachmentCount":4,"source":"岗位技能库","updatedAt":"2026-11-10 09:20","summary":"说明审计立项、实施、沟通、报告与整改验证所需能力。"},
]


class IntelligenceKnowledgeService:
    def __init__(self, actor): self.actor = actor

    def profile_workspace(self, subject: str) -> dict:
        items = self._profiles(subject)
        return {"source":"migration-preview","migrationPending":True,"persisted":False,"scope":"all" if self._all() else "self",
                "subject":subject,"items":deepcopy(items),"summary":{"total":2486 if subject=="employees" else 3268,"highRisk":18 if subject=="employees" else 32,"watchlisted":24 if subject=="employees" else 46,"pendingSignals":42 if subject=="employees" else 57},
                "radarLabels":["岗位风险","行为风险","财务风险","操作风险","关联风险","背景风险"] if subject=="employees" else ["基础信息","财务经营","交易行为","人员关系","供应链"],
                "sourceFields":["source","signals.source","signals.occurredAt","events.user","events.time"],"permissions":{"sensitive":"supervision:profile:sensitive" if subject=="employees" else "supervision:partner:sensitive"}}

    def profile_detail(self, subject: str, profile_id: str) -> dict:
        item = next((deepcopy(row) for row in self._profiles(subject) if row["id"]==profile_id), None)
        if not item: raise AppError("PROFILE_NOT_FOUND", "风险画像不存在", 404)
        return {"persisted":False,"record":item,"attachments":[{"id":"ATT-PREVIEW-1","name":"风险证据摘要.pdf","classification":"internal","version":1}],"auditTrail":item.get("events",[])}

    def update_watch(self, partner_id: str, data: dict) -> dict:
        item = self._partner(partner_id); action=str(data.get("action") or "")
        if action not in {"watch","unwatch","blacklist","remove_blacklist"}: raise AppError("VALIDATION_ERROR", "不支持的关注操作", 422)
        if action in {"blacklist","remove_blacklist"} and not str(data.get("reason") or "").strip(): raise AppError("VALIDATION_ERROR", "黑名单变更必须填写原因", 422)
        item["watchlisted"] = action=="watch" if action in {"watch","unwatch"} else item["watchlisted"]
        item["blacklisted"] = action=="blacklist" if action in {"blacklist","remove_blacklist"} else item["blacklisted"]
        return {"persisted":False,"record":item,"event":{"action":action,"reason":str(data.get("reason") or ""),"operator":self.actor.name,"time":datetime.now(timezone.utc).isoformat()}}

    def reverse_person(self, keyword: str) -> dict:
        if len(keyword.strip()) < 2: raise AppError("VALIDATION_ERROR", "请输入至少两个字符的姓名或手机号", 422)
        nodes=[{"type":"自然人","id":"P-001","name":"周某","match":"姓名/历史手机号"},{"type":"合作商","id":"BP-001","name":PARTNERS[0]["name"],"match":"法人/受益人"},{"type":"员工","id":"EP-001","name":"张某","match":"紧急联系人交叉"}]
        return {"persisted":False,"keyword":keyword,"count":len(nodes),"nodes":nodes,"edges":[{"from":"P-001","to":"BP-001","relation":"法人及受益人"},{"from":"P-001","to":"EP-001","relation":"联系方式交叉"}]}

    def evaluate_partner(self, partner_id: str, data: dict) -> dict:
        item=self._partner(partner_id); mode=str(data.get("mode") or "incremental")
        if mode not in {"full","incremental"}: raise AppError("VALIDATION_ERROR", "仅支持全量或增量评估", 422)
        result={"version":"PARTNER-3.1","score":item["score"],"level":item["status"],"executedAt":datetime.now(timezone.utc).isoformat(),"taskCode":f"PROFILE-{datetime.now().strftime('%Y%m%d%H%M%S')}","mode":mode}
        return {"persisted":False,"partnerId":partner_id,"result":result,"factors":deepcopy(item["signals"])}

    def knowledge_workspace(self, library: str, query: str="", status: str="", filters: dict | None = None) -> dict:
        self._library(library)
        filters = filters or {}
        source_rows = policy_documents() if library=="policies" else [deepcopy(row) for row in DOCUMENTS if row["library"]==library]
        rows = source_rows
        if query:
            needle = query.lower()
            if library=="policies":
                rows=[row for row in rows if needle in policy_haystack(row)]
            else:
                rows=[row for row in rows if needle in (row["title"]+row["summary"]+" ".join(row["tags"])).lower()]
        if status: rows=[row for row in rows if row["status"]==status]
        for key in ("categoryL1", "categoryL2", "departmentL1", "secretLevel", "docType"):
            value = str(filters.get(key) or "").strip()
            if value: rows=[row for row in rows if str(row.get(key) or "")==value]
        payload = {"source":"migration-preview","migrationPending":True,"persisted":False,"library":{"code":library,"name":LIBRARIES[library]},"items":rows,
                "summary":{"total":len(rows),"published":sum(row["status"]=="published" for row in rows),"pending":sum(row["status"]=="review" for row in rows),"expiring":sum(bool(row.get("effectiveTo")) and str(row.get("effectiveTo"))<="2027-01-31" for row in rows)},
                "workflow":["draft","review","published","expired","abolished"],"visibilityOptions":["全员","审监人员","指定部门","管理员"]}
        if library=="policies":
            catalog = policy_source()
            payload["catalog"] = catalog
            payload["facets"] = policy_facets(source_rows)
            payload["summary"].update({
                "files": sum(bool(row.get("hasFile")) for row in rows),
                "confidential": sum(row.get("secretLevel") in {"机密", "绝密"} for row in rows),
                "process": sum(row.get("docType")=="流程" for row in rows),
            })
        return payload

    def policy_file(self, document_id: str):
        row = next((item for item in policy_documents() if item["id"]==document_id), None)
        if not row: raise AppError("DOCUMENT_NOT_FOUND", "制度不存在", 404)
        path = policy_file_path(row)
        if not path: raise AppError("POLICY_FILE_NOT_FOUND", "该制度尚未接入原文文件", 404)
        return path, str(row.get("fileName") or path.name)

    def validate_document(self, library: str, data: dict) -> dict:
        self._library(library)
        missing=[name for key,name in {"title":"文档名称","category":"分类","owner":"维护部门","visibility":"可见范围"}.items() if not str(data.get(key) or "").strip()]
        if missing: raise AppError("VALIDATION_ERROR", f"请填写：{'、'.join(missing)}", 422)
        version=str(data.get("version") or "V1.0")
        if not version.startswith("V"): raise AppError("VALIDATION_ERROR", "版本号应以 V 开头", 422)
        record={"id":str(data.get("id") or f"DOC-PREVIEW-{datetime.now().strftime('%H%M%S')}") ,"library":library,"code":str(data.get("code") or f"PRE-{datetime.now().strftime('%Y%m%d%H%M%S')}"),
                "title":str(data["title"]),"category":str(data["category"]),"tags":data.get("tags") or [],"version":version,"status":"draft","statusLabel":"草稿","owner":str(data["owner"]),
                "effectiveFrom":str(data.get("effectiveFrom") or ""),"effectiveTo":str(data.get("effectiveTo") or ""),"visibility":str(data["visibility"]),"attachmentCount":int(data.get("attachmentCount") or 0),
                "source":str(data.get("source") or "页面登记"),"updatedAt":datetime.now(timezone.utc).isoformat(),"summary":str(data.get("summary") or "")}
        return {"persisted":False,"record":record}

    def transition_document(self, document_id: str, data: dict) -> dict:
        row=next((item for item in [*policy_documents(), *deepcopy(DOCUMENTS)] if item["id"]==document_id), None)
        if not row: raise AppError("DOCUMENT_NOT_FOUND", "知识文档不存在", 404)
        action=str(data.get("action") or ""); current=str(data.get("currentStatus") or row["status"])
        transitions={"draft":{"submit":"review"},"review":{"publish":"published","reject":"draft"},"published":{"expire":"expired","abolish":"abolished"}}
        target=transitions.get(current,{}).get(action)
        if not target: raise AppError("DOCUMENT_TRANSITION_INVALID", "当前状态不允许此操作", 409)
        if action in {"publish","reject","abolish"} and not str(data.get("note") or "").strip(): raise AppError("VALIDATION_ERROR", "请填写审批或变更说明", 422)
        labels={"draft":"草稿","review":"待审核","published":"已发布","expired":"已失效","abolished":"已废止"}
        return {"persisted":False,"record":{**row,"status":target,"statusLabel":labels[target],"updatedAt":datetime.now(timezone.utc).isoformat()},"event":{"from":current,"to":target,"action":action,"note":str(data.get("note") or ""),"operator":self.actor.name}}

    @staticmethod
    def _profiles(subject: str) -> list:
        if subject=="employees": return EMPLOYEES
        if subject=="partners": return PARTNERS
        raise AppError("PROFILE_SUBJECT_INVALID", "不支持的画像类型", 404)

    @staticmethod
    def _partner(partner_id: str) -> dict:
        row=next((deepcopy(item) for item in PARTNERS if item["id"]==partner_id), None)
        if not row: raise AppError("PROFILE_NOT_FOUND", "合作商画像不存在", 404)
        return row

    @staticmethod
    def _library(library: str) -> None:
        if library not in LIBRARIES: raise AppError("KNOWLEDGE_LIBRARY_INVALID", "不支持的知识库类型", 404)

    def _all(self) -> bool:
        codes=set(self.actor.permission_codes)
        return "*" in codes or "supervision:profile:all" in codes
