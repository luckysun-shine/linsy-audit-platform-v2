from __future__ import annotations

import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook

from app.common.errors import AppError


MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_ROWS = 10_000
MAX_COLUMNS = 100
HEADER_SCAN_ROWS = 15


@dataclass(frozen=True)
class Field:
    code: str
    label: str
    aliases: tuple[str, ...]
    required: bool = True
    kind: str = "text"


PROJECT_FIELDS = (
    Field("code", "项目编码", ("项目编码", "项目编号", "审计项目编号", "编号")),
    Field("name", "项目名称", ("项目名称", "审计项目名称", "项目")),
    Field("status", "项目状态", ("项目状态", "状态"), False),
    Field("owner", "项目负责人", ("项目负责人", "负责人", "主审", "审计负责人"), False),
    Field("type", "项目类型", ("项目类型", "审计类型", "类型"), False),
    Field("level", "项目等级", ("项目等级", "审计等级", "等级"), False),
    Field("source", "项目来源", ("项目来源", "来源", "立项来源"), False),
    Field("departments", "覆盖部门", ("覆盖部门", "涉及部门", "被审计部门", "审计对象"), False),
    Field("startDate", "立项时间", ("立项时间", "立项日期", "开始时间", "开始日期"), False, "date"),
    Field("endDate", "计划结项时间", ("计划结项时间", "计划结项日期", "结束时间", "完成时间"), False, "date"),
)

ISSUE_FIELDS = (
    Field("code", "问题编码", ("问题编码", "问题编号", "审计问题编号", "编号")),
    Field("projectCode", "归属项目", ("归属项目", "项目编码", "项目编号", "审计项目编号")),
    Field("summary", "问题概要", ("问题概要", "问题描述", "问题标题", "审计发现")),
    Field("risk", "风险等级", ("风险等级", "问题等级", "风险级别", "风险"), False, "risk"),
    Field("foundAt", "发现时间", ("发现时间", "发现日期", "问题发现时间"), False, "date"),
    Field("auditor", "审计人员", ("审计人员", "发现人", "审计人"), False),
    Field("riskL1", "一级风险类型", ("一级风险类型", "一级风险类型l1", "风险一级分类", "一级分类"), False),
    Field("riskL2", "二级风险类型", ("二级风险类型", "二级风险类型l2", "风险二级分类", "二级分类"), False),
    Field("riskL3", "三级风险类型", ("三级风险类型", "三级风险类型l3", "风险三级分类", "三级分类"), False),
    Field("department", "涉及部门", ("涉及部门", "涉及一级部门", "责任部门", "被审计部门"), False),
    Field("detail", "问题详情", ("问题详情", "详细描述", "问题事实"), False),
    Field("loss", "损失金额", ("损失金额", "损失不利影响金额元", "不利影响金额", "涉及金额"), False, "amount"),
    Field("recoverable", "预计挽损", ("预计挽损", "预计可挽损金额", "预计可挽损金额元", "可挽损金额"), False, "amount"),
)

RECTIFICATION_FIELDS = (
    Field("code", "任务编码", ("任务编码", "任务编号", "整改编号", "整改任务编号", "编号")),
    Field("projectCode", "归属项目", ("归属项目", "项目编码", "项目编号", "审计项目编号")),
    Field("issueCodes", "归属问题", ("归属问题", "问题编码", "关联问题", "问题编号"), False),
    Field("title", "任务项", ("任务项", "整改任务项", "整改要求", "整改内容")),
    Field("owner", "业务整改负责人", ("业务整改负责人", "整改负责人", "责任人", "负责人"), False),
    Field("auditor", "审计跟进人", ("审计跟进人", "跟进人", "审计人员"), False),
    Field("dueDate", "预计完成时间", ("预计完成时间", "预计完成日期", "计划完成时间", "整改期限"), False, "date"),
    Field("status", "整改状态", ("整改状态", "任务状态", "状态"), False, "status"),
    Field("rectificationType", "整改类型", ("整改类型", "整改导向风险类型", "任务类型"), False),
)

SHEETS = (
    {"code": "projects", "label": "项目", "aliases": ("项目", "审计项目", "项目清单", "项目列表", "🚩项目"), "fields": PROJECT_FIELDS},
    {"code": "issues", "label": "问题", "aliases": ("问题", "问题发现", "审计问题", "问题清单", "☑️问题发现"), "fields": ISSUE_FIELDS},
    {"code": "rectifications", "label": "整改任务", "aliases": ("整改任务", "整改", "任务", "整改清单", "⏩️整改任务"), "fields": RECTIFICATION_FIELDS},
)


def _norm(value) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", str(value or "").casefold())


def _json_value(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _aliases(fields: tuple[Field, ...]) -> dict[str, str]:
    result = {}
    for field in fields:
        for alias in (*field.aliases, field.label, field.code):
            result[_norm(alias)] = field.code
    return result


def _mapping(values: list, fields: tuple[Field, ...]) -> tuple[dict[str, str], list[str]]:
    aliases = _aliases(fields)
    mapping = {}
    for value in values:
        header = str(value or "").strip()
        code = aliases.get(_norm(header))
        if header and code and code not in mapping:
            mapping[code] = header
    missing = [field.label for field in fields if field.required and field.code not in mapping]
    return mapping, missing


def _find_header(sheet, fields: tuple[Field, ...]) -> tuple[int, dict[str, str], list[str], int]:
    best = None
    for row_number, row in enumerate(sheet.iter_rows(min_row=1, max_row=min(sheet.max_row, HEADER_SCAN_ROWS)), start=1):
        mapping, missing = _mapping([cell.value for cell in row], fields)
        score = len(mapping) * 10 - len(missing) * 3
        if best is None or score > best[0]:
            best = (score, row_number, mapping, missing)
    if not best or len(best[2]) < 2:
        raise AppError("IMPORT_TEMPLATE_NOT_RECOGNIZED", f"{sheet.title} 未识别到可用表头", 422)
    return best[1], best[2], best[3], best[0]


def _parse_date(value) -> str | None:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip().replace("/", "-").replace(".", "-")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _normalize_value(field: Field, value):
    if isinstance(value, str):
        value = value.strip()
    if value in (None, ""):
        return None, None
    if field.kind == "date":
        parsed = _parse_date(value)
        return (parsed, None) if parsed else (None, "日期必须为 YYYY-MM-DD")
    if field.kind == "amount":
        try:
            amount = float(value)
        except (TypeError, ValueError):
            return None, "必须是数字"
        return amount, None
    if field.kind == "risk":
        aliases = {"h": "H", "高": "H", "高风险": "H", "m": "M", "中": "M", "中风险": "M", "l": "L", "低": "L", "低风险": "L"}
        normalized = aliases.get(str(value).strip().casefold())
        return (normalized, None) if normalized else (None, "仅支持 H/M/L 或高/中/低风险")
    if field.kind == "status":
        aliases = {
            "待开始": "pending", "未开始": "pending", "pending": "pending",
            "进行中": "in_progress", "整改中": "in_progress", "整改跟进": "in_progress", "inprogress": "in_progress",
            "待复核": "reviewing", "整改复核": "reviewing", "reviewing": "reviewing",
            "已逾期": "overdue", "逾期": "overdue", "overdue": "overdue",
            "已完成": "completed", "完成": "completed", "整改闭环": "completed", "闭环": "completed", "completed": "completed",
            "整改中止": "cancelled", "中止": "cancelled", "已取消": "cancelled", "取消": "cancelled", "cancelled": "cancelled",
        }
        normalized = aliases.get(_norm(value))
        return (normalized, None) if normalized else (None, "整改状态无法识别")
    return _json_value(value), None


def _read_rows(sheet, definition: dict, header_row: int, mapping: dict[str, str]):
    fields = definition["fields"]
    headers = [str(cell.value or "").strip() for cell in sheet[header_row]]
    records, errors = [], []
    for row in sheet.iter_rows(min_row=header_row + 1):
        source = {headers[index]: cell for index, cell in enumerate(row) if index < len(headers) and headers[index]}
        if not any(cell.value not in (None, "") for cell in source.values()):
            continue
        normalized, row_errors = {}, []
        for field in fields:
            header = mapping.get(field.code)
            cell = source.get(header) if header else None
            value = cell.value if cell else None
            if cell is not None and cell.data_type == "f":
                row_errors.append({"sheet": definition["code"], "row": row[0].row, "field": field.code, "column": header, "message": "不接受公式单元格，请粘贴为值"})
                continue
            if field.required and value in (None, ""):
                row_errors.append({"sheet": definition["code"], "row": row[0].row, "field": field.code, "column": header, "message": f"{field.label}不能为空"})
                continue
            normalized_value, error = _normalize_value(field, value)
            if error:
                row_errors.append({"sheet": definition["code"], "row": row[0].row, "field": field.code, "column": header, "message": error})
            else:
                normalized[field.code] = normalized_value
        records.append({"row": row[0].row, "data": normalized, "valid": not row_errors})
        errors.extend(row_errors)
    return records, errors


def _select_sheets(workbook) -> dict[str, tuple]:
    selected, used = {}, set()
    for definition in SHEETS:
        aliases = {_norm(value) for value in definition["aliases"]}
        for name in workbook.sheetnames:
            if name not in used and _norm(name) in aliases:
                sheet = workbook[name]
                try:
                    header = _find_header(sheet, definition["fields"])
                except AppError:
                    continue
                selected[definition["code"]] = (sheet, header)
                used.add(name)
                break
    for definition in SHEETS:
        if definition["code"] in selected:
            continue
        best = None
        for name in workbook.sheetnames:
            if name in used:
                continue
            sheet = workbook[name]
            try:
                header = _find_header(sheet, definition["fields"])
            except AppError:
                continue
            if best is None or header[3] > best[0]:
                best = (header[3], sheet, header)
        if best and len(best[2][1]) >= 3:
            selected[definition["code"]] = (best[1], best[2])
            used.add(best[1].title)
    return selected


def _relation_errors(results: dict[str, dict]) -> list[dict]:
    errors = []
    projects = {item["data"].get("code"): item for item in results.get("projects", {}).get("records", []) if item["data"].get("code")}
    issues = {item["data"].get("code"): item for item in results.get("issues", {}).get("records", []) if item["data"].get("code")}
    for code, result in results.items():
        seen = {}
        for item in result["records"]:
            record_code = item["data"].get("code")
            if record_code and record_code in seen:
                errors.append({"sheet": code, "row": item["row"], "field": "code", "column": result["mapping"].get("code"), "message": f"编码与第 {seen[record_code]} 行重复"})
                item["valid"] = False
            elif record_code:
                seen[record_code] = item["row"]
    for code in ("issues", "rectifications"):
        result = results.get(code)
        if not result:
            continue
        for item in result["records"]:
            project_code = item["data"].get("projectCode")
            if project_code and project_code not in projects:
                errors.append({"sheet": code, "row": item["row"], "field": "projectCode", "column": result["mapping"].get("projectCode"), "message": "归属项目在项目 Sheet 中不存在"})
                item["valid"] = False
    result = results.get("rectifications")
    if result:
        for item in result["records"]:
            raw = str(item["data"].get("issueCodes") or "")
            issue_codes = [value.strip() for value in re.split(r"[,，、;；]", raw) if value.strip()]
            item["data"]["issueCodes"] = issue_codes
            for issue_code in issue_codes:
                issue = issues.get(issue_code)
                if not issue:
                    errors.append({"sheet": "rectifications", "row": item["row"], "field": "issueCodes", "column": result["mapping"].get("issueCodes"), "message": f"关联问题 {issue_code} 不存在"})
                    item["valid"] = False
                elif issue["data"].get("projectCode") != item["data"].get("projectCode"):
                    errors.append({"sheet": "rectifications", "row": item["row"], "field": "issueCodes", "column": result["mapping"].get("issueCodes"), "message": f"关联问题 {issue_code} 不属于当前项目"})
                    item["valid"] = False
    return errors


def preflight_audit_workbook(file) -> dict:
    filename = Path(file.filename or "").name
    if Path(filename).suffix.lower() != ".xlsx":
        raise AppError("UNSUPPORTED_FILE_TYPE", "审计台账仅支持 .xlsx 文件", 422)
    content = file.read(MAX_FILE_SIZE + 1)
    if not content:
        raise AppError("EMPTY_FILE", "上传文件为空", 422)
    if len(content) > MAX_FILE_SIZE:
        raise AppError("FILE_TOO_LARGE", "文件不能超过 20 MB", 422)
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=False)
    except Exception as error:
        raise AppError("INVALID_EXCEL_FILE", "Excel 文件无法读取或已损坏", 422) from error
    if len(workbook.sheetnames) > 20:
        raise AppError("IMPORT_LIMIT_EXCEEDED", "工作表数量不能超过 20 个", 422)
    selected = _select_sheets(workbook)
    results, all_errors = {}, []
    for definition in SHEETS:
        code = definition["code"]
        if code not in selected:
            all_errors.append({"sheet": code, "row": 0, "field": "sheet", "column": None, "message": f"未识别到{definition['label']} Sheet"})
            continue
        sheet, (header_row, mapping, missing, _score) = selected[code]
        if sheet.max_row > MAX_ROWS + HEADER_SCAN_ROWS or sheet.max_column > MAX_COLUMNS:
            raise AppError("IMPORT_LIMIT_EXCEEDED", f"{sheet.title} 超出 {MAX_ROWS} 行或 {MAX_COLUMNS} 列限制", 422)
        records, row_errors = _read_rows(sheet, definition, header_row, mapping)
        header_errors = [{"sheet": code, "row": header_row, "field": "header", "column": None, "message": f"缺少必填列：{label}"} for label in missing]
        all_errors.extend(header_errors + row_errors)
        results[code] = {"code": code, "label": definition["label"], "sourceSheet": sheet.title, "headerRow": header_row, "mapping": mapping, "missingHeaders": missing, "records": records, "errors": header_errors + row_errors}
    relation_errors = _relation_errors(results)
    all_errors.extend(relation_errors)
    for error in relation_errors:
        if error["sheet"] in results:
            results[error["sheet"]]["errors"].append(error)
    sheets, total, valid = [], 0, 0
    for definition in SHEETS:
        result = results.get(definition["code"])
        if not result:
            sheets.append({"code": definition["code"], "label": definition["label"], "sourceSheet": None, "totalCount": 0, "validCount": 0, "errorCount": 1, "mapping": {}, "missingHeaders": [field.label for field in definition["fields"] if field.required], "errors": [error for error in all_errors if error["sheet"] == definition["code"]]})
            continue
        count = len(result["records"]); valid_count = sum(item["valid"] for item in result["records"])
        total += count; valid += valid_count
        sheets.append({key: value for key, value in result.items() if key != "records"} | {"totalCount": count, "validCount": valid_count, "errorCount": len(result["errors"])})
    return {"persisted": False, "originalName": filename, "status": "ready" if not all_errors else "preflight_failed", "sheetCount": len(selected), "totalCount": total, "validCount": valid, "errorCount": len(all_errors), "sheets": sheets, "errors": all_errors[:500], "summary": {"duplicateOrRelationErrors": len(relation_errors), "truncated": len(all_errors) > 500}}
