from __future__ import annotations

import io
import re
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.common.errors import AppError


MONTH_HEADERS = [f"{month}月" for month in range(1, 13)]
MATRIX_HEADERS = ["模块", "指标名称", "年度目标", "单位", "统计方式", "维度", *MONTH_HEADERS]

DEFAULT_METRICS = [
    {
        "module": "监察", "name": "案件调查完成数", "annualTarget": 80, "unit": "起", "aggregation": "累计",
        "plan": [3, 2, 3, 8, 8, 8, 8, 8, 8, 8, 8, 8],
        "actual": [4, 3, 5, 6, 8, 9, 6, 8, 7, 6, None, None],
    },
    {
        "module": "监察", "name": "直接挽损金额", "annualTarget": 3000000, "unit": "元", "aggregation": "累计",
        "plan": [250000] * 12,
        "actual": [123060.29, 99500, 98606.44, 270700, 158939, 184932, 80379.43, 258569.638, 595849.188, 617131.82, None, None],
    },
    {
        "module": "监察", "name": "降本挽损金额", "annualTarget": 500000, "unit": "元", "aggregation": "累计",
        "plan": [41666.67] * 12,
        "actual": [0, 0, 0, 270000, 0, 488960.76, 0, 0, 0, 0, None, None],
    },
    {
        "module": "审计", "name": "一级事业部审计覆盖率", "annualTarget": 100, "unit": "%", "aggregation": "期末值",
        "plan": [20, 30, 40, 50, 60, 70, 80, 84.6, 90, 95, 100, 100],
        "actual": [25, 58, 58, 58, 69, 76.9, 76.9, 84.6, 85, 85, None, None],
    },
    {
        "module": "审计", "name": "关键业务风险关闭率", "annualTarget": 85, "unit": "%", "aggregation": "期末值",
        "plan": [85] * 12,
        "actual": [85, 95, 95, 96.9, 95, 95, 85.7, 84.9, 86, 86, None, None],
    },
    {
        "module": "审计", "name": "审计挽损金额", "annualTarget": 3500000, "unit": "元", "aggregation": "累计",
        "plan": [291666.67] * 12,
        "actual": [398476.27, 0, 50000, 0, 1000000, 452585, 394923.88, 144202.21, 218057.71, 408686.63, None, None],
    },
    {
        "module": "数字化", "name": "数字化项目交付数", "annualTarget": 24, "unit": "项", "aggregation": "累计",
        "plan": [2] * 12,
        "actual": [2, 2, 2, 2, 2, 2, 2, 2, 2, 2, None, None],
    },
]

SUPERVISION_ALIASES = {
    "目标数": ("案件调查完成数", "plan", 80, "起", "累计"),
    "实际数": ("案件调查完成数", "actual", 80, "起", "累计"),
    "挽损金额": ("直接挽损金额", "actual", 3000000, "元", "累计"),
    "直接挽损金额": ("直接挽损金额", "actual", 3000000, "元", "累计"),
    "降本金额": ("降本挽损金额", "actual", 500000, "元", "累计"),
    "降本挽损金额": ("降本挽损金额", "actual", 500000, "元", "累计"),
}

SKIP_SUPERVISION_LABELS = {"案件类", "非案件类"}

HEADER_FILL = PatternFill("solid", fgColor="00586D")
HEADER_FONT = Font(color="FFFFFF", bold=True)
PLAN_FILL = PatternFill("solid", fgColor="EFF3F3")
ACTUAL_FILL = PatternFill("solid", fgColor="E8F8F4")
THIN = Border(
    left=Side(style="thin", color="D7E5E2"),
    right=Side(style="thin", color="D7E5E2"),
    top=Side(style="thin", color="D7E5E2"),
    bottom=Side(style="thin", color="D7E5E2"),
)


def _norm(value) -> str:
    return re.sub(r"[\s_\-—:：/\\（）()]+", "", str(value or "")).casefold()


def _cell_text(value) -> str:
    return str(value or "").strip()


def _to_number(value):
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "").replace("，", "").replace("%", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _month_index_map(headers: list) -> dict[int, int]:
    mapping = {}
    for index, header in enumerate(headers):
        text = _cell_text(header)
        match = re.fullmatch(r"(\d{1,2})\s*月?", text)
        if match and 1 <= int(match.group(1)) <= 12:
            mapping[int(match.group(1))] = index
            continue
        match = re.fullmatch(r"m(0?[1-9]|1[0-2])", _norm(text))
        if match:
            mapping[int(match.group(1))] = index
    return mapping


def _detect_header_row(rows: list[list]) -> tuple[int, list] | None:
    for index, values in enumerate(rows[:12]):
        month_map = _month_index_map(values)
        if len(month_map) >= 6:
            return index, [ _cell_text(item) for item in values ]
    return None


def _parse_goal_label(text: str, module: str) -> tuple[str, float | None, str, str]:
    raw = _cell_text(text)
    compact = re.sub(r"\s+", "", raw)
    money = re.search(r"(.+?)(\d+(?:\.\d+)?)\s*[wW万]", compact)
    if money:
        name = re.sub(r"[（(].*$", "", money.group(1)).strip("：:") or "挽损金额"
        if module == "审计" and "挽损" in name:
            name = "审计挽损金额"
        elif module == "监察" and "挽损" in name and "降本" not in name:
            name = "直接挽损金额"
        return name, float(money.group(2)) * 10000, "元", "累计"
    percent = re.search(r"(.+?)(\d+(?:\.\d+)?)\s*%", compact)
    if percent:
        name = percent.group(1).strip("：:")
        if "项目完成" in name or "项目交付" in name:
            return "数字化项目交付数", 24, "项", "累计"
        return name, float(percent.group(2)), "%", "期末值"
    number = re.search(r"(.+?)(\d+(?:\.\d+)?)$", compact)
    if number:
        return number.group(1).strip("：:"), float(number.group(2)), "项", "累计"
    if "项目完成" in raw or "项目交付" in raw:
        return "数字化项目交付数", 24, "项", "累计"
    return raw, None, "项", "累计"


def _dimension_kind(value) -> str | None:
    text = _norm(value)
    if not text:
        return None
    if any(token in text for token in ("计划", "目标数", "plan")):
        return "plan"
    if any(token in text for token in ("实际", "actual")):
        return "actual"
    return None


def _read_sheet_matrix(rows: list[list], default_module: str | None = None, year: int | None = None):
    detected = _detect_header_row(rows)
    if not detected:
        return [], ["未识别到含 1-12 月的表头"]
    header_index, headers = detected
    month_map = _month_index_map(headers)
    normalized_headers = [_norm(item) for item in headers]

    def find_col(*aliases: str) -> int | None:
        alias_set = {_norm(alias) for alias in aliases}
        for index, header in enumerate(normalized_headers):
            if header in alias_set:
                return index
        return None

    module_col = find_col("模块", "业务模块", "条线")
    name_col = find_col("指标名称", "指标", "目标对齐", "案件达成", "目标")
    target_col = find_col("年度目标", "目标值")
    unit_col = find_col("单位", "计量单位")
    aggregation_col = find_col("统计方式", "聚合方式", "汇总方式")
    dimension_col = find_col("维度", "计划实际", "类型")
    sequence_col = find_col("序号")

    if name_col is None and sequence_col is not None:
        # 监察旧表：序号后一列通常是指标/口径名称
        name_col = sequence_col + 1 if sequence_col + 1 < len(headers) else None
    if name_col is None:
        return [], ["缺少指标名称 / 目标对齐 / 案件达成列"]

    metrics: dict[tuple[str, str], dict] = {}
    warnings = []
    carry_module = default_module or ""
    carry_name = ""
    carry_target = None
    carry_unit = "项"
    carry_aggregation = "累计"

    for row_number, values in enumerate(rows[header_index + 1 :], start=header_index + 2):
        if not any(item not in (None, "") for item in values):
            continue
        module = _cell_text(values[module_col]) if module_col is not None and module_col < len(values) else ""
        label = _cell_text(values[name_col]) if name_col < len(values) else ""
        dimension_raw = _cell_text(values[dimension_col]) if dimension_col is not None and dimension_col < len(values) else ""
        kind = _dimension_kind(dimension_raw) if dimension_raw else None

        if module:
            carry_module = module
        module = carry_module or default_module or ""
        if not module:
            warnings.append(f"第 {row_number} 行缺少模块，已跳过")
            continue

        # 监察旧表：名称列本身就是 目标数/实际数/挽损金额...
        supervision = None
        for alias, meta in SUPERVISION_ALIASES.items():
            if alias in label.replace(" ", ""):
                supervision = meta
                break
        if any(skip in label for skip in SKIP_SUPERVISION_LABELS):
            warnings.append(f"第 {row_number} 行“{label}”为明细拆分口径，系统暂不入库")
            continue

        if supervision:
            name, kind, annual_target, unit, aggregation = supervision
            if "300" in label or "300W" in label.upper() or "300万" in label:
                annual_target = 3000000
            if "50" in label and "降本" in label:
                annual_target = 500000
        else:
            if label:
                parsed_name, parsed_target, parsed_unit, parsed_agg = _parse_goal_label(label, module)
                carry_name = parsed_name
                if parsed_target is not None:
                    carry_target = parsed_target
                    carry_unit = parsed_unit
                    carry_aggregation = parsed_agg
            name = carry_name
            if not name:
                warnings.append(f"第 {row_number} 行缺少指标名称，已跳过")
                continue
            if kind is None:
                # 无维度列时，若本行像计划/实际标签则用标签；否则无法判定
                kind = _dimension_kind(label)
            if kind is None:
                warnings.append(f"第 {row_number} 行缺少计划/实际维度，已跳过")
                continue
            annual_target = carry_target
            unit = carry_unit
            aggregation = carry_aggregation
            if target_col is not None and target_col < len(values) and values[target_col] not in (None, ""):
                annual_target = _to_number(values[target_col])
            if unit_col is not None and unit_col < len(values) and values[unit_col] not in (None, ""):
                unit = _cell_text(values[unit_col])
            if aggregation_col is not None and aggregation_col < len(values) and values[aggregation_col] not in (None, ""):
                aggregation = _cell_text(values[aggregation_col])

        if not name or kind not in {"plan", "actual"}:
            continue
        if annual_target is None:
            warnings.append(f"第 {row_number} 行指标“{name}”缺少年度目标")
            continue

        key = (module, name)
        metric = metrics.setdefault(key, {
            "module": module, "name": name, "annualTarget": annual_target, "unit": unit,
            "aggregation": aggregation, "plan": [None] * 12, "actual": [None] * 12,
            "sourceRows": [],
        })
        metric["annualTarget"] = annual_target
        metric["unit"] = unit
        metric["aggregation"] = aggregation
        metric["sourceRows"].append(row_number)
        for month, col in month_map.items():
            if col >= len(values):
                continue
            number = _to_number(values[col])
            if number is None:
                continue
            metric[kind][month - 1] = number

    expanded = []
    for metric in metrics.values():
        for month in range(1, 13):
            plan = metric["plan"][month - 1]
            actual = metric["actual"][month - 1]
            if plan is None and actual is None:
                continue
            expanded.append({
                "year": year,
                "module": metric["module"],
                "name": metric["name"],
                "annualTarget": metric["annualTarget"],
                "unit": metric["unit"],
                "aggregation": metric["aggregation"],
                "period": f"{year}-{month:02d}" if year else None,
                "planValue": plan,
                "actualValue": actual,
                "note": "",
                "source": "矩阵台账导入",
                "sourceRows": metric["sourceRows"],
            })
    return expanded, warnings


def parse_department_ledger_matrix(content: bytes, context: dict | None = None) -> dict:
    try:
        workbook = load_workbook(io.BytesIO(content), data_only=True)
    except Exception as error:
        raise AppError("INVALID_EXCEL_FILE", "Excel 文件无法读取或已损坏", 422) from error

    year = None
    if context and context.get("year") not in (None, ""):
        year = int(context["year"])
    records = []
    warnings = []
    used_sheets = []
    for sheet_name in workbook.sheetnames:
        if _norm(sheet_name) in {_norm("填写说明"), _norm("说明")}:
            continue
        sheet = workbook[sheet_name]
        rows = [[cell.value for cell in row] for row in sheet.iter_rows()]
        title = " ".join(_cell_text(cell) for row in rows[:3] for cell in row[:8])
        default_module = None
        for candidate in ("监察", "审计", "数字化"):
            if candidate in sheet_name or candidate in title:
                default_module = candidate
                break
        match = re.search(r"(20\d{2})", title)
        inferred_year = int(match.group(1)) if match else year
        expanded, sheet_warnings = _read_sheet_matrix(
            rows, default_module=default_module, year=inferred_year or year,
        )
        if expanded:
            used_sheets.append(sheet_name)
            records.extend(expanded)
        warnings.extend(sheet_warnings)

    if not records:
        raise AppError(
            "IMPORT_TEMPLATE_NOT_RECOGNIZED",
            "未识别到部门管理台账矩阵。请使用下载模板，或上传含“模块/目标对齐/维度/1-12月”或监察“案件达成/1-12月”的台账。",
            422,
            warnings[:20],
        )

    if year is None:
        # 从 period 回填
        for item in records:
            if item.get("period"):
                year = int(item["period"][:4])
                break
    if year is None:
        raise AppError("VALIDATION_ERROR", "无法识别年度，请在页面选择年度或在标题中写明如 2026年", 422)

    for item in records:
        item["year"] = year
        if not item.get("period"):
            # should not happen
            continue
        if int(item["period"][:4]) != year:
            item["period"] = f"{year}-{item['period'][5:]}"

    # 去重同指标同月：后者覆盖前者
    merged = {}
    for item in records:
        key = (item["module"], item["name"], item["period"])
        current = merged.get(key)
        if not current:
            merged[key] = item
            continue
        if item.get("planValue") is not None:
            current["planValue"] = item["planValue"]
        if item.get("actualValue") is not None:
            current["actualValue"] = item["actualValue"]
        current["annualTarget"] = item.get("annualTarget", current.get("annualTarget"))
        current["unit"] = item.get("unit") or current.get("unit")
        current["aggregation"] = item.get("aggregation") or current.get("aggregation")

    final_rows = []
    for index, item in enumerate(merged.values(), start=1):
        source_rows = item.pop("sourceRows", [])
        final_rows.append((index, item, source_rows))
    return {
        "sheetName": "、".join(used_sheets) or "矩阵台账",
        "headerRow": 1,
        "warnings": warnings[:30],
        "rows": final_rows,
    }


def build_department_ledger_matrix_template(year: int = 2026) -> tuple[io.BytesIO, str]:
    workbook = Workbook()
    # remove default later
    default_sheet = workbook.active
    workbook.remove(default_sheet)

    for module in ("监察", "审计", "数字化"):
        sheet = workbook.create_sheet(module)
        sheet.merge_cells("A1:R1")
        sheet["A1"] = f"{year}年{module}工作完成情况（部门管理台账导入模板）"
        sheet["A1"].font = Font(bold=True, size=14, color="00586D")
        sheet.merge_cells("A2:R2")
        sheet["A2"] = "表1：总台账（按模块填写计划/实际月度值；汇总与达成率由系统自动计算）"
        for col, header in enumerate(MATRIX_HEADERS, start=1):
            cell = sheet.cell(3, col, header)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = THIN
        row_index = 4
        for metric in DEFAULT_METRICS:
            if metric["module"] != module:
                continue
            for kind, label, fill in (("plan", "计划", PLAN_FILL), ("actual", "实际", ACTUAL_FILL)):
                values = [
                    metric["module"], metric["name"], metric["annualTarget"], metric["unit"],
                    metric["aggregation"], label, *[metric[kind][month] for month in range(12)],
                ]
                for col, value in enumerate(values, start=1):
                    cell = sheet.cell(row_index, col, value)
                    cell.border = THIN
                    cell.fill = fill
                    if col >= 7:
                        cell.alignment = Alignment(horizontal="right")
                row_index += 1
        widths = [10, 22, 12, 8, 10, 8] + [8] * 12
        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[sheet.cell(3, index).column_letter].width = width

    guide = workbook.create_sheet("填写说明", 0)
    guide["A1"] = "部门管理台账矩阵导入说明"
    guide["A1"].font = Font(bold=True, size=14, color="00586D")
    lines = [
        ["1", "本模板已整合监察、审计、数字化三张台账，按你们现用的“计划/实际 × 1-12月”矩阵填写。"],
        ["2", "也可直接上传现有台账：审计/数字化（模块+目标对齐+维度+月份），或监察（序号+案件达成+月份）。"],
        ["3", "监察旧表中的“案件类/非案件类”为明细拆分，暂不写入年度指标矩阵。"],
        ["4", "汇总、达成率无需填写，系统按统计方式自动计算。"],
        ["5", "统计方式：数量/金额用“累计”，覆盖率/关闭率用“期末值”。"],
        ["6", "上传后先预检，通过后再确认入库；重复导入会覆盖同指标同月的计划/实际值。"],
    ]
    guide.append(["序号", "说明"])
    for line in lines:
        guide.append(line)
    guide.column_dimensions["A"].width = 8
    guide.column_dimensions["B"].width = 90

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, f"{year}部门管理台账矩阵导入模板.xlsx"


def validate_matrix_record(record: dict, row_number: int) -> list[dict]:
    errors = []
    if record.get("module") not in {"监察", "审计", "数字化"}:
        errors.append({"row": row_number, "field": "module", "column": "模块", "message": "模块仅支持监察/审计/数字化"})
    if not record.get("name"):
        errors.append({"row": row_number, "field": "name", "column": "指标名称", "message": "指标名称不能为空"})
    if record.get("annualTarget") in (None, ""):
        errors.append({"row": row_number, "field": "annualTarget", "column": "年度目标", "message": "年度目标不能为空"})
    if record.get("aggregation") not in {"sum", "latest", "累计", "期末值"}:
        errors.append({"row": row_number, "field": "aggregation", "column": "统计方式", "message": "统计方式仅支持累计或期末值"})
    if not record.get("period") or not re.fullmatch(r"\d{4}-\d{2}", str(record["period"])):
        errors.append({"row": row_number, "field": "period", "column": "月份", "message": "月份必须为 YYYY-MM"})
    elif record.get("year") and int(record["period"][:4]) != int(record["year"]):
        errors.append({"row": row_number, "field": "period", "column": "月份", "message": "月份年度与年度字段不一致"})
    return errors
