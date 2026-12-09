from __future__ import annotations

import io
import re
from datetime import date

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.common.errors import AppError


HEADERS = ["序号", "模块", "咨询一级部门", "咨询月份", "咨询人", "咨询内容", "咨询类型", "处理状态", "备注"]
HEADER_FILL = PatternFill("solid", fgColor="00586D")
HEADER_FONT = Font(color="FFFFFF", bold=True)
THIN = Border(
    left=Side(style="thin", color="D7E5E2"),
    right=Side(style="thin", color="D7E5E2"),
    top=Side(style="thin", color="D7E5E2"),
    bottom=Side(style="thin", color="D7E5E2"),
)

STATUS_ALIASES = {
    "": "pending", "待处理": "pending", "跟进中": "processing", "处理中": "processing", "进行中": "processing",
    "待补充": "supplement", "已完结": "completed", "完成": "completed", "完结": "completed",
    "已废止": "void", "废止": "void",
    "pending": "pending", "processing": "processing", "supplement": "supplement",
    "completed": "completed", "void": "void",
}

CATEGORY_ALIASES = {
    "日常日常问路型": "日常问路型",
    "日常问路": "日常问路型",
    "专业指导": "专业指导型",
    "需求介入": "需求介入型",
    "其他": "其他类型",
}


def _norm(value) -> str:
    return re.sub(r"[\s_\-—:：/\\（）()]+", "", str(value or "")).casefold()


def _text(value) -> str:
    return str(value or "").strip()


def _sheet_month(name: str) -> int | None:
    match = re.fullmatch(r"(\d{1,2})\s*月?", _text(name))
    if match and 1 <= int(match.group(1)) <= 12:
        return int(match.group(1))
    return None


def _period_value(value, year: int, fallback_month: int | None = None) -> str | None:
    if value in (None, ""):
        return f"{year}-{fallback_month:02d}" if fallback_month else None
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m")
    text = _text(value)
    match = re.fullmatch(r"(20\d{2})[-/年.](\d{1,2})月?", text)
    if match:
        return f"{match.group(1)}-{int(match.group(2)):02d}"
    match = re.fullmatch(r"(\d{1,2})\s*月", text)
    if match:
        return f"{year}-{int(match.group(1)):02d}"
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return text
    return f"{year}-{fallback_month:02d}" if fallback_month else None


def _find_header(rows: list[list]) -> tuple[int, dict[str, int]] | None:
    required = {_norm(item) for item in ("模块", "咨询一级部门", "咨询人", "咨询内容")}
    for index, values in enumerate(rows[:12]):
        mapping = {}
        for col, cell in enumerate(values):
            key = _norm(cell)
            if key and key not in mapping:
                mapping[key] = col
        if required.issubset(mapping):
            return index, mapping
    return None


def build_consultation_monthly_template(year: int = 2026) -> tuple[io.BytesIO, str]:
    workbook = Workbook()
    default = workbook.active
    workbook.remove(default)

    guide = workbook.create_sheet("填写说明", 0)
    guide["A1"] = f"{year}年咨询类工作登记表导入说明"
    guide["A1"].font = Font(bold=True, size=14, color="00586D")
    guide.append(["1", "本模板按你们现用登记表结构，拆成 1月-12月 共 12 个工作表。"])
    guide.append(["2", "表头请保持：序号、模块、咨询一级部门、咨询月份、咨询人、咨询内容、咨询类型、处理状态、备注。"])
    guide.append(["3", "咨询月份可写 10月 或 2026-10；不填时默认取工作表月份。"])
    guide.append(["4", "处理状态支持：待处理 / 跟进中 / 进行中 / 完成 / 完结 / 已完结 / 已废止。"])
    guide.append(["5", "也可直接上传现用《咨询类工作登记表》整本工作簿，系统会识别全部月份工作表。"])
    guide.column_dimensions["A"].width = 6
    guide.column_dimensions["B"].width = 92

    for month in range(1, 13):
        sheet = workbook.create_sheet(f"{month}月")
        sheet.merge_cells("A1:I1")
        sheet["A1"] = f"{year}年{month}月咨询类工作登记表"
        sheet["A1"].font = Font(bold=True, size=14, color="00586D")
        for col, header in enumerate(HEADERS, start=1):
            cell = sheet.cell(2, col, header)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN
            sheet.column_dimensions[cell.column_letter].width = 12 if col < 6 else 18
        sheet.column_dimensions["F"].width = 42
        sheet.column_dimensions["I"].width = 28
        if month == 10:
            sample = [1, "监察", "产品中心", f"{year}-10", "示例咨询人", "示例咨询内容", "日常问路型", "完结", ""]
            for col, value in enumerate(sample, start=1):
                sheet.cell(3, col, value)

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, f"{year}年咨询类工作登记表导入模板.xlsx"


def parse_consultation_monthly_workbook(content: bytes, context: dict | None = None) -> dict:
    try:
        workbook = load_workbook(io.BytesIO(content), data_only=True)
    except Exception as error:
        raise AppError("INVALID_EXCEL_FILE", "Excel 文件无法读取或已损坏", 422) from error

    year = date.today().year
    if context and context.get("year") not in (None, ""):
        year = int(context["year"])
    elif context and context.get("period"):
        year = int(str(context["period"])[:4])

    records = []
    used_sheets = []
    warnings = []
    row_number = 0

    for sheet_name in workbook.sheetnames:
        if _norm(sheet_name) in {_norm("填写说明"), _norm("说明")}:
            continue
        sheet_month = _sheet_month(sheet_name)
        rows = [[cell.value for cell in row] for row in workbook[sheet_name].iter_rows()]
        detected = _find_header(rows)
        if not detected:
            continue
        header_index, mapping = detected
        title = " ".join(_text(cell) for cell in (rows[0] if rows else []))
        title_year = re.search(r"(20\d{2})", title)
        local_year = int(title_year.group(1)) if title_year else year
        sheet_count = 0
        for raw in rows[header_index + 1:]:
            if not any(cell not in (None, "") for cell in raw):
                continue
            def get(label: str):
                col = mapping.get(_norm(label))
                return raw[col] if col is not None and col < len(raw) else None

            module = _text(get("模块"))
            department = _text(get("咨询一级部门")) or _text(get("咨询部门"))
            requester = _text(get("咨询人"))
            content = _text(get("咨询内容"))
            if not any([module, department, requester, content]):
                continue
            if not content:
                warnings.append(f"{sheet_name} 存在缺少咨询内容的行，已跳过")
                continue
            period = _period_value(get("咨询月份") or get("归属月份") or get("月份"), local_year, sheet_month)
            if not period:
                warnings.append(f"{sheet_name} 无法识别咨询月份，已跳过一行")
                continue
            raw_status = _text(get("处理状态"))
            if raw_status not in STATUS_ALIASES:
                warnings.append(f"{sheet_name} 状态“{raw_status or '空'}”无法识别，已按待处理处理")
                status = "pending"
            else:
                status = STATUS_ALIASES[raw_status]
            category = _text(get("咨询类型"))
            category = CATEGORY_ALIASES.get(category, category) or "其他类型"
            row_number += 1
            sheet_count += 1
            sequence = get("序号")
            code = _text(get("登记编号")) or None
            source = {
                "序号": sequence, "模块": module, "咨询一级部门": department, "咨询月份": period,
                "咨询人": requester, "咨询内容": content, "咨询类型": category,
                "处理状态": raw_status or status, "备注": _text(get("备注")),
            }
            normalized = {
                "code": code,
                "period": period,
                "module": module or "监察",
                "department": department or "未填写",
                "requester": requester or "未填写",
                "content": content,
                "category": category,
                "status": status,
                "handler": _text(get("经办人")) or None,
                "handlingOpinion": _text(get("处理意见")) or None,
                "result": _text(get("答复结论")) or None,
                "notes": _text(get("备注")) or None,
                "sequence": int(sequence) if str(sequence or "").isdigit() else sheet_count,
            }
            records.append((row_number, source, normalized))
        if sheet_count:
            used_sheets.append(sheet_name)

    if not records:
        raise AppError(
            "IMPORT_TEMPLATE_NOT_RECOGNIZED",
            "未识别到咨询类工作登记明细。请使用 1月-12月 分表模板，或上传含“模块/咨询一级部门/咨询人/咨询内容”表头的登记表。",
            422,
            warnings[:20],
        )

    return {
        "sheetName": "、".join(used_sheets) or "咨询登记",
        "headerRow": 2,
        "mapping": {field: field for field in HEADERS},
        "warnings": warnings[:30],
        "rows": records,
        "format": "consultation-monthly-workbook",
    }
