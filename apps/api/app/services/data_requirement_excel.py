from __future__ import annotations

import re
from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook, load_workbook

from app.common.errors import AppError
from app.extensions import db
from app.models import DataRequirement, DataRequirementDelivery, DataRequirementRevision
from app.models.system import utcnow

MAX_ROWS = 5_000
HEADER_SCAN_ROWS = 12

STATUS_MAP = {
    "待确认": "pending",
    "待处理": "pending",
    "pending": "pending",
    "处理中": "processing",
    "分析开发中": "processing",
    "processing": "processing",
    "待验收": "acceptance",
    "验收中": "acceptance",
    "acceptance": "acceptance",
    "已完成": "completed",
    "完成": "completed",
    "completed": "completed",
    "已取消": "cancelled",
    "取消": "cancelled",
    "cancelled": "cancelled",
}

PRIORITY_MAP = {
    "低": "low",
    "低优先级": "low",
    "low": "low",
    "普通": "normal",
    "一般": "normal",
    "中": "normal",
    "normal": "normal",
    "高": "high",
    "高优先级": "high",
    "high": "high",
    "紧急": "urgent",
    "加急": "urgent",
    "urgent": "urgent",
}

_RAW_HEADER_ALIASES = {
    "需求编号": "code",
    "编号": "code",
    "需求内容": "title",
    "标题": "title",
    "需求名称": "title",
    "数据范围": "dataScope",
    "数据口径": "dataScope",
    "申请人": "requester",
    "需求人": "requester",
    "申请部门": "department",
    "部门": "department",
    "经办人": "assignee",
    "处理人": "assignee",
    "负责人": "assignee",
    "优先级": "priority",
    "需求日期": "requestedOn",
    "申请日期": "requestedOn",
    "期望日期": "expectedDate",
    "期望完成日期": "expectedDate",
    "需求说明": "description",
    "说明": "description",
    "备注": "description",
    "状态": "status",
    "进度": "progress",
    "阻塞原因": "blockReason",
    "协调事项": "blockReason",
    "SQL代码": "sql",
    "SQL 代码": "sql",
    "SQL": "sql",
    "逻辑SQL": "sql",
    "sql代码": "sql",
    "SQL名称": "sqlTitle",
    "SQL 名称": "sqlTitle",
}

TEMPLATE_HEADERS = [
    "需求编号", "需求内容", "数据范围", "申请人", "申请部门", "经办人",
    "优先级", "需求日期", "期望日期", "需求说明", "状态", "进度", "阻塞原因",
    "SQL名称", "SQL代码",
]

TEMPLATE_SAMPLE = [
    "", "经销商返利异常数据提取", "2026年经销商返利及政策数据", "何静", "审计监察部", "阿元",
    "高", "2026-12-01", "2026-12-15", "核对政策额度与实际返利差异", "待确认", 0, "",
    "返利差异提取", "SELECT dealer_id, policy_amt, actual_amt\nFROM ads_dealer_rebate\nWHERE biz_date >= '2026-01-01';",
]


def build_data_requirement_template() -> tuple[BytesIO, str]:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "数据需求台账"
    sheet.append(TEMPLATE_HEADERS)
    sheet.append(TEMPLATE_SAMPLE)
    guide = workbook.create_sheet("填写说明")
    guide.append(["字段", "是否必填", "填写说明"])
    for row in (
        ("需求编号", "否", "留空则系统自动生成；填写已有编号将更新该需求"),
        ("需求内容", "是", "需求标题/内容摘要"),
        ("数据范围", "是", "数据口径、时间范围或底表说明"),
        ("申请人", "是", "需求提出人"),
        ("申请部门", "是", "提出人所在部门"),
        ("经办人", "否", "负责处理的人"),
        ("优先级", "否", "低 / 普通 / 高 / 紧急，默认普通"),
        ("需求日期", "否", "YYYY-MM-DD，默认当天"),
        ("期望日期", "否", "YYYY-MM-DD"),
        ("需求说明", "否", "补充说明"),
        ("状态", "否", "待确认 / 处理中 / 待验收 / 已完成 / 已取消；新建默认待确认"),
        ("进度", "否", "0-100 整数"),
        ("阻塞原因", "否", "当前阻塞或需协调事项"),
        ("SQL名称", "否", "可选；有 SQL 代码时建议填写，便于在台账中区分多条 SQL"),
        ("SQL代码", "否", "可直接粘贴完整 SQL；导入后写入该需求的当前 SQL 并生成一条 SQL 记录"),
    ):
        guide.append(list(row))
    guide.append([])
    guide.append(["使用说明", "", "请保留“数据需求台账”表头，删除或覆盖示例行后填写，再在数据需求台账页上传导入。"])
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, "数据需求台账导入模板.xlsx"


def import_data_requirements(source, actor_id: str) -> dict:
    rows = parse_data_requirements(source)
    existing = {
        item.code: item
        for item in db.session.scalars(
            db.select(DataRequirement).where(DataRequirement.deleted_at.is_(None))
        ).all()
    }
    used_codes = set(existing)
    inserted = updated = skipped = 0
    errors: list[dict] = []

    for row in rows:
        code = row["code"]
        try:
            if code and code in existing:
                item = existing[code]
                _apply_row(item, row, actor_id, creating=False)
                item.version = int(item.version or 1) + 1
                _add_revision(item, actor_id, "import_update", "Excel 导入更新")
                updated += 1
            else:
                final_code = code or _next_code(used_codes)
                if final_code in existing:
                    skipped += 1
                    continue
                item = DataRequirement(
                    code=final_code,
                    title=row["title"],
                    data_scope=row["dataScope"],
                    requested_on=row["requestedOn"] or date.today(),
                    requester=row["requester"],
                    department=row["department"],
                    priority=row["priority"],
                    status=row["status"] or "pending",
                    created_by=actor_id,
                    updated_by=actor_id,
                )
                _apply_row(item, row, actor_id, creating=True)
                db.session.add(item)
                db.session.flush()
                existing[final_code] = item
                used_codes.add(final_code)
                _add_revision(item, actor_id, "import_create", "Excel 导入创建")
                inserted += 1
        except AppError as exc:
            errors.append({"rowNo": row["rowNo"], "message": exc.message})
            skipped += 1

    if inserted == 0 and updated == 0:
        message = "没有可导入的有效需求行"
        if errors:
            message = f"{message}：{errors[0]['message']}"
        raise AppError("VALIDATION_ERROR", message, 422)

    return {
        "total": len(rows),
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "errors": errors[:20],
    }


def parse_data_requirements(source) -> list[dict]:
    workbook = _load_workbook(source)
    sheet = _pick_sheet(workbook)
    matrix = [[cell.value for cell in row] for row in sheet.iter_rows()]
    header = _find_header(matrix)
    if not header:
        raise AppError("VALIDATION_ERROR", "未识别到数据需求台账表头，请使用系统下载的导入模板", 422)
    header_index, mapping = header
    parsed: list[dict] = []
    for offset, values in enumerate(matrix[header_index + 1 :], header_index + 2):
        if not any(_text(value) for value in values):
            continue
        raw = {field: _cell(values, col) for field, col in mapping.items()}
        title = _text(raw.get("title"))
        data_scope = _text(raw.get("dataScope"))
        requester = _text(raw.get("requester"))
        department = _text(raw.get("department"))
        if not title and not data_scope and not requester:
            continue
        if not title or not data_scope or not requester or not department:
            raise AppError(
                "VALIDATION_ERROR",
                f"第 {offset} 行缺少必填项（需求内容、数据范围、申请人、申请部门）",
                422,
            )
        status_label = _text(raw.get("status"))
        status = STATUS_MAP.get(status_label, STATUS_MAP.get(_norm(status_label), ""))
        if status_label and not status:
            raise AppError("VALIDATION_ERROR", f"第 {offset} 行状态无效：{status_label}", 422)
        priority_label = _text(raw.get("priority")) or "普通"
        priority = PRIORITY_MAP.get(priority_label, PRIORITY_MAP.get(_norm(priority_label), ""))
        if not priority:
            raise AppError("VALIDATION_ERROR", f"第 {offset} 行优先级无效：{priority_label}", 422)
        progress = _progress(raw.get("progress"), offset)
        requested_on = _date(raw.get("requestedOn"), f"第 {offset} 行需求日期") or date.today()
        expected_date = _date(raw.get("expectedDate"), f"第 {offset} 行期望日期")
        if expected_date and expected_date < requested_on:
            raise AppError("VALIDATION_ERROR", f"第 {offset} 行期望日期不能早于需求日期", 422)
        if len(parsed) >= MAX_ROWS:
            raise AppError("VALIDATION_ERROR", f"单次最多导入 {MAX_ROWS} 行", 422)
        parsed.append({
            "rowNo": offset,
            "code": _text(raw.get("code"))[:64],
            "title": title[:500],
            "dataScope": data_scope,
            "requester": requester[:128],
            "department": department[:128],
            "assignee": _text(raw.get("assignee"))[:128],
            "priority": priority,
            "requestedOn": requested_on,
            "expectedDate": expected_date,
            "description": _text(raw.get("description")),
            "status": status or "pending",
            "progress": progress,
            "blockReason": _text(raw.get("blockReason")),
            "sqlTitle": _text(raw.get("sqlTitle"))[:500],
            "sql": str(raw.get("sql") or "").strip(),
        })
    if not parsed:
        raise AppError("VALIDATION_ERROR", "台账中没有可导入的需求行", 422)
    return parsed


def _apply_row(item: DataRequirement, row: dict, actor_id: str, creating: bool) -> None:
    item.title = row["title"]
    item.data_scope = row["dataScope"]
    item.requester = row["requester"]
    item.department = row["department"]
    item.assignee = row["assignee"]
    item.priority = row["priority"]
    item.requested_on = row["requestedOn"]
    item.expected_date = row["expectedDate"]
    item.description = row["description"]
    item.block_reason = row["blockReason"]
    if row["progress"] is not None:
        item.progress = row["progress"]
    if creating or item.status == row["status"]:
        item.status = row["status"]
        if item.status == "completed":
            item.progress = 100
            item.completed_date = item.completed_date or date.today()
        elif item.status == "acceptance":
            item.progress = max(item.progress or 0, 90)
        elif item.status == "processing":
            item.progress = max(item.progress or 0, 10)
        elif item.status == "pending":
            item.progress = item.progress or 0
    _apply_sql(item, row.get("sql") or "", row.get("sqlTitle") or "", actor_id)
    item.updated_by = actor_id
    item.updated_at = utcnow()


def _apply_sql(item: DataRequirement, sql_code: str, sql_title: str, actor_id: str) -> None:
    sql_code = str(sql_code or "")
    if not sql_code or sql_code == item.current_sql:
        return
    sql_version = max((row.sql_version for row in item.deliveries), default=0) + 1
    sequence = max((row.sequence_no for row in item.deliveries), default=0) + 1
    title = (sql_title or "").strip() or f"导入 SQL V{sql_version}"
    item.current_sql = sql_code
    item.deliveries.append(DataRequirementDelivery(
        sequence_no=sequence, delivery_type="sql", title=title[:500], status="completed",
        completed_at=utcnow(), sql_version=sql_version, sql_code=sql_code,
        result_note="Excel 导入 SQL", created_by=actor_id,
    ))


def _add_revision(item: DataRequirement, user_id: str, action: str, note: str) -> None:
    number = max((row.revision_no for row in item.revisions), default=0) + 1
    db.session.add(DataRequirementRevision(
        requirement=item, revision_no=number, action=action,
        snapshot_json=item.to_dict(), change_note=note, created_by=user_id,
    ))


def _next_code(used_codes: set[str]) -> str:
    prefix = f"DR{utcnow().year}-"
    numbers = [
        int(code.rsplit("-", 1)[-1])
        for code in used_codes
        if code.startswith(prefix) and code.rsplit("-", 1)[-1].isdigit()
    ]
    candidate = f"{prefix}{max(numbers, default=0) + 1:03d}"
    while candidate in used_codes:
        numbers.append(int(candidate.rsplit("-", 1)[-1]))
        candidate = f"{prefix}{max(numbers) + 1:03d}"
    return candidate


def _load_workbook(source):
    if hasattr(source, "read"):
        payload = source.read()
        if hasattr(source, "seek"):
            try:
                source.seek(0)
            except Exception:
                pass
        return load_workbook(BytesIO(payload), data_only=True)
    return load_workbook(source, data_only=True)


def _pick_sheet(workbook):
    preferred = ("数据需求台账", "数据需求", "导入明细")
    for name in preferred:
        if name in workbook.sheetnames:
            return workbook[name]
    return workbook[workbook.sheetnames[0]]


def _norm(value) -> str:
    return re.sub(r"[\s_\-—:：/\\（）()]+", "", str(value or "")).casefold()


HEADER_ALIASES = {_norm(key): field for key, field in _RAW_HEADER_ALIASES.items()}


def _find_header(rows: list[list]) -> tuple[int, dict[str, int]] | None:
    required = {"title", "dataScope", "requester", "department"}
    for index, values in enumerate(rows[:HEADER_SCAN_ROWS]):
        mapping: dict[str, int] = {}
        for col, cell in enumerate(values):
            field = HEADER_ALIASES.get(_norm(cell))
            if field and field not in mapping:
                mapping[field] = col
        if required.issubset(mapping):
            return index, mapping
    return None


def _cell(values: list, index: int):
    return values[index] if 0 <= index < len(values) else None


def _text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _date(value, field: str) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip().replace("/", "-")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", f"{field}格式无效，请使用 YYYY-MM-DD", 422) from exc


def _progress(value, row_no: int) -> int | None:
    if value in (None, ""):
        return None
    try:
        progress = int(float(value))
    except (TypeError, ValueError) as exc:
        raise AppError("VALIDATION_ERROR", f"第 {row_no} 行进度必须是 0-100 的整数", 422) from exc
    if not 0 <= progress <= 100:
        raise AppError("VALIDATION_ERROR", f"第 {row_no} 行进度必须在 0 到 100 之间", 422)
    return progress
