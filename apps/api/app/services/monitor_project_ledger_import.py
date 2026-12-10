from __future__ import annotations

import re
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook, load_workbook

from app.common.errors import AppError
from app.extensions import db
from app.models import ModelProject, ModelProjectRevision, ModelSqlVersion
from app.models.system import utcnow

TEMPLATE_HEADERS = [
    "项目编号", "监管类别", "项目名称", "项目状态", "负责人", "协助人",
    "建议监管周期", "实际监管周期", "数据来源", "项目规划详情", "监管逻辑",
    "计划上线日期", "实际上线日期", "最近执行日期", "规划优先级", "备注",
]

TEMPLATE_SAMPLE = [
    "MX-001", "经销商", "经销商返利异常监测", "开发中", "阿元", "小林",
    "月", "月", "返利明细/政策表", "覆盖经销商返利异常识别", "比对政策与实发返利差异",
    "2026-12-31", "", "", "P1", "示例行，导入前请删除或覆盖",
]


STATUS_MAP = {
    "已上线": "running",
    "正常运行": "running",
    "试运行": "trial",
    "开发中": "developing",
    "规划中": "planning",
    "未启动": "planning",
    "待维护": "maintenance",
    "已停用": "disabled",
    "停用": "disabled",
    "running": "running",
    "trial": "trial",
    "developing": "developing",
    "planning": "planning",
    "maintenance": "maintenance",
    "disabled": "disabled",
}

PROGRESS_BY_STATUS = {
    "running": 100,
    "trial": 80,
    "developing": 50,
    "planning": 20,
    "maintenance": 70,
    "disabled": 0,
}

CYCLE_LABEL = {
    "日": "每日", "每日": "每日",
    "周": "每周", "每周": "每周",
    "月": "每月", "每月": "每月",
    "季": "每季", "季度": "每季", "每季": "每季",
    "半年": "半年", "年": "每年", "每年": "每年",
    "按需": "按需执行",
}

_RAW_HEADER_ALIASES = {
    "项目编号": "code",
    "监管类别": "category",
    "项目名称": "name",
    "项目状态": "status",
    "负责人": "owner",
    "协助人": "assistant",
    "建议监管周期": "suggestedCycle",
    "实际监管周期": "actualCycle",
    "数据来源": "dataSource",
    "项目规划详情": "planDetail",
    "监管逻辑": "modelLogic",
    "计划上线日期": "plannedOnlineAt",
    "实际上线日期": "actualOnlineAt",
    "最近执行日期": "lastRunAt",
    "规划优先级": "planPriority",
    "备注": "remark",
}


def build_monitor_project_ledger_template() -> tuple[BytesIO, str]:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "项目总台账"
    sheet.append(TEMPLATE_HEADERS)
    sheet.append(TEMPLATE_SAMPLE)
    guide = workbook.create_sheet("填写说明")
    guide.append(["字段", "是否必填", "填写说明"])
    guide_rows = [
        ("项目编号", "是", "建议格式如 MX-001；已存在编号将更新对应项目"),
        ("项目名称", "是", "模型/监测项目名称"),
        ("监管类别", "否", "如经销商、供应链、费用等"),
        ("项目状态", "否", "已上线/试运行/开发中/规划中/未启动/待维护/已停用"),
        ("负责人", "否", "未填时导入为“未登记”"),
        ("协助人", "否", "可填写多人，用顿号或逗号分隔"),
        ("建议监管周期 / 实际监管周期", "否", "日/周/月/季/半年/年/按需"),
        ("数据来源", "否", "输入数据范围或底表说明"),
        ("项目规划详情", "否", "项目说明或规划摘要"),
        ("监管逻辑", "否", "模型逻辑摘要"),
        ("计划/实际/最近执行日期", "否", "日期格式 YYYY-MM-DD"),
        ("规划优先级", "否", "如 P0 / P1 / P2"),
        ("备注", "否", "补充说明"),
    ]
    for row in guide_rows:
        guide.append(list(row))
    guide.append([])
    guide.append(["使用说明", "", "请保留“项目总台账”表头，删除或覆盖示例行后填写，再在模型项目台账页上传导入。"])
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, "审监监测项目总台账导入模板.xlsx"


def preview_monitor_project_ledger(source) -> dict:
    rows = parse_monitor_project_ledger(source)
    statuses: dict[str, int] = {}
    categories: dict[str, int] = {}
    for row in rows:
        statuses[row["statusLabel"] or "未填写"] = statuses.get(row["statusLabel"] or "未填写", 0) + 1
        categories[row["category"] or "未分类"] = categories.get(row["category"] or "未分类", 0) + 1
    return {
        "total": len(rows),
        "statuses": statuses,
        "categories": categories,
        "sample": [_jsonable_row(row) for row in rows[:5]],
    }


def _jsonable_row(row: dict) -> dict:
    data = dict(row)
    for key, value in list(data.items()):
        if isinstance(value, datetime):
            data[key] = value.isoformat(sep=" ", timespec="seconds")
        elif isinstance(value, date):
            data[key] = value.isoformat()
    return data


def import_monitor_project_ledger(source, actor_id: str, refresh: bool = False) -> dict:
    """Import 《审监监测项目总台账》 Excel into V2 model projects."""
    rows = parse_monitor_project_ledger(source)
    existing_by_legacy = {
        row.legacy_id: row
        for row in db.session.scalars(db.select(ModelProject).where(ModelProject.legacy_id.is_not(None)))
    }
    existing_by_code = {
        row.code: row
        for row in db.session.scalars(db.select(ModelProject).where(ModelProject.deleted_at.is_(None)))
    }
    codes = set(existing_by_code)
    report = {"inserted": 0, "updated": 0, "skipped": 0, "total": len(rows)}

    for index, row in enumerate(rows, 1):
        legacy_id = row["legacyId"]
        current = existing_by_legacy.get(legacy_id) or existing_by_code.get(row["code"])
        values = _project_values(row, index)
        if current and not refresh:
            report["skipped"] += 1
            continue
        if current:
            for key, value in values.items():
                setattr(current, key, value)
            current.updated_by = actor_id
            current.deleted_at = None
            if not current.legacy_id:
                current.legacy_id = legacy_id
            item = current
            report["updated"] += 1
            note = "刷新审监监测台账"
        else:
            code = _unique_code(row["code"], codes)
            item = ModelProject(code=code, legacy_id=legacy_id, created_by=actor_id, updated_by=actor_id, **values)
            db.session.add(item)
            db.session.flush()
            item.sql_versions.append(ModelSqlVersion(
                version_no=1, title="初始占位", sql_code="-- 审监监测台账初始化，待补充正式 SQL\nSELECT 1;",
                change_note="审监监测台账初始化", created_by=actor_id,
            ))
            report["inserted"] += 1
            note = "审监监测台账初始化"
        db.session.flush()
        revision_no = max((row.revision_no for row in item.revisions), default=0) + 1
        snapshot = item.to_dict()
        snapshot.pop("runs", None)
        db.session.add(ModelProjectRevision(
            project=item, revision_no=revision_no, snapshot_json=snapshot,
            change_note=note, created_by=actor_id,
        ))
    db.session.commit()
    return report


def parse_monitor_project_ledger(source) -> list[dict]:
    workbook = _load_workbook(source)
    sheet = _pick_sheet(workbook)
    rows = [[cell.value for cell in row] for row in sheet.iter_rows()]
    header = _find_header(rows)
    if not header:
        raise AppError("VALIDATION_ERROR", "未识别到项目总台账表头（需含项目编号、项目名称等列）", 422)
    header_index, mapping = header
    parsed: list[dict] = []
    seen: set[str] = set()
    for offset, values in enumerate(rows[header_index + 1 :], header_index + 2):
        raw = {field: _cell(values, col) for field, col in mapping.items()}
        code = _text(raw.get("code"))
        name = _text(raw.get("name"))
        if not code and not name:
            continue
        if not _is_project_code(code) or not name:
            continue
        if code in seen:
            raise AppError("VALIDATION_ERROR", f"第 {offset} 行项目编号重复：{code}", 422)
        seen.add(code)
        status_label = _text(raw.get("status"))
        status = STATUS_MAP.get(status_label, "planning")
        suggested = _text(raw.get("suggestedCycle"))
        actual = _text(raw.get("actualCycle"))
        monitor_cycle = _extract_cycle(actual or suggested)
        plan_priority = _text(raw.get("planPriority"))
        remark = _text(raw.get("remark"))
        next_action = remark or (f"优先级 {plan_priority}" if plan_priority else "")
        if status_label == "未启动" and not next_action:
            next_action = "未启动，待排期"
        parsed.append({
            "rowNo": offset,
            "legacyId": f"monitor-ledger:{code}",
            "code": code,
            "name": name,
            "category": _text(raw.get("category")),
            "statusLabel": status_label,
            "status": status,
            "owner": _text(raw.get("owner")) or "未登记",
            "assistant": _text(raw.get("assistant")),
            "suggestedCycle": suggested,
            "actualCycle": actual,
            "monitorCycle": monitor_cycle,
            "runCycle": CYCLE_LABEL.get(monitor_cycle, monitor_cycle or "按需执行"),
            "dataSource": _text(raw.get("dataSource")),
            "planDetail": _text(raw.get("planDetail")),
            "modelLogic": _text(raw.get("modelLogic")),
            "plannedOnlineAt": _datetime(raw.get("plannedOnlineAt")),
            "actualOnlineAt": _datetime(raw.get("actualOnlineAt")),
            "lastRunAt": _datetime(raw.get("lastRunAt")),
            "planPriority": plan_priority,
            "remark": remark,
            "nextAction": next_action[:1000],
            "progress": 0 if status_label == "未启动" else PROGRESS_BY_STATUS.get(status, 20),
        })
    if not parsed:
        raise AppError("VALIDATION_ERROR", "台账中没有可导入的项目行", 422)
    return parsed


def _project_values(row: dict, sort_order: int) -> dict:
    category = row["category"] or "其他"
    cycle_note_parts = [part for part in (row["suggestedCycle"], row["actualCycle"]) if part]
    health = row["remark"] or f"来自审监监测台账 · {row['statusLabel'] or row['status']}"
    return {
        "name": row["name"][:255],
        "project_type": "风险监测模型",
        "business_domain": category[:128],
        "owner": row["owner"][:128],
        "status": row["status"],
        "semantic_version": "V1.0" if row["status"] == "running" else "V0.1",
        "description": row["planDetail"] or row["name"],
        "run_cycle": (row["runCycle"] or "按需执行")[:32],
        "alert_owners": row["assistant"][:500],
        "health_note": health[:500],
        "model_logic": row["modelLogic"],
        "input_scope": row["dataSource"] or "待配置",
        "output_description": "待配置",
        "validation_rule": "待配置",
        "maintenance_note": row["remark"],
        "ledger_category": category[:64],
        "monitor_cycle": (row["monitorCycle"] or "按需")[:16],
        "cycle_note": "；".join(cycle_note_parts),
        "plan_detail": row["planDetail"],
        "next_action": row["nextAction"],
        "progress": int(row["progress"]),
        "sort_order": sort_order,
        "last_run_at": row["lastRunAt"],
        "next_run_at": row["plannedOnlineAt"] if row["status"] in {"planning", "developing"} else None,
        "assistant": row["assistant"][:128],
        "plan_priority": row["planPriority"][:16],
        "planned_online_at": row["plannedOnlineAt"],
        "actual_online_at": row["actualOnlineAt"],
        "updated_at": utcnow(),
    }


def _load_workbook(source):
    if hasattr(source, "read"):
        payload = source.read()
        if hasattr(source, "seek"):
            try:
                source.seek(0)
            except Exception:
                pass
        return load_workbook(BytesIO(payload), data_only=True)
    path = Path(source)
    if not path.exists():
        raise AppError("NOT_FOUND", f"台账文件不存在：{path}", 404)
    return load_workbook(path, data_only=True)


def _pick_sheet(workbook):
    preferred = ("项目总台账", "审监监测项目总台账", "项目台账")
    for name in preferred:
        if name in workbook.sheetnames:
            return workbook[name]
    return workbook[workbook.sheetnames[0]]


def _norm_header(value) -> str:
    return re.sub(r"[\s_\-—:：/\\（）()]+", "", str(value or "")).casefold()


HEADER_ALIASES = {_norm_header(key): field for key, field in _RAW_HEADER_ALIASES.items()}


def _find_header(rows: list[list]) -> tuple[int, dict[str, int]] | None:
    required = {"code", "name"}
    for index, values in enumerate(rows[:12]):
        mapping: dict[str, int] = {}
        for col, cell in enumerate(values):
            field = HEADER_ALIASES.get(_norm_header(cell))
            if field and field not in mapping:
                mapping[field] = col
        if required.issubset(mapping):
            return index, mapping
    return None


def _is_project_code(code: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z]{1,6}-\d{1,4}", code))


def _extract_cycle(text: str) -> str:
    cleaned = text.replace("建议：", "").replace("建议:", "").strip()
    token_map = (
        ("半年", "半年"), ("季度", "季"), ("每日", "日"), ("每周", "周"), ("每月", "月"),
        ("每季", "季"), ("每年", "年"), ("按需", "按需"), ("日", "日"), ("周", "周"),
        ("月", "月"), ("季", "季"), ("年", "年"),
    )
    hits = [(cleaned.find(token), mapped) for token, mapped in token_map if token in cleaned]
    if hits:
        return min(hits, key=lambda item: item[0])[1]
    return cleaned[:16] if cleaned else "按需"


def _unique_code(code: str, codes: set[str]) -> str:
    candidate = code.strip()[:64]
    if candidate not in codes:
        codes.add(candidate)
        return candidate
    suffix = 2
    while f"{candidate}-{suffix}" in codes:
        suffix += 1
    result = f"{candidate}-{suffix}"
    codes.add(result)
    return result


def _cell(values: list, index: int):
    return values[index] if 0 <= index < len(values) else None


def _text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _datetime(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = str(value).strip().replace("Z", "").replace("T", " ")
    for size, pattern in ((19, "%Y-%m-%d %H:%M:%S"), (16, "%Y-%m-%d %H:%M"), (10, "%Y-%m-%d")):
        try:
            return datetime.strptime(text[:size], pattern)
        except ValueError:
            continue
    return None
