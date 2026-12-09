from __future__ import annotations

import io
import re
from datetime import date, datetime, timedelta
from decimal import Decimal

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.common.errors import AppError
from app.extensions import db
from app.models import ManagementWorkDetail
from app.models.system import utcnow


DETAIL_MODULES = {
    "inspection": {
        "label": "监察工作明细",
        "sheet": "1-监察工作台账",
        "headers": [
            "月份", "序号", "项目属性", "案件编码", "工作内容", "是否需要挽损", "待挽损金额",
            "是否已追回", "已追回金额", "审批放弃金额", "案件类型", "交付内容", "负责人员",
            "协助人员", "受理时间", "完成状态", "涉及商/员工", "备注", "案件属性",
        ],
    },
    "inspection_recovery": {
        "label": "监察挽损明细",
        "sheet": "1-监察工作台账",
        "headers": [
            "序号", "月份", "项目属性", "工作内容", "事业部", "案件类型", "交付内容", "负责人员",
            "协助人员", "受理时间", "完成状态", "涉及商/员工", "挽损金额", "处罚金额",
            "审批放弃金额", "实际挽回损失金额",
        ],
    },
    "audit_recovery": {
        "label": "审计月度挽损明细",
        "sheet": "2-审计工作台账",
        "headers": ["月份", "项目", "挽损", "备注"],
    },
    "digital": {
        "label": "数字化项目明细",
        "sheet": "3-1数字化工作台账",
        "headers": [
            "序号", "项目名称", "项目类型", "交付内容", "负责人员", "协助人员",
            "预计完成时间", "实际完成时间", "线索输出数量", "挽损金额", "说明",
        ],
    },
    "major_risk": {
        "label": "重大风险事件",
        "sheet": "2-3重大风险事件台账",
        "headers": ["序号", "风险事件标题", "风险影响类型", "事件相关一级部门", "上报日期", "事件状态", "关闭日期", "备注"],
    },
    "policy": {
        "label": "制度管理台账",
        "sheet": "2-4制度管理台账",
        "headers": ["序号", "制度名称", "制度起草一级部门", "新增/修订", "审核结果", "备注"],
    },
}

STATUS_ALIASES = {
    "": "pending", "待处理": "pending", "调查中": "processing", "处理中": "processing",
    "完成调查": "completed", "完成": "completed", "已完成": "completed",
    "已关闭": "closed", "闭环关闭": "闭环关闭", "持续跟进": "持续跟进",
    "已发布": "已发布", "审核中": "审核中", "已废止": "已废止",
    "pending": "pending", "processing": "processing", "completed": "completed", "closed": "closed",
}
HEADER_FILL = PatternFill("solid", fgColor="00586D")
HEADER_FONT = Font(color="FFFFFF", bold=True)
THIN = Border(
    left=Side(style="thin", color="D7E5E2"),
    right=Side(style="thin", color="D7E5E2"),
    top=Side(style="thin", color="D7E5E2"),
    bottom=Side(style="thin", color="D7E5E2"),
)


def _norm(value) -> str:
    return re.sub(r"[\s_\-—:：/\\（）()【】\[\]]+", "", str(value or "")).casefold()


def _text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _number(value):
    if value in (None, "", "/", "-", "—"):
        return None
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    text = _text(value).replace(",", "").replace("，", "").replace("元", "")
    if not text or text in {"/", "-"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _excel_date(value) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float)) and value > 30000:
        return (datetime(1899, 12, 30) + timedelta(days=int(value))).date().isoformat()
    text = _text(value).replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y年%m月%d日"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    match = re.fullmatch(r"(20\d{2})-(\d{1,2})-(\d{1,2})", text)
    if match:
        return f"{match.group(1)}-{int(match.group(2)):02d}-{int(match.group(3)):02d}"
    return None


def _month_period(value, year: int | None = None) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m")
    if isinstance(value, date):
        return value.strftime("%Y-%m")
    text = _text(value)
    match = re.fullmatch(r"(20\d{2})[-/年.](\d{1,2})月?", text)
    if match:
        return f"{match.group(1)}-{int(match.group(2)):02d}"
    match = re.fullmatch(r"(\d{1,2})\s*月", text)
    if match and year:
        return f"{year}-{int(match.group(1)):02d}"
    match = re.fullmatch(r"(\d{1,2})-(\d{1,2})月?", text)
    if match and year:
        # 2-3月：取结束月
        return f"{year}-{int(match.group(2)):02d}"
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return text
    return None


def _status(value: str, default: str = "pending") -> str:
    text = _text(value)
    if not text:
        return default
    return STATUS_ALIASES.get(text, STATUS_ALIASES.get(_norm(text), text))


def _find_header_row(rows: list[list], required: list[str], scan_rows: int = 150) -> tuple[int, dict[str, int]] | None:
    required_norm = [_norm(item) for item in required]
    for index, values in enumerate(rows[:scan_rows]):
        mapping = {}
        for col, cell in enumerate(values):
            key = _norm(cell)
            if key and key not in mapping:
                mapping[key] = col
        if all(item in mapping for item in required_norm):
            # 保留整行表头映射，避免只带回必填列导致其余字段丢失
            return index, mapping
    return None


def _row_values(row: list, mapping: dict[str, int]) -> dict[str, object]:
    result = {}
    for key, col in mapping.items():
        result[key] = row[col] if col < len(row) else None
    return result


def _title_year(rows: list[list]) -> int | None:
    for row in rows[:5]:
        text = " ".join(_text(cell) for cell in row[:8])
        match = re.search(r"(20\d{2})", text)
        if match:
            return int(match.group(1))
    return None


def _parse_inspection(rows: list[list], year: int | None) -> list[dict]:
    detected = _find_header_row(rows, ["月份", "序号", "案件编码", "工作内容"])
    if not detected:
        return []
    header_index, mapping = detected
    year = year or _title_year(rows) or date.today().year
    records = []
    for row in rows[header_index + 1:]:
        lead = "".join(_text(cell) for cell in row[:4])
        if lead.startswith("表") or ("清单" in lead and "序号" in lead):
            break
        values = _row_values(row, mapping)
        code = _text(values.get(_norm("案件编码")))
        content = _text(values.get(_norm("工作内容")))
        if not code and not content:
            continue
        if _norm(content) in {_norm("合计"), _norm("小计")}:
            continue
        period = _month_period(values.get(_norm("月份")), year)
        if not period or not code:
            continue
        status = _status(_text(values.get(_norm("完成状态"))), "completed")
        recovered = _number(values.get(_norm("已追回金额"))) or 0
        pending = _number(values.get(_norm("待挽损金额"))) or 0
        data = {
            "month": period,
            "sequence": int(_number(values.get(_norm("序号"))) or 0) or None,
            "projectNature": _text(values.get(_norm("项目属性"))),
            "code": code,
            "workContent": content,
            "needRecovery": _text(values.get(_norm("是否需要挽损"))) or "否",
            "pendingRecovery": pending,
            "recoveryStatus": _text(values.get(_norm("是否已追回"))) or _text(values.get(_norm("追回状态"))) or "未追回",
            "recoveredAmount": recovered,
            "waivedAmount": _number(values.get(_norm("审批放弃金额"))) or 0,
            "caseType": _text(values.get(_norm("案件类型"))),
            "deliverable": _text(values.get(_norm("交付内容"))),
            "owner": _text(values.get(_norm("负责人员"))),
            "assistants": _text(values.get(_norm("协助人员"))),
            "acceptedDate": _excel_date(values.get(_norm("受理时间"))),
            "status": status,
            "involvedParty": _text(values.get(_norm("涉及商/员工"))),
            "caseNature": _text(values.get(_norm("案件属性"))),
            "notes": _text(values.get(_norm("备注"))),
        }
        records.append({
            "detailType": "inspection",
            "period": period,
            "businessCode": code or None,
            "title": content or code,
            "department": None,
            "owner": data["owner"] or None,
            "status": status,
            "occurredOn": data["acceptedDate"],
            "closedOn": None,
            "amount": recovered or pending,
            "data": data,
        })
    return records


def _parse_audit_recovery(rows: list[list], year: int | None) -> list[dict]:
    year = year or _title_year(rows) or date.today().year
    records = []
    current_period = None
    for row in rows:
        first = _text(row[0]) if row else ""
        period = _month_period(first, year)
        if period and len(row) > 1 and _norm(row[1]) in {_norm("项目"), _norm("项目名称")}:
            current_period = period
            continue
        if not current_period:
            continue
        project = _text(row[1] if len(row) > 1 else "")
        if not project or _norm(project) in {_norm("合计"), _norm("小计"), _norm("项目")}:
            continue
        amount = _number(row[2] if len(row) > 2 else None)
        if amount is None:
            continue
        recovery_type = _text(row[3] if len(row) > 3 else "") or "直接挽损"
        data = {
            "month": current_period,
            "projectName": project,
            "recoveryAmount": amount,
            "recoveryType": recovery_type,
            "notes": "",
            "code": f"SJMX-{current_period.replace('-', '')}-{len(records) + 1:03d}",
        }
        records.append({
            "detailType": "audit_recovery",
            "period": current_period,
            "businessCode": data["code"],
            "title": project,
            "department": None,
            "owner": None,
            "status": "completed",
            "occurredOn": None,
            "closedOn": None,
            "amount": amount,
            "data": data,
        })
    return records


def _parse_digital(rows: list[list], year: int | None) -> list[dict]:
    detected = _find_header_row(rows, ["项目名称", "项目类型", "交付内容", "负责人员"])
    if not detected:
        return []
    header_index, mapping = detected
    year = year or _title_year(rows) or date.today().year
    records = []
    for row in rows[header_index + 1:]:
        lead = "".join(_text(cell) for cell in row[:4])
        if lead.startswith("表") or ("清单" in lead and "序号" in lead):
            break
        values = _row_values(row, mapping)
        name = _text(values.get(_norm("项目名称")))
        deliverable = _text(values.get(_norm("交付内容")))
        if not name and not deliverable:
            continue
        if _norm(name) in {_norm("合计"), _norm("小计")}:
            continue
        planned = _excel_date(values.get(_norm("预计完成时间")))
        actual = _excel_date(values.get(_norm("实际完成时间")))
        period = None
        for candidate in (actual, planned):
            if candidate:
                period = candidate[:7]
                break
        period = period or f"{year}-01"
        amount = _number(values.get(_norm("挽损金额"))) or 0
        sequence = int(_number(values.get(_norm("序号"))) or 0) or None
        data = {
            "month": period,
            "sequence": sequence,
            "projectName": name,
            "projectType": _text(values.get(_norm("项目类型"))),
            "deliverable": deliverable,
            "owner": _text(values.get(_norm("负责人员"))),
            "assistants": _text(values.get(_norm("协助人员"))),
            "plannedDate": planned,
            "actualDate": actual,
            "clueCount": int(_number(values.get(_norm("线索输出数量"))) or 0),
            "recoveryAmount": amount,
            "notes": _text(values.get(_norm("说明"))) or _text(values.get(_norm("备注"))),
            "code": f"SZ{period[:4]}-{sequence:03d}" if sequence else None,
            "status": "completed" if actual else "processing",
        }
        records.append({
            "detailType": "digital",
            "period": period,
            "businessCode": data["code"],
            "title": name or deliverable,
            "department": None,
            "owner": data["owner"] or None,
            "status": data["status"],
            "occurredOn": planned,
            "closedOn": actual,
            "amount": amount,
            "data": data,
        })
    return records


def _parse_major_risk(rows: list[list], year: int | None = None) -> list[dict]:
    detected = _find_header_row(rows, ["风险事件标题", "风险影响类型", "事件相关一级部门"])
    if not detected:
        return []
    header_index, mapping = detected
    records = []
    for row in rows[header_index + 1:]:
        values = _row_values(row, mapping)
        title = _text(values.get(_norm("风险事件标题")))
        if not title:
            continue
        status = _status(_text(values.get(_norm("事件状态"))), "持续跟进")
        sequence = int(_number(values.get(_norm("序号"))) or 0) or None
        data = {
            "sequence": sequence,
            "eventTitle": title,
            "impactType": _text(values.get(_norm("风险影响类型"))),
            "department": _text(values.get(_norm("事件相关一级部门"))),
            "reportedDate": _excel_date(values.get(_norm("上报日期"))),
            "status": status,
            "closedDate": _excel_date(values.get(_norm("关闭日期"))),
            "notes": _text(values.get(_norm("备注"))),
            "code": f"FX-{sequence:03d}" if sequence else None,
        }
        records.append({
            "detailType": "major_risk",
            "period": None,
            "businessCode": data["code"],
            "title": title,
            "department": data["department"] or None,
            "owner": None,
            "status": status,
            "occurredOn": data["reportedDate"],
            "closedOn": data["closedDate"],
            "amount": None,
            "data": data,
        })
    return records


def _parse_policy(rows: list[list], year: int | None = None) -> list[dict]:
    detected = _find_header_row(rows, ["制度名称", "制度起草一级部门", "新增/修订"])
    if not detected:
        # 兼容表头写成“新增/修订/废止”
        for index, values in enumerate(rows[:20]):
            joined = " ".join(_text(cell) for cell in values)
            if "制度名称" in joined and "起草" in joined:
                mapping = {}
                for col, cell in enumerate(values):
                    key = _norm(cell)
                    if "制度名称" in _text(cell):
                        mapping[_norm("制度名称")] = col
                    elif "起草" in _text(cell):
                        mapping[_norm("制度起草一级部门")] = col
                    elif "新增" in _text(cell) or "修订" in _text(cell):
                        mapping[_norm("新增/修订")] = col
                    elif "审核" in _text(cell) or "结果" in _text(cell):
                        mapping[_norm("审核结果")] = col
                    elif "备注" in _text(cell):
                        mapping[_norm("备注")] = col
                    elif "序号" in _text(cell):
                        mapping[_norm("序号")] = col
                if _norm("制度名称") in mapping:
                    detected = (index, mapping)
                    break
    if not detected:
        return []
    header_index, mapping = detected
    records = []
    for row in rows[header_index + 1:]:
        values = _row_values(row, mapping)
        name = _text(values.get(_norm("制度名称")))
        if not name:
            continue
        status = _status(_text(values.get(_norm("审核结果"))), "审核中")
        sequence = int(_number(values.get(_norm("序号"))) or 0) or None
        data = {
            "sequence": sequence,
            "policyName": name,
            "department": _text(values.get(_norm("制度起草一级部门"))),
            "action": _text(values.get(_norm("新增/修订"))) or "修订",
            "status": status,
            "notes": _text(values.get(_norm("备注"))),
            "code": f"ZD-{sequence:03d}" if sequence else None,
        }
        records.append({
            "detailType": "policy",
            "period": None,
            "businessCode": data["code"],
            "title": name,
            "department": data["department"] or None,
            "owner": None,
            "status": status,
            "occurredOn": None,
            "closedOn": None,
            "amount": None,
            "data": data,
        })
    return records


def _parse_inspection_recovery(rows: list[list], year: int | None) -> list[dict]:
    # 表3：月度挽损清单（含事业部/处罚金额，与表2案件明细区分）
    detected = _find_header_row(rows, ["序号", "月份", "工作内容", "事业部"])
    if not detected:
        detected = _find_header_row(rows, ["月份", "工作内容", "处罚金额", "实际挽回损失金额"])
    if not detected:
        return []
    header_index, mapping = detected
    year = year or _title_year(rows) or date.today().year
    records = []
    for row in rows[header_index + 1:]:
        lead = "".join(_text(cell) for cell in row[:4])
        if lead.startswith("表") or ("清单" in lead and "序号" in lead):
            break
        values = _row_values(row, mapping)
        content = _text(values.get(_norm("工作内容")))
        if not content or _norm(content) in {_norm("合计"), _norm("小计")}:
            continue
        period = _month_period(values.get(_norm("月份")), year)
        if not period:
            continue
        status = _status(_text(values.get(_norm("完成状态"))), "completed")
        recovery_amount = _number(values.get(_norm("挽损金额"))) or 0
        penalty_amount = _number(values.get(_norm("处罚金额"))) or 0
        waived_amount = _number(values.get(_norm("审批放弃金额"))) or 0
        actual_amount = _number(values.get(_norm("实际挽回损失金额")))
        if actual_amount is None:
            actual_amount = recovery_amount or penalty_amount
        sequence = int(_number(values.get(_norm("序号"))) or 0) or None
        department = _text(values.get(_norm("事业部")))
        data = {
            "month": period,
            "sequence": sequence,
            "projectNature": _text(values.get(_norm("项目属性"))),
            "workContent": content,
            "department": department,
            "caseType": _text(values.get(_norm("案件类型"))).replace("\xa0", "").strip(),
            "deliverable": _text(values.get(_norm("交付内容"))),
            "owner": _text(values.get(_norm("负责人员"))),
            "assistants": _text(values.get(_norm("协助人员"))),
            "acceptedDate": _excel_date(values.get(_norm("受理时间"))),
            "status": status,
            "involvedParty": _text(values.get(_norm("涉及商/员工"))),
            "recoveryAmount": recovery_amount,
            "penaltyAmount": penalty_amount,
            "waivedAmount": waived_amount,
            "actualRecoveryAmount": actual_amount,
            "code": f"JCLS-{period.replace('-', '')}-{sequence:03d}" if sequence else None,
        }
        records.append({
            "detailType": "inspection_recovery",
            "period": period,
            "businessCode": data["code"],
            "title": content,
            "department": department or None,
            "owner": data["owner"] or None,
            "status": status,
            "occurredOn": data["acceptedDate"],
            "closedOn": None,
            "amount": actual_amount,
            "data": data,
        })
    return records


PARSERS = {
    "inspection": _parse_inspection,
    "inspection_recovery": _parse_inspection_recovery,
    "audit_recovery": _parse_audit_recovery,
    "digital": _parse_digital,
    "major_risk": _parse_major_risk,
    "policy": _parse_policy,
}


def parse_work_detail_workbook(content: bytes, detail_type: str | None = None, year: int | None = None) -> dict:
    if detail_type and detail_type not in DETAIL_MODULES:
        raise AppError("VALIDATION_ERROR", "不支持的工作明细类型", 422)
    try:
        workbook = load_workbook(io.BytesIO(content), data_only=True)
    except Exception as error:
        raise AppError("INVALID_EXCEL_FILE", "Excel 文件无法读取或已损坏", 422) from error

    targets = [detail_type] if detail_type else list(DETAIL_MODULES)
    records = []
    matched_sheets = []
    for code in targets:
        meta = DETAIL_MODULES[code]
        preferred = meta["sheet"]
        candidates = [preferred] if preferred in workbook.sheetnames else []
        candidates.extend([name for name in workbook.sheetnames if name not in candidates])
        found = []
        used_sheet = None
        for sheet_name in candidates:
            if _norm(sheet_name) in {_norm("填写说明"), _norm("台账汇总"), _norm("项目台账"), _norm("整改台账")}:
                continue
            rows = [[cell.value for cell in row] for row in workbook[sheet_name].iter_rows()]
            parsed = PARSERS[code](rows, year)
            if parsed:
                found = parsed
                used_sheet = sheet_name
                break
        if found:
            matched_sheets.append(used_sheet)
            records.extend(found)

    if not records:
        raise AppError(
            "IMPORT_TEMPLATE_NOT_RECOGNIZED",
            "未识别到工作明细。请上传含监察案件明细、监察挽损明细、审计月度挽损、数字化项目明细、重大风险或制度管理表头的台账。",
            422,
        )
    return {
        "sheets": matched_sheets,
        "totalCount": len(records),
        "records": records,
        "summary": {
            code: sum(1 for item in records if item["detailType"] == code)
            for code in DETAIL_MODULES
            if any(item["detailType"] == code for item in records)
        },
    }


def commit_work_details(records: list[dict], actor_id: str, replace_scope: bool = True) -> dict:
    created = 0
    updated = 0
    by_type: dict[str, list[str]] = {}
    for record in records:
        detail_type = record["detailType"]
        period = record.get("period")
        by_type.setdefault(detail_type, [])
        if period and period not in by_type[detail_type]:
            by_type[detail_type].append(period)

    if replace_scope:
        for detail_type, periods in by_type.items():
            statement = db.select(ManagementWorkDetail).where(
                ManagementWorkDetail.detail_type == detail_type,
                ManagementWorkDetail.deleted_at.is_(None),
            )
            if periods:
                statement = statement.where(ManagementWorkDetail.period.in_(periods))
            elif detail_type in {"major_risk", "policy"}:
                pass
            else:
                continue
            for item in db.session.scalars(statement).all():
                # 仅在同业务编码/标题匹配时覆盖；否则整批按期间替换同类型明细
                item.deleted_at = utcnow()
                item.updated_by = actor_id
                item.version += 1

    for record in records:
        item = ManagementWorkDetail(
            detail_type=record["detailType"],
            period=record.get("period"),
            business_code=record.get("businessCode"),
            title=record["title"],
            department=record.get("department"),
            owner=record.get("owner"),
            status=record.get("status") or "pending",
            occurred_on=date.fromisoformat(record["occurredOn"]) if record.get("occurredOn") else None,
            closed_on=date.fromisoformat(record["closedOn"]) if record.get("closedOn") else None,
            amount=Decimal(str(record["amount"])) if record.get("amount") is not None else None,
            data_json=record.get("data") or {},
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.session.add(item)
        created += 1
    db.session.flush()
    return {"created": created, "updated": updated, "total": created + updated, "byType": {
        code: sum(1 for item in records if item["detailType"] == code) for code in {item["detailType"] for item in records}
    }}


def build_work_detail_template(detail_type: str, year: int = 2026) -> tuple[io.BytesIO, str]:
    if detail_type not in DETAIL_MODULES:
        raise AppError("VALIDATION_ERROR", "不支持的工作明细类型", 422)
    meta = DETAIL_MODULES[detail_type]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = meta["sheet"][:31]
    sheet["A1"] = f"{year}年{meta['label']}导入模板"
    sheet["A1"].font = Font(bold=True, size=14, color="00586D")
    for col, header in enumerate(meta["headers"], start=1):
        cell = sheet.cell(3, col, header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")
        cell.border = THIN
        sheet.column_dimensions[cell.column_letter].width = 14 if col < 5 else 16
    if detail_type == "inspection":
        sample = ["10月", 1, "案件调查", "JC2026XXXX", "示例案件名称", "是", 10000, "未追回", 0, 0, "非案件", "监察报告", "负责人", "协助人", f"{year}-10-01", "完成调查", "涉及对象", "", "合作商违规"]
        for col, value in enumerate(sample, start=1):
            sheet.cell(4, col, value)
    elif detail_type == "inspection_recovery":
        sheet.title = "监察挽损明细"
        sample = [1, "10月", "案件调查", "示例挽损案件", "产品中心", "非案件", "监察报告", "负责人", "协助人", f"{year}-10-01", "完成", "加工厂", 0, 10000, 0, 10000]
        for col, value in enumerate(sample, start=1):
            sheet.cell(4, col, value)
    elif detail_type == "audit_recovery":
        for col in range(1, 5):
            sheet.cell(3, col).value = None
            sheet.cell(3, col).fill = PatternFill()
            sheet.cell(3, col).font = Font()
        sheet["A3"] = "10月"
        sheet["B3"] = "项目"
        sheet["C3"] = "挽损"
        sheet["D3"] = "备注"
        for cell in (sheet["A3"], sheet["B3"], sheet["C3"], sheet["D3"]):
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        sheet.append([None, "示例审计项目", 10000, "直接挽损"])
    elif detail_type == "digital":
        sheet.append([1, "示例项目", "审监报表", "示例交付内容", "负责人", "协助人", f"{year}-10-01", f"{year}-10-01", 0, 0, ""])
    elif detail_type == "major_risk":
        sheet.append([1, "示例风险事件", "经营类", "示例部门", f"{year}-01-01", "持续跟进", "", ""])
    elif detail_type == "policy":
        sheet.append([1, "示例制度", "示例部门", "修订", "已发布", "ZD-001"])

    guide = workbook.create_sheet("填写说明", 0)
    guide["A1"] = f"{meta['label']}填写说明"
    guide.append(["1", "请保留表头，按示例行格式填写后上传。"])
    guide.append(["2", "也可直接上传现用《审计监察部管理台账》整本工作簿，系统会按当前明细类型识别对应工作表。"])
    guide.append(["3", "月份可写 10月 / 2026-10；Excel 日期序列号可自动识别。"])
    guide.column_dimensions["A"].width = 6
    guide.column_dimensions["B"].width = 90

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, f"{year}{meta['label']}导入模板.xlsx"


def export_work_details(detail_type: str, items: list[ManagementWorkDetail], year: int | None = None) -> tuple[io.BytesIO, str]:
    if detail_type not in DETAIL_MODULES:
        raise AppError("VALIDATION_ERROR", "不支持的工作明细类型", 422)
    meta = DETAIL_MODULES[detail_type]
    year = year or date.today().year
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = meta["sheet"][:31]
    sheet["A1"] = f"{year}年{meta['label']}"
    sheet["A1"].font = Font(bold=True, size=14, color="00586D")

    if detail_type == "audit_recovery":
        row_index = 3
        grouped: dict[str, list[ManagementWorkDetail]] = {}
        for item in items:
            grouped.setdefault(item.period or "未分组", []).append(item)
        for period, rows in grouped.items():
            label = f"{int(period[5:])}月" if period and re.fullmatch(r"\d{4}-\d{2}", period) else period
            sheet.cell(row_index, 1, label)
            sheet.cell(row_index, 2, "项目")
            sheet.cell(row_index, 3, "挽损")
            sheet.cell(row_index, 4, "备注")
            for cell in sheet[row_index]:
                if cell.value:
                    cell.fill = HEADER_FILL
                    cell.font = HEADER_FONT
            row_index += 1
            total = 0.0
            for item in rows:
                data = item.data_json or {}
                amount = float(data.get("recoveryAmount") if data.get("recoveryAmount") is not None else item.amount or 0)
                total += amount
                sheet.cell(row_index, 2, data.get("projectName") or item.title)
                sheet.cell(row_index, 3, amount)
                sheet.cell(row_index, 4, data.get("recoveryType") or "")
                row_index += 1
            sheet.cell(row_index, 2, "合计")
            sheet.cell(row_index, 3, total)
            row_index += 2
    else:
        for col, header in enumerate(meta["headers"], start=1):
            cell = sheet.cell(3, col, header)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.border = THIN
        row_index = 4
        for item in items:
            data = item.data_json or {}
            if detail_type == "inspection":
                values = [
                    f"{int(str(item.period)[5:])}月" if item.period else data.get("month"),
                    data.get("sequence"), data.get("projectNature"), data.get("code") or item.business_code,
                    data.get("workContent") or item.title, data.get("needRecovery"), data.get("pendingRecovery"),
                    data.get("recoveryStatus"), data.get("recoveredAmount"), data.get("waivedAmount"),
                    data.get("caseType"), data.get("deliverable"), data.get("owner") or item.owner,
                    data.get("assistants"), data.get("acceptedDate") or (item.occurred_on.isoformat() if item.occurred_on else None),
                    _export_status(item.status), data.get("involvedParty"), data.get("notes"), data.get("caseNature"),
                ]
            elif detail_type == "inspection_recovery":
                values = [
                    data.get("sequence"),
                    f"{int(str(item.period)[5:])}月" if item.period else data.get("month"),
                    data.get("projectNature"), data.get("workContent") or item.title,
                    data.get("department") or item.department, data.get("caseType"), data.get("deliverable"),
                    data.get("owner") or item.owner, data.get("assistants"),
                    data.get("acceptedDate") or (item.occurred_on.isoformat() if item.occurred_on else None),
                    _export_status(item.status), data.get("involvedParty"),
                    data.get("recoveryAmount"), data.get("penaltyAmount"), data.get("waivedAmount"),
                    data.get("actualRecoveryAmount") if data.get("actualRecoveryAmount") is not None else item.amount,
                ]
            elif detail_type == "digital":
                values = [
                    data.get("sequence"), data.get("projectName") or item.title, data.get("projectType"),
                    data.get("deliverable"), data.get("owner") or item.owner, data.get("assistants"),
                    data.get("plannedDate"), data.get("actualDate"), data.get("clueCount"),
                    data.get("recoveryAmount") if data.get("recoveryAmount") is not None else item.amount,
                    data.get("notes"),
                ]
            elif detail_type == "major_risk":
                values = [
                    data.get("sequence"), data.get("eventTitle") or item.title, data.get("impactType"),
                    data.get("department") or item.department, data.get("reportedDate"),
                    item.status, data.get("closedDate"), data.get("notes"),
                ]
            else:
                values = [
                    data.get("sequence"), data.get("policyName") or item.title,
                    data.get("department") or item.department, data.get("action"),
                    item.status, data.get("notes"),
                ]
            for col, value in enumerate(values, start=1):
                sheet.cell(row_index, col, value)
            row_index += 1

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, f"{year}{meta['label']}.xlsx"


def _export_status(status: str) -> str:
    return {
        "pending": "待处理",
        "processing": "调查中",
        "completed": "完成调查",
        "closed": "已关闭",
    }.get(status, status)
