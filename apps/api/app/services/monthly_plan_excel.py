from __future__ import annotations

import io
import re
from datetime import date, datetime, timedelta

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.common.errors import AppError


HEADERS = ["序号", "模块", "一级项目", "二级计划", "交付标准", "担责人", "协助人", "开始时间", "结束时间", "状态", "备注", "需要的支持"]
HEADER_FILL = PatternFill("solid", fgColor="00586D")
HEADER_FONT = Font(color="FFFFFF", bold=True)
THIN = Border(
    left=Side(style="thin", color="D7E5E2"),
    right=Side(style="thin", color="D7E5E2"),
    top=Side(style="thin", color="D7E5E2"),
    bottom=Side(style="thin", color="D7E5E2"),
)

STATUS_ALIASES = {
    "": "pending", "未开始": "pending", "待启动": "pending",
    "进行中": "active", "推进中": "active",
    "存在风险": "risk", "有风险": "risk",
    "已完成": "completed", "完成": "completed",
    "未完成": "overdue", "已延期": "overdue", "逾期": "overdue", "延期": "overdue",
    "已取消": "cancelled", "取消": "cancelled",
    "pending": "pending", "active": "active", "risk": "risk",
    "completed": "completed", "overdue": "overdue", "cancelled": "cancelled",
}


def _norm(value) -> str:
    return re.sub(r"[\s_\-—:：/\\（）()]+", "", str(value or "")).casefold()


def _text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _excel_date(value) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float)) and value > 30000:
        return (datetime(1899, 12, 30) + timedelta(days=int(value))).date().isoformat()
    text = _text(value).replace("/", "-").replace(".", "-").replace("年", "-").replace("月", "-").replace("日", "")
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    match = re.fullmatch(r"(20\d{2})-(\d{1,2})-(\d{1,2})", text.strip("-"))
    if match:
        return f"{match.group(1)}-{int(match.group(2)):02d}-{int(match.group(3)):02d}"
    return None


def _period_from_sheet(name: str, title: str = "") -> str | None:
    for text in (name, title):
        match = re.search(r"(20\d{2})\s*年\s*(\d{1,2})\s*月", _text(text))
        if match:
            return f"{match.group(1)}-{int(match.group(2)):02d}"
        match = re.fullmatch(r"(20\d{2})-(\d{1,2})", _text(text))
        if match:
            return f"{match.group(1)}-{int(match.group(2)):02d}"
    return None


def _find_header(rows: list[list]) -> tuple[int, dict[str, int]] | None:
    required = {_norm(item) for item in ("模块", "一级项目", "二级计划", "担责人")}
    soft_required = {_norm(item) for item in ("模块", "一级项目", "交付标准", "担责人")}
    for index, values in enumerate(rows[:15]):
        mapping = {}
        for col, cell in enumerate(values):
            key = _norm(cell)
            if key and key not in mapping:
                mapping[key] = col
        if required.issubset(mapping) or soft_required.issubset(mapping):
            return index, mapping
    return None


def build_monthly_plan_template(year: int = 2026, period: str | None = None) -> tuple[io.BytesIO, str]:
    month = int(str(period)[5:7]) if period and re.fullmatch(r"\d{4}-\d{2}", str(period)) else date.today().month
    workbook = Workbook()
    default = workbook.active
    workbook.remove(default)

    guide = workbook.create_sheet("填写说明", 0)
    guide["A1"] = f"{year}年重点工作计划导入说明"
    guide["A1"].font = Font(bold=True, size=14, color="00586D")
    guide.append(["1", "模板结构与现用《审计监察部YYYY年M月重点工作计划》一致。"])
    guide.append(["2", "表头：序号、模块、一级项目、二级计划、交付标准、担责人、协助人、开始时间、结束时间、状态、备注、需要的支持。"])
    guide.append(["3", "同一模块/一级项目可只在首行填写，后续空行自动继承。"])
    guide.append(["4", "状态支持：未开始 / 进行中 / 完成 / 未完成 / 存在风险 / 延期。"])
    guide.append(["5", "也可直接上传现用多月份工作簿，系统会按工作表名称识别归属月份。"])
    guide.column_dimensions["A"].width = 6
    guide.column_dimensions["B"].width = 92

    for current in range(1, 13):
        sheet_name = f"{year}年{current}月重点工作计划"
        sheet = workbook.create_sheet(sheet_name[:31])
        sheet.merge_cells("A1:I1")
        sheet["A1"] = f"审计监察部{year}年{current}月重点工作计划"
        sheet["A1"].font = Font(bold=True, size=14, color="00586D")
        sheet["J1"] = "双周执行滚动评价"
        sheet["J1"].font = Font(color="00586D")
        for col, header in enumerate(HEADERS, start=1):
            cell = sheet.cell(2, col, header)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN
            sheet.column_dimensions[cell.column_letter].width = 12 if col not in {3, 4, 5, 11, 12} else 18
        sheet.column_dimensions["D"].width = 28
        sheet.column_dimensions["E"].width = 24
        if current == month:
            sample = [
                1, "数字化", "经销商监管", "经销商模型", "经销商监管报表优化", "阿元", "老凯",
                f"{year}-{current:02d}-01", f"{year}-{current:02d}-28", "进行中", "", "",
            ]
            for col, value in enumerate(sample, start=1):
                sheet.cell(3, col, value)

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, f"{year}年重点工作计划导入模板.xlsx"


def parse_monthly_plan_workbook(content: bytes, context: dict | None = None) -> dict:
    try:
        workbook = load_workbook(io.BytesIO(content), data_only=True)
    except Exception as error:
        raise AppError("INVALID_EXCEL_FILE", "Excel 文件无法读取或已损坏", 422) from error

    records = []
    used_sheets = []
    warnings = []
    row_number = 0
    for sheet_name in workbook.sheetnames:
        if _norm(sheet_name) in {_norm("填写说明"), _norm("说明")}:
            continue
        rows = [[cell.value for cell in row] for row in workbook[sheet_name].iter_rows()]
        detected = _find_header(rows)
        if not detected:
            continue
        header_index, mapping = detected
        title = " ".join(_text(cell) for cell in (rows[0] if rows else [])[:8])
        period = _period_from_sheet(sheet_name, title)
        if not period:
            warnings.append(f"工作表“{sheet_name}”无法识别月份，已跳过")
            continue
        carry_module = ""
        carry_primary = ""
        sheet_count = 0
        for raw in rows[header_index + 1:]:
            if not any(cell not in (None, "") for cell in raw):
                continue

            def get(label: str):
                col = mapping.get(_norm(label))
                return raw[col] if col is not None and col < len(raw) else None

            module = _text(get("模块")) or carry_module
            primary = _text(get("一级项目")) or carry_primary
            secondary = _text(get("二级计划"))
            deliverable = _text(get("交付标准"))
            owner = _text(get("担责人"))
            if module:
                carry_module = module
            if primary:
                carry_primary = primary
            if not any([secondary, deliverable, owner]):
                continue
            if not secondary and deliverable:
                secondary = deliverable
            if not secondary:
                warnings.append(f"{sheet_name} 存在缺少二级计划的行，已跳过")
                continue
            if not owner:
                warnings.append(f"{sheet_name}「{secondary[:20]}」缺少担责人，已跳过")
                continue
            raw_status = _text(get("状态"))
            if raw_status not in STATUS_ALIASES:
                warnings.append(f"{sheet_name} 状态“{raw_status or '空'}”无法识别，已按未开始处理")
                status = "pending"
            else:
                status = STATUS_ALIASES[raw_status]
            progress_raw = get("完成比例") if mapping.get(_norm("完成比例")) is not None else get("进度")
            try:
                progress = int(float(progress_raw)) if progress_raw not in (None, "") else (100 if status == "completed" else (40 if status == "active" else 0))
            except (TypeError, ValueError):
                progress = 100 if status == "completed" else (40 if status == "active" else 0)
            progress = max(0, min(100, progress))
            start_date = _excel_date(get("开始时间"))
            end_date = _excel_date(get("结束时间")) or _excel_date(get("计划节点"))
            sequence = get("序号")
            row_number += 1
            sheet_count += 1
            source = {
                "序号": sequence, "模块": module or "其他", "一级项目": primary or "未命名项目",
                "二级计划": secondary, "交付标准": deliverable, "担责人": owner,
                "协助人": _text(get("协助人")), "开始时间": start_date, "结束时间": end_date,
                "状态": raw_status or status, "备注": _text(get("备注")),
                "需要的支持": _text(get("需要的支持")) or _text(get("支持需求")),
                "归属月份": period,
            }
            normalized = {
                "code": None,
                "period": period,
                "sequence": int(sequence) if str(sequence or "").isdigit() else sheet_count,
                "module": module or "其他",
                "primaryProject": primary or "未命名项目",
                "secondaryPlan": secondary,
                "deliverable": deliverable or secondary,
                "owner": owner,
                "collaborators": _text(get("协助人")) or None,
                "startDate": start_date,
                "endDate": end_date,
                "status": status,
                "progress": progress,
                "notes": _text(get("备注")) or None,
                "supportNeeded": _text(get("需要的支持")) or _text(get("支持需求")) or None,
            }
            records.append((row_number, source, normalized))
        if sheet_count:
            used_sheets.append(sheet_name)

    if not records:
        raise AppError(
            "IMPORT_TEMPLATE_NOT_RECOGNIZED",
            "未识别到月度重点工作计划。请使用含“模块/一级项目/二级计划/担责人”表头的计划表，工作表名建议为“2026年11月重点工作计划”。",
            422,
            warnings[:20],
        )

    return {
        "sheetName": "、".join(used_sheets) or "重点工作计划",
        "headerRow": 2,
        "mapping": {field: field for field in HEADERS},
        "warnings": warnings[:30],
        "rows": records,
        "format": "monthly-priority-workbook",
    }
