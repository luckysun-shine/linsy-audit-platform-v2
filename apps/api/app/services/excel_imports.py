from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from flask import current_app
from openpyxl import Workbook, load_workbook

from app.common.errors import AppError
from app.extensions import db
from app.models import (
    BizAttachment, ImportBatch, ImportRow, ManagementConsultation, ManagementMetric,
    ManagementMetricMonthValue, ManagementMonthlyPlan, PositionRiskSourceRecord, PositionRiskVersion,
)
from app.models.system import utcnow
from app.services.consultation_ledger_excel import (
    build_consultation_monthly_template, parse_consultation_monthly_workbook,
)
from app.services.department_ledger_matrix import (
    build_department_ledger_matrix_template, parse_department_ledger_matrix, validate_matrix_record,
)
from app.services.monthly_plan_excel import (
    build_monthly_plan_template, parse_monthly_plan_workbook,
)
from app.services.position_risk import DEFAULT_DIMENSIONS, evaluate_record, normalize_level


MAX_ROWS = 10_000
MAX_COLUMNS = 100
HEADER_SCAN_ROWS = 12
SUPPORTED_EXTENSIONS = {"xlsx", "csv"}


@dataclass(frozen=True)
class ImportField:
    code: str
    label: str
    aliases: tuple[str, ...]
    required: bool = True
    kind: str = "text"

    def to_dict(self) -> dict:
        return {
            "code": self.code, "label": self.label, "aliases": list(self.aliases),
            "required": self.required, "type": self.kind,
        }


POSITION_FIELDS = [
    ImportField("employeeName", "姓名", ("姓名", "员工姓名", "人员姓名"), False),
    ImportField("positionName", "岗位", ("岗位", "岗位名称", "职位", "职位名称")),
    ImportField("department", "部门", ("部门", "所属部门", "组织", "组织名称")),
    *[
        ImportField(code, name, (name, code, f"{code}{name}"), True, "risk_level")
        for code, name, _category in DEFAULT_DIMENSIONS
    ],
]

DEPARTMENT_LEDGER_FIELDS = [
    ImportField("year", "年度", ("年度", "年份", "year"), True, "integer"),
    ImportField("module", "模块", ("模块", "业务模块", "条线")),
    ImportField("name", "指标名称", ("指标名称", "指标", "目标名称")),
    ImportField("annualTarget", "年度目标", ("年度目标", "年度目标值", "目标值"), True, "decimal"),
    ImportField("unit", "单位", ("单位", "计量单位")),
    ImportField("aggregation", "统计方式", ("统计方式", "聚合方式", "汇总方式")),
    ImportField("period", "月份", ("月份", "归属月份", "期间", "统计月份"), True, "period"),
    ImportField("planValue", "计划值", ("计划值", "月度计划", "计划"), False, "decimal"),
    ImportField("actualValue", "实际值", ("实际值", "月度实际", "实际完成"), False, "decimal"),
    ImportField("note", "工作说明", ("工作说明", "说明", "备注"), False),
    ImportField("source", "数据依据", ("数据依据", "来源", "数据来源"), False),
]

CONSULTATION_FIELDS = [
    ImportField("code", "登记编号", ("登记编号", "编号", "咨询编号"), False),
    ImportField("period", "归属月份", ("归属月份", "咨询月份", "月份", "期间"), True, "period"),
    ImportField("module", "模块", ("模块", "业务模块")),
    ImportField("department", "咨询一级部门", ("咨询一级部门", "咨询部门", "一级部门", "部门")),
    ImportField("requester", "咨询人", ("咨询人", "发起人", "需求人")),
    ImportField("content", "咨询内容", ("咨询内容", "工作内容", "需求内容")),
    ImportField("category", "咨询类型", ("咨询类型", "类型", "工作类型")),
    ImportField("status", "处理状态", ("处理状态", "状态"), False),
    ImportField("handler", "经办人", ("经办人", "处理人", "对接人"), False),
    ImportField("handlingOpinion", "处理意见", ("处理意见", "处理建议"), False),
    ImportField("result", "答复结论", ("答复结论", "处理结论", "处理结果", "答复"), False),
    ImportField("notes", "备注", ("备注", "补充说明"), False),
]

MONTHLY_PLAN_FIELDS = [
    ImportField("code", "计划编号", ("计划编号", "编号", "编码"), False),
    ImportField("period", "归属月份", ("归属月份", "计划月份", "月份", "期间"), True, "period"),
    ImportField("sequence", "序号", ("序号", "顺序"), False, "integer"),
    ImportField("module", "模块", ("模块", "工作模块", "条线")),
    ImportField("primaryProject", "一级项目", ("一级项目", "重点工作", "项目")),
    ImportField("secondaryPlan", "二级计划", ("二级计划", "具体计划", "工作计划")),
    ImportField("deliverable", "交付标准", ("交付标准", "完成标准", "交付内容")),
    ImportField("owner", "担责人", ("担责人", "责任人", "负责人")),
    ImportField("collaborators", "协助人", ("协助人", "协同人", "配合人"), False),
    ImportField("startDate", "开始时间", ("开始时间", "开始日期", "计划开始"), False, "date"),
    ImportField("endDate", "结束时间", ("结束时间", "结束日期", "计划节点", "计划完成日"), False, "date"),
    ImportField("status", "状态", ("状态", "计划状态"), False),
    ImportField("progress", "完成比例", ("完成比例", "进度", "当前进度"), False, "integer"),
    ImportField("notes", "备注", ("备注", "当前进展", "执行备注"), False),
    ImportField("supportNeeded", "支持需求", ("支持需求", "需要的支持", "风险与支持需求"), False),
]

TEMPLATES = {
    "position-risk-detail": {
        "code": "position-risk-detail", "name": "岗位风险评估明细",
        "version": "1.0", "description": "岗位、部门及 21 项岗位风险维度明细",
        "fields": POSITION_FIELDS,
    },
    "department-management-ledger": {
        "code": "department-management-ledger", "name": "部门管理台账月度指标",
        "version": "1.1", "description": "整合监察/审计/数字化矩阵台账，按计划与实际填写 1-12 月",
        "fields": DEPARTMENT_LEDGER_FIELDS,
    },
    "consultation-work-ledger": {
        "code": "consultation-work-ledger", "name": "咨询类工作登记",
        "version": "1.1", "description": "按 1-12 月分表导入咨询类工作登记，兼容现用登记表",
        "fields": CONSULTATION_FIELDS,
    },
    "monthly-priority-plan": {
        "code": "monthly-priority-plan", "name": "月度重点工作计划",
        "version": "1.1", "description": "按现用《YYYY年M月重点工作计划》分表导入，兼容模块/一级项目向下继承",
        "fields": MONTHLY_PLAN_FIELDS,
    },
}


def _norm(value) -> str:
    return re.sub(r"[\s_\-—:：/\\（）()]+", "", str(value or "")).casefold()


def _json_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def template_catalog() -> list[dict]:
    return [
        {key: value for key, value in template.items() if key != "fields"}
        | {"fields": [field.to_dict() for field in template["fields"]]}
        for template in TEMPLATES.values()
    ]


def _template_sample_row(template_code: str) -> list:
    if template_code == "department-management-ledger":
        return [2026, "监察", "案件调查完成数", 80, "起", "累计", "2026-11", 8, 6, "本月完成示例", "监察明细"]
    if template_code == "consultation-work-ledger":
        return ["", "2026-11", "数字化", "财经中心", "小林", "咨询数据口径", "专业指导型", "完成", "阿元", "", "已答复", ""]
    if template_code == "monthly-priority-plan":
        return ["", "2026-11", 1, "审计", "覆盖率提升", "完成事业部穿行", "形成复核结论", "张三", "李四",
                "2026-11-01", "2026-11-30", "进行中", 40, "推进中", ""]
    if template_code == "position-risk-detail":
        return ["张三", "审计专员", "审计监察部", *["低风险" for _item in DEFAULT_DIMENSIONS]]
    return ["" for _field in TEMPLATES[template_code]["fields"]]


def build_import_template(template_code: str, context: dict | None = None) -> tuple[io.BytesIO, str]:
    template = TEMPLATES.get(template_code)
    if not template:
        raise AppError("IMPORT_TEMPLATE_NOT_FOUND", "导入模板不存在", 404)
    if template_code == "department-management-ledger":
        year = 2026
        if context and context.get("year") not in (None, ""):
            year = int(context["year"])
        return build_department_ledger_matrix_template(year)
    if template_code == "consultation-work-ledger":
        year = 2026
        if context and context.get("year") not in (None, ""):
            year = int(context["year"])
        elif context and context.get("period"):
            year = int(str(context["period"])[:4])
        return build_consultation_monthly_template(year)
    if template_code == "monthly-priority-plan":
        year = 2026
        period = None
        if context and context.get("year") not in (None, ""):
            year = int(context["year"])
        if context and context.get("period"):
            period = str(context["period"])
            year = int(period[:4])
        return build_monthly_plan_template(year, period)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "导入明细"
    headers = [field.label for field in template["fields"]]
    sheet.append(headers)
    sheet.append(_template_sample_row(template_code))
    guide = workbook.create_sheet("填写说明")
    guide.append(["字段", "是否必填", "填写说明"])
    kind_hints = {
        "text": "文本",
        "integer": "整数",
        "decimal": "数字",
        "period": "月份，格式 YYYY-MM，例如 2026-11",
        "date": "日期，格式 YYYY-MM-DD",
        "risk_level": "风险等级：高风险 / 中风险 / 低风险",
    }
    extra_hints = {
        "module": "仅支持：监察 / 审计 / 数字化",
        "aggregation": "仅支持：累计 或 期末值（也可写 sum / latest）",
        "unit": "例如：起、元、%、项",
        "status": "按对应业务状态填写，系统会自动识别常见别名",
    }
    for field in template["fields"]:
        hint = extra_hints.get(field.code) or kind_hints.get(field.kind, "文本")
        guide.append([field.label, "是" if field.required else "否", hint])
    guide.append([])
    guide.append(["使用说明", "", "请保留“导入明细”表头行，删除或覆盖示例行后按模板填写，再上传预检。"])
    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, f"{template['name']}导入模板.xlsx"


def _field_aliases(template: dict) -> dict[str, str]:
    result = {}
    for field in template["fields"]:
        for alias in (*field.aliases, field.label, field.code):
            result[_norm(alias)] = field.code
    return result


def _detect_mapping(headers: list, template: dict, override: dict | None = None) -> tuple[dict, list[str]]:
    by_header = {_norm(value): str(value).strip() for value in headers if str(value or "").strip()}
    aliases = _field_aliases(template)
    mapping: dict[str, str] = {}
    for normalized, original in by_header.items():
        code = aliases.get(normalized)
        if code and code not in mapping:
            mapping[code] = original
    for code, header in (override or {}).items():
        if code not in {field.code for field in template["fields"]}:
            raise AppError("INVALID_IMPORT_MAPPING", f"未知目标字段：{code}", 422)
        if _norm(header) not in by_header:
            raise AppError("INVALID_IMPORT_MAPPING", f"源字段不存在：{header}", 422)
        mapping[code] = by_header[_norm(header)]
    duplicate_headers = {header for header in mapping.values() if list(mapping.values()).count(header) > 1}
    if duplicate_headers:
        raise AppError("INVALID_IMPORT_MAPPING", "同一源列不能映射到多个目标字段", 422, sorted(duplicate_headers))
    missing = [field.label for field in template["fields"] if field.required and field.code not in mapping]
    return mapping, missing


def _best_header(rows: list[list], template: dict, override: dict | None) -> tuple[int, dict, list[str]]:
    best = None
    for index, values in enumerate(rows[:HEADER_SCAN_ROWS], start=1):
        mapping, missing = _detect_mapping(values, template, override)
        score = len(mapping) * 10 - len(missing) * 2
        if best is None or score > best[0]:
            best = (score, index, mapping, missing)
    if not best or len(best[2]) < 2:
        raise AppError("IMPORT_TEMPLATE_NOT_RECOGNIZED", "未识别到可用表头", 422)
    return best[1], best[2], best[3]


def _read_xlsx(content: bytes, requested_sheet: str | None, template: dict, override: dict | None):
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=False)
    except Exception as error:
        raise AppError("INVALID_EXCEL_FILE", "Excel 文件无法读取或已损坏", 422) from error
    if len(workbook.sheetnames) > 20:
        raise AppError("IMPORT_LIMIT_EXCEEDED", "工作表数量不能超过 20 个", 422)
    candidates = [requested_sheet] if requested_sheet else workbook.sheetnames
    best = None
    for sheet_name in candidates:
        if sheet_name not in workbook.sheetnames:
            raise AppError("SHEET_NOT_FOUND", f"工作表不存在：{sheet_name}", 422)
        sheet = workbook[sheet_name]
        if sheet.max_row > MAX_ROWS + HEADER_SCAN_ROWS or sheet.max_column > MAX_COLUMNS:
            raise AppError("IMPORT_LIMIT_EXCEEDED", f"{sheet_name} 超出 {MAX_ROWS} 行或 {MAX_COLUMNS} 列限制", 422)
        preview = [[cell.value for cell in row] for row in sheet.iter_rows(min_row=1, max_row=min(sheet.max_row, HEADER_SCAN_ROWS))]
        try:
            header_row, mapping, missing = _best_header(preview, template, override)
        except AppError:
            continue
        score = len(mapping) - len(missing)
        if best is None or score > best[0]:
            best = (score, sheet, header_row, mapping, missing)
    if not best:
        raise AppError("IMPORT_TEMPLATE_NOT_RECOGNIZED", "未在工作簿中识别到匹配模板的表头", 422)
    _score, sheet, header_row, mapping, missing = best
    headers = [str(cell.value).strip() if cell.value is not None else "" for cell in sheet[header_row]]
    rows = []
    for row in sheet.iter_rows(min_row=header_row + 1):
        values = {headers[index]: cell.value for index, cell in enumerate(row) if index < len(headers) and headers[index]}
        formulas = {headers[index] for index, cell in enumerate(row) if index < len(headers) and headers[index] and cell.data_type == "f"}
        if any(value not in (None, "") for value in values.values()):
            rows.append((row[0].row, values, formulas))
    return sheet.title, header_row, mapping, missing, rows


def _read_csv(content: bytes, template: dict, override: dict | None):
    text = None
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise AppError("INVALID_CSV_FILE", "CSV 编码无法识别，请使用 UTF-8 或 GB18030", 422)
    source = list(csv.reader(io.StringIO(text)))
    if len(source) > MAX_ROWS + HEADER_SCAN_ROWS or max((len(row) for row in source), default=0) > MAX_COLUMNS:
        raise AppError("IMPORT_LIMIT_EXCEEDED", f"CSV 超出 {MAX_ROWS} 行或 {MAX_COLUMNS} 列限制", 422)
    header_row, mapping, missing = _best_header(source, template, override)
    headers = [str(value).strip() for value in source[header_row - 1]]
    rows = []
    for row_number, values in enumerate(source[header_row:], start=header_row + 1):
        data = {header: values[index] if index < len(values) else None for index, header in enumerate(headers) if header}
        if any(value not in (None, "") for value in data.values()):
            rows.append((row_number, data, set()))
    return "CSV", header_row, mapping, missing, rows


def _validate_position_row(source: dict, mapping: dict, formula_headers: set[str], row_number: int) -> tuple[dict, list[dict]]:
    errors = []
    normalized = {}
    for field in POSITION_FIELDS:
        header = mapping.get(field.code)
        value = source.get(header) if header else None
        if header in formula_headers:
            errors.append({"field": field.code, "column": header, "message": "不接受公式单元格，请粘贴为值"})
            continue
        if isinstance(value, str):
            value = value.strip()
        if field.required and value in (None, ""):
            errors.append({"field": field.code, "column": header, "message": f"{field.label}不能为空"})
            continue
        if field.kind == "risk_level" and value not in (None, ""):
            raw = str(value).strip().casefold()
            allowed = {"1", "2", "3", "低", "中", "高", "低风险", "中风险", "高风险", "low", "medium", "high"}
            if raw not in allowed:
                errors.append({"field": field.code, "column": header, "message": "仅支持低/中/高风险或 1/2/3"})
                continue
            value = normalize_level(value)
        normalized[field.code] = _json_value(value)
    if errors:
        for error in errors:
            error["row"] = row_number
    return normalized, errors


def _normalize_period(value) -> str | None:
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m")
    text = str(value or "").strip().replace("年", "-").replace("月", "").replace("/", "-").replace(".", "-")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})", text)
    if not match or not 1 <= int(match.group(2)) <= 12:
        return None
    return f"{match.group(1)}-{int(match.group(2)):02d}"


def _validate_standard_row(source: dict, mapping: dict, formula_headers: set[str], row_number: int,
                           fields: list[ImportField]) -> tuple[dict, list[dict]]:
    normalized, errors = {}, []
    for field in fields:
        header = mapping.get(field.code)
        value = source.get(header) if header else None
        if header in formula_headers:
            errors.append({"field": field.code, "column": header, "message": "不接受公式单元格，请粘贴为值"})
            continue
        if isinstance(value, str):
            value = value.strip()
        if field.required and value in (None, ""):
            errors.append({"field": field.code, "column": header, "message": f"{field.label}不能为空"})
            continue
        if value not in (None, "") and field.kind == "period":
            value = _normalize_period(value)
            if not value:
                errors.append({"field": field.code, "column": header, "message": "月份必须为 YYYY-MM"})
                continue
        if value not in (None, "") and field.kind == "integer":
            try:
                value = int(value)
            except (TypeError, ValueError):
                errors.append({"field": field.code, "column": header, "message": "必须是整数"})
                continue
        if value not in (None, "") and field.kind == "decimal":
            try:
                value = float(value)
            except (TypeError, ValueError):
                errors.append({"field": field.code, "column": header, "message": "必须是数字"})
                continue
        if value not in (None, "") and field.kind == "date":
            if isinstance(value, (datetime, date)):
                value = value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
            else:
                text = str(value).strip().replace("/", "-").replace(".", "-")
                try:
                    value = date.fromisoformat(text).isoformat()
                except ValueError:
                    errors.append({"field": field.code, "column": header, "message": "日期必须为 YYYY-MM-DD"})
                    continue
        normalized[field.code] = _json_value(value)
    for error in errors:
        error["row"] = row_number
    return normalized, errors


def _validate_import_row(template_code: str, source: dict, mapping: dict, formula_headers: set[str], row_number: int):
    if template_code == "position-risk-detail":
        return _validate_position_row(source, mapping, formula_headers, row_number)
    fields = TEMPLATES[template_code]["fields"]
    normalized, errors = _validate_standard_row(source, mapping, formula_headers, row_number, fields)
    if template_code == "department-management-ledger":
        if normalized.get("aggregation") not in {"sum", "latest", "累计", "期末值"}:
            errors.append({"row": row_number, "field": "aggregation", "column": mapping.get("aggregation"),
                           "message": "统计方式仅支持 sum/累计 或 latest/期末值"})
        if normalized.get("period") and normalized.get("year") != int(normalized["period"][:4]):
            errors.append({"row": row_number, "field": "period", "column": mapping.get("period"),
                           "message": "月份年度与年度字段不一致"})
    elif template_code == "consultation-work-ledger":
        status_aliases = {"": "pending", "待处理": "pending", "跟进中": "processing", "处理中": "processing",
                          "进行中": "processing", "待补充": "supplement", "已完结": "completed",
                          "完成": "completed", "完结": "completed", "已废止": "void", "废止": "void",
                          "pending": "pending", "processing": "processing", "supplement": "supplement",
                          "completed": "completed", "void": "void"}
        raw_status = str(normalized.get("status") or "").strip()
        if raw_status not in status_aliases:
            errors.append({"row": row_number, "field": "status", "column": mapping.get("status"), "message": "处理状态无法识别"})
        else:
            normalized["status"] = status_aliases[raw_status]
        category = str(normalized.get("category") or "").strip()
        category_aliases = {"日常日常问路型": "日常问路型", "日常问路": "日常问路型", "专业指导": "专业指导型",
                            "需求介入": "需求介入型", "其他": "其他类型"}
        if category in category_aliases:
            normalized["category"] = category_aliases[category]
    elif template_code == "monthly-priority-plan":
        aliases = {"": "pending", "未开始": "pending", "待启动": "pending", "进行中": "active", "推进中": "active",
                   "存在风险": "risk", "有风险": "risk", "已完成": "completed", "完成": "completed",
                   "未完成": "overdue", "已延期": "overdue", "逾期": "overdue", "延期": "overdue",
                   "已取消": "cancelled", "取消": "cancelled",
                   "pending": "pending", "active": "active", "risk": "risk", "completed": "completed",
                   "overdue": "overdue", "cancelled": "cancelled"}
        raw_status = str(normalized.get("status") or "").strip()
        if raw_status not in aliases:
            errors.append({"row": row_number, "field": "status", "column": mapping.get("status"), "message": "计划状态无法识别"})
        else: normalized["status"] = aliases[raw_status]
        progress = int(normalized.get("progress") or (100 if normalized.get("status") == "completed" else (40 if normalized.get("status") == "active" else 0)))
        if not 0 <= progress <= 100:
            errors.append({"row": row_number, "field": "progress", "column": mapping.get("progress"), "message": "完成比例必须在 0 到 100 之间"})
        normalized["progress"] = progress
    return normalized, errors


def _save_source_file(batch: ImportBatch, content: bytes, filename: str, mime_type: str, uploader_id: str) -> BizAttachment:
    extension = Path(filename).suffix.lower().lstrip(".")
    storage_key = f"imports/{batch.id}/{uuid4().hex}.{extension}"
    root = Path(current_app.config["UPLOAD_ROOT"]).resolve()
    target = (root / storage_key).resolve()
    if root not in target.parents:
        raise AppError("INVALID_FILE_PATH", "导入文件路径无效", 400)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    attachment = BizAttachment(
        business_type="excel_import", business_id=batch.id, original_name=filename,
        storage_key=storage_key, mime_type=mime_type or "application/octet-stream",
        size=len(content), sha256=batch.file_sha256, uploader_id=uploader_id,
    )
    db.session.add(attachment)
    db.session.flush()
    return attachment


def preflight_import(file, creator_id: str, template_code: str | None = None,
                     sheet_name: str | None = None, mapping: dict | None = None,
                     context: dict | None = None) -> ImportBatch:
    filename = Path((file.filename or "").replace("\\", "/")).name.strip()
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in SUPPORTED_EXTENSIONS:
        raise AppError("FILE_TYPE_NOT_ALLOWED", "导入仅支持 .xlsx 和 .csv 文件", 415)
    content = file.read()
    max_size = int(current_app.config.get("MAX_IMPORT_FILE_SIZE", 20 * 1024 * 1024))
    if not content:
        raise AppError("EMPTY_IMPORT_FILE", "导入文件为空", 422)
    if len(content) > max_size:
        raise AppError("IMPORT_FILE_TOO_LARGE", f"导入文件不能超过 {max_size // 1024 // 1024} MB", 413)
    template_code = template_code or "position-risk-detail"
    template = TEMPLATES.get(template_code)
    if not template:
        raise AppError("IMPORT_TEMPLATE_NOT_FOUND", "导入模板不存在", 404)
    batch = ImportBatch(
        id=str(uuid4()),
        template_code=template_code, template_version=template["version"], status="uploaded",
        original_name=filename, file_sha256=hashlib.sha256(content).hexdigest(),
        attachment_id="pending", mapping_json=mapping or {}, context_json=context or {},
        creator_id=creator_id,
    )
    attachment = _save_source_file(batch, content, filename, file.mimetype, creator_id)
    batch.attachment_id = attachment.id
    db.session.add(batch)
    db.session.flush()
    try:
        if template_code == "department-management-ledger" and extension == "xlsx":
            _preflight_department_ledger(batch, content, context or {})
        elif template_code == "consultation-work-ledger" and extension == "xlsx":
            _preflight_consultation_ledger(batch, content, context or {})
        elif template_code == "monthly-priority-plan" and extension == "xlsx":
            _preflight_monthly_plans(batch, content, context or {})
        else:
            parsed = _read_xlsx(content, sheet_name, template, mapping) if extension == "xlsx" else _read_csv(content, template, mapping)
            selected_sheet, header_row, detected_mapping, missing_headers, rows = parsed
            batch.sheet_name = selected_sheet
            batch.header_row = header_row
            batch.mapping_json = detected_mapping
            if missing_headers:
                batch.status = "preflight_failed"
                batch.failure_message = f"缺少必填列：{'、'.join(missing_headers)}"
                batch.summary_json = {"missingHeaders": missing_headers, "errorSamples": []}
                db.session.commit()
                return batch
            _persist_preflight_rows(batch, template_code, detected_mapping, rows, context or {})
    except AppError as error:
        batch.status = "preflight_failed"
        batch.failure_message = error.message
        batch.summary_json = {"errorCode": error.code, "details": error.details, "errorSamples": []}
    db.session.commit()
    return batch


def _finalize_preflight(batch: ImportBatch, error_samples: list, extra_summary: dict | None = None):
    batch.error_count = db.session.scalar(
        db.select(db.func.count(ImportRow.id)).where(ImportRow.batch_id == batch.id, ImportRow.status == "error")
    ) or 0
    batch.valid_count = batch.total_count - batch.error_count
    batch.status = "ready" if batch.total_count and batch.error_count == 0 else "preflight_failed"
    if not batch.total_count:
        batch.failure_message = "未读取到明细数据"
    elif batch.error_count:
        batch.failure_message = f"{batch.error_count} 行数据未通过校验"
    batch.summary_json = {"missingHeaders": [], "errorSamples": error_samples, **(extra_summary or {})}


def _persist_preflight_rows(batch: ImportBatch, template_code: str, detected_mapping: dict, rows: list, context: dict):
    seen_keys = set()
    error_samples = []
    for row_number, source, formula_headers in rows:
        normalized, errors = _validate_import_row(template_code, source, detected_mapping, formula_headers, row_number)
        expected_period = context.get("period")
        # 矩阵导入含全年月份，不再强制与页面当前月一致
        if expected_period and not context.get("matrixImport") and normalized.get("period") and normalized["period"] != expected_period:
            errors.append({"row": row_number, "field": "period", "column": detected_mapping.get("period"),
                           "message": f"归属月份必须与当前页面月份 {expected_period} 一致"})
        expected_year = context.get("year")
        if expected_year and normalized.get("year") and str(normalized["year"]) != str(expected_year):
            errors.append({"row": row_number, "field": "year", "column": detected_mapping.get("year"),
                           "message": f"年度必须与当前页面年度 {expected_year} 一致"})
        key_fields = {
            "position-risk-detail": ("department", "positionName", "employeeName"),
            "department-management-ledger": ("year", "module", "name", "period"),
            "consultation-work-ledger": ("period", "code", "department", "requester", "content"),
            "monthly-priority-plan": ("period", "module", "primaryProject", "secondaryPlan", "owner"),
        }[template_code]
        business_key = "|".join(str(normalized.get(key) or "") for key in key_fields)
        if not errors and business_key in seen_keys:
            errors.append({"row": row_number, "field": "businessKey", "column": None, "message": "该业务记录在文件内重复"})
        seen_keys.add(business_key)
        status = "error" if errors else "valid"
        db.session.add(ImportRow(
            batch_id=batch.id, row_number=row_number,
            source_json={key: _json_value(value) for key, value in source.items()},
            normalized_json=normalized, status=status, errors_json=errors,
        ))
        if errors and len(error_samples) < 20:
            error_samples.extend(errors[:max(0, 20 - len(error_samples))])
    batch.total_count = len(rows)
    _finalize_preflight(batch, error_samples)


def _preflight_monthly_plans(batch: ImportBatch, content: bytes, context: dict):
    try:
        parsed = parse_monthly_plan_workbook(content, context)
    except AppError:
        template = TEMPLATES["monthly-priority-plan"]
        selected_sheet, header_row, detected_mapping, missing_headers, rows = _read_xlsx(content, None, template, None)
        batch.sheet_name = selected_sheet
        batch.header_row = header_row
        batch.mapping_json = detected_mapping
        if missing_headers:
            batch.status = "preflight_failed"
            batch.failure_message = f"缺少必填列：{'、'.join(missing_headers)}"
            batch.summary_json = {"missingHeaders": missing_headers, "errorSamples": []}
            return
        _persist_preflight_rows(batch, "monthly-priority-plan", detected_mapping, rows, context)
        return

    batch.sheet_name = parsed["sheetName"]
    batch.header_row = parsed["headerRow"]
    batch.mapping_json = parsed["mapping"]
    batch.context_json = {**(batch.context_json or {}), "monthlyWorkbook": True, "matrixImport": True}
    seen_keys = set()
    error_samples = []
    for row_number, source, normalized in parsed["rows"]:
        errors = []
        if not normalized.get("module"):
            errors.append({"row": row_number, "field": "module", "column": "模块", "message": "模块不能为空"})
        if not normalized.get("primaryProject"):
            errors.append({"row": row_number, "field": "primaryProject", "column": "一级项目", "message": "一级项目不能为空"})
        if not normalized.get("secondaryPlan"):
            errors.append({"row": row_number, "field": "secondaryPlan", "column": "二级计划", "message": "二级计划不能为空"})
        if not normalized.get("owner"):
            errors.append({"row": row_number, "field": "owner", "column": "担责人", "message": "担责人不能为空"})
        if not normalized.get("period"):
            errors.append({"row": row_number, "field": "period", "column": "归属月份", "message": "归属月份不能为空"})
        if normalized.get("status") not in {"pending", "active", "risk", "completed", "overdue", "cancelled"}:
            errors.append({"row": row_number, "field": "status", "column": "状态", "message": "计划状态无法识别"})
        business_key = "|".join(str(normalized.get(key) or "") for key in ("period", "module", "primaryProject", "secondaryPlan", "owner"))
        if not errors and business_key in seen_keys:
            errors.append({"row": row_number, "field": "businessKey", "column": None, "message": "该业务记录在文件内重复"})
        seen_keys.add(business_key)
        status = "error" if errors else "valid"
        db.session.add(ImportRow(
            batch_id=batch.id, row_number=row_number,
            source_json={key: _json_value(value) for key, value in source.items()},
            normalized_json=normalized, status=status, errors_json=errors,
        ))
        if errors and len(error_samples) < 20:
            error_samples.extend(errors[:max(0, 20 - len(error_samples))])
    batch.total_count = len(parsed["rows"])
    _finalize_preflight(batch, error_samples, {
        "warnings": parsed.get("warnings") or [],
        "format": parsed.get("format"),
        "sheets": parsed.get("sheetName"),
    })


def _preflight_consultation_ledger(batch: ImportBatch, content: bytes, context: dict):
    try:
        parsed = parse_consultation_monthly_workbook(content, context)
    except AppError:
        template = TEMPLATES["consultation-work-ledger"]
        selected_sheet, header_row, detected_mapping, missing_headers, rows = _read_xlsx(content, None, template, None)
        batch.sheet_name = selected_sheet
        batch.header_row = header_row
        batch.mapping_json = detected_mapping
        if missing_headers:
            batch.status = "preflight_failed"
            batch.failure_message = f"缺少必填列：{'、'.join(missing_headers)}"
            batch.summary_json = {"missingHeaders": missing_headers, "errorSamples": []}
            return
        _persist_preflight_rows(batch, "consultation-work-ledger", detected_mapping, rows, context)
        return

    batch.sheet_name = parsed["sheetName"]
    batch.header_row = parsed["headerRow"]
    batch.mapping_json = parsed["mapping"]
    batch.context_json = {**(batch.context_json or {}), "monthlyWorkbook": True, "matrixImport": True}
    seen_keys = set()
    error_samples = []
    for row_number, source, normalized in parsed["rows"]:
        errors = []
        if not normalized.get("content"):
            errors.append({"row": row_number, "field": "content", "column": "咨询内容", "message": "咨询内容不能为空"})
        if not normalized.get("period"):
            errors.append({"row": row_number, "field": "period", "column": "咨询月份", "message": "咨询月份不能为空"})
        if normalized.get("status") not in {"pending", "processing", "supplement", "completed", "void"}:
            errors.append({"row": row_number, "field": "status", "column": "处理状态", "message": "处理状态无法识别"})
        business_key = "|".join(str(normalized.get(key) or "") for key in ("period", "code", "department", "requester", "content"))
        if not errors and business_key in seen_keys:
            errors.append({"row": row_number, "field": "businessKey", "column": None, "message": "该业务记录在文件内重复"})
        seen_keys.add(business_key)
        status = "error" if errors else "valid"
        db.session.add(ImportRow(
            batch_id=batch.id, row_number=row_number,
            source_json={key: _json_value(value) for key, value in source.items()},
            normalized_json=normalized, status=status, errors_json=errors,
        ))
        if errors and len(error_samples) < 20:
            error_samples.extend(errors[:max(0, 20 - len(error_samples))])
    batch.total_count = len(parsed["rows"])
    _finalize_preflight(batch, error_samples, {
        "warnings": parsed.get("warnings") or [],
        "format": parsed.get("format"),
        "sheets": parsed.get("sheetName"),
    })


def _preflight_department_ledger(batch: ImportBatch, content: bytes, context: dict):
    matrix_context = {**context, "matrixImport": True}
    try:
        parsed = parse_department_ledger_matrix(content, matrix_context)
    except AppError:
        # 兼容旧的“一行一月”长表
        template = TEMPLATES["department-management-ledger"]
        selected_sheet, header_row, detected_mapping, missing_headers, rows = _read_xlsx(
            content, None, template, None
        )
        batch.sheet_name = selected_sheet
        batch.header_row = header_row
        batch.mapping_json = detected_mapping
        if missing_headers:
            batch.status = "preflight_failed"
            batch.failure_message = f"缺少必填列：{'、'.join(missing_headers)}"
            batch.summary_json = {"missingHeaders": missing_headers, "errorSamples": []}
            return
        _persist_preflight_rows(batch, "department-management-ledger", detected_mapping, rows, context)
        return

    batch.sheet_name = parsed["sheetName"]
    batch.header_row = parsed["headerRow"]
    batch.mapping_json = {"format": "department-matrix"}
    batch.context_json = {**(batch.context_json or {}), "matrixImport": True}
    seen_keys = set()
    error_samples = []
    for row_number, record, source_rows in parsed["rows"]:
        errors = validate_matrix_record(record, row_number)
        expected_year = context.get("year")
        if expected_year and record.get("year") and str(record["year"]) != str(expected_year):
            errors.append({"row": row_number, "field": "year", "column": "年度",
                           "message": f"年度必须与当前页面年度 {expected_year} 一致"})
        business_key = "|".join(str(record.get(key) or "") for key in ("year", "module", "name", "period"))
        if not errors and business_key in seen_keys:
            errors.append({"row": row_number, "field": "businessKey", "column": None, "message": "该业务记录在文件内重复"})
        seen_keys.add(business_key)
        status = "error" if errors else "valid"
        db.session.add(ImportRow(
            batch_id=batch.id, row_number=row_number,
            source_json={"sourceRows": source_rows, **{key: _json_value(value) for key, value in record.items()}},
            normalized_json=record, status=status, errors_json=errors,
        ))
        if errors and len(error_samples) < 20:
            error_samples.extend(errors[:max(0, 20 - len(error_samples))])
    batch.total_count = len(parsed["rows"])
    _finalize_preflight(batch, error_samples, {"warnings": parsed.get("warnings") or [], "format": "department-matrix"})


def commit_batch(batch: ImportBatch, actor_id: str) -> ImportBatch:
    if batch.status == "committed":
        return batch
    if batch.status != "ready" or batch.error_count:
        raise AppError("IMPORT_NOT_READY", "仅预检全部通过的批次可以确认入库", 409)
    if batch.template_code == "department-management-ledger":
        return _commit_department_ledger(batch, actor_id)
    if batch.template_code == "consultation-work-ledger":
        return _commit_consultations(batch, actor_id)
    if batch.template_code == "monthly-priority-plan":
        return _commit_monthly_plans(batch, actor_id)
    if batch.template_code != "position-risk-detail":
        raise AppError("IMPORT_HANDLER_NOT_AVAILABLE", "该模板尚未配置入库处理器", 422)
    target_version_id = (batch.context_json or {}).get("targetVersionId")
    version = db.session.get(PositionRiskVersion, target_version_id) if target_version_id else None
    if not version:
        version = db.session.scalar(
            db.select(PositionRiskVersion).where(PositionRiskVersion.status == "published")
            .order_by(PositionRiskVersion.published_at.desc())
        )
    if not version:
        raise AppError("POSITION_VERSION_REQUIRED", "请先选择或发布岗位风险配置版本", 422)
    rows = db.session.scalars(
        db.select(ImportRow).where(ImportRow.batch_id == batch.id, ImportRow.status == "valid")
        .order_by(ImportRow.row_number)
    ).all()
    distribution = {"high": 0, "medium": 0, "low": 0}
    for row in rows:
        data = row.normalized_json or {}
        dimensions = {code: data.get(code) for code, _name, _category in DEFAULT_DIMENSIONS}
        evaluation = evaluate_record(version, {
            "id": row.id, "positionName": data.get("positionName"),
            "department": data.get("department"), "dimensions": dimensions,
        })
        level_key = {"高风险": "high", "中风险": "medium"}.get(evaluation["riskLevel"], "low")
        distribution[level_key] += 1
        target = PositionRiskSourceRecord(
            batch_id=batch.id, import_row_id=row.id, version_id=version.id,
            employee_name=data.get("employeeName"), position_name=data["positionName"],
            department=data["department"], dimension_json=dimensions,
            evaluation_json=evaluation, status="active",
        )
        db.session.add(target)
        db.session.flush()
        row.target_id = target.id
        row.status = "committed"
    batch.status = "committed"
    batch.committed_by = actor_id
    batch.committed_at = utcnow()
    batch.summary_json = {
        **(batch.summary_json or {}), "positionVersionId": version.id,
        "riskDistribution": distribution,
    }
    db.session.commit()
    return batch


def _valid_rows(batch: ImportBatch) -> list[ImportRow]:
    return db.session.scalars(db.select(ImportRow).where(
        ImportRow.batch_id == batch.id, ImportRow.status == "valid"
    ).order_by(ImportRow.row_number)).all()


def _commit_department_ledger(batch: ImportBatch, actor_id: str) -> ImportBatch:
    created_metrics = 0
    updated_month_values = 0
    created_month_values = 0
    for row in _valid_rows(batch):
        data = row.normalized_json or {}
        aggregation = {"累计": "sum", "期末值": "latest"}.get(data.get("aggregation"), data.get("aggregation"))
        metric = db.session.scalar(db.select(ManagementMetric).where(
            ManagementMetric.year == data["year"], ManagementMetric.module == data["module"],
            ManagementMetric.name == data["name"],
        ))
        if not metric:
            metric = ManagementMetric(year=data["year"], module=data["module"], name=data["name"],
                annual_target=data["annualTarget"], unit=data.get("unit") or "项", aggregation=aggregation,
                creator_id=actor_id)
            db.session.add(metric); db.session.flush(); created_metrics += 1
        else:
            metric.annual_target = data["annualTarget"]
            metric.unit = data.get("unit") or metric.unit
            metric.aggregation = aggregation or metric.aggregation
            metric.version += 1
        value = db.session.scalar(db.select(ManagementMetricMonthValue).where(
            ManagementMetricMonthValue.metric_id == metric.id,
            ManagementMetricMonthValue.period == data["period"],
        ))
        if value:
            updated_month_values += 1
            value.version += 1
        else:
            value = ManagementMetricMonthValue(metric_id=metric.id, period=data["period"], updated_by=actor_id)
            db.session.add(value)
            created_month_values += 1
        if data.get("planValue") is not None:
            value.plan_value = data.get("planValue")
        if data.get("actualValue") is not None:
            value.actual_value = data.get("actualValue")
        if data.get("note") not in (None, ""):
            value.note = data.get("note") or ""
        if data.get("source") not in (None, ""):
            value.source = data.get("source") or ""
        value.updated_by = actor_id
        db.session.flush(); row.target_id = value.id; row.status = "committed"
    batch.status = "committed"; batch.committed_by = actor_id; batch.committed_at = utcnow()
    batch.summary_json = {**(batch.summary_json or {}), "createdMetrics": created_metrics,
                          "createdMonthValues": created_month_values, "updatedMonthValues": updated_month_values,
                          "savedMonthValues": batch.valid_count}
    db.session.commit()
    return batch


def _commit_consultations(batch: ImportBatch, actor_id: str) -> ImportBatch:
    rows = _valid_rows(batch)
    if (batch.context_json or {}).get("monthlyWorkbook"):
        periods = sorted({(row.normalized_json or {}).get("period") for row in rows if (row.normalized_json or {}).get("period")})
        if periods:
            existing = db.session.scalars(db.select(ManagementConsultation).where(
                ManagementConsultation.period.in_(periods),
                ManagementConsultation.deleted_at.is_(None),
            )).all()
            for item in existing:
                item.deleted_at = utcnow()
                item.updated_by = actor_id
                item.version += 1
    created = updated = 0
    for index, row in enumerate(rows, start=1):
        data = row.normalized_json or {}
        code = data.get("code") or f"ZX{data['period'].replace('-', '')}-{index:03d}-{batch.id[:8]}"
        target = db.session.scalar(db.select(ManagementConsultation).where(ManagementConsultation.registration_code == code))
        if target is None:
            target = ManagementConsultation(registration_code=code, created_by=actor_id)
            db.session.add(target)
            created += 1
        else:
            updated += 1
            target.version = int(target.version or 1) + 1
        target.period = data["period"]
        target.module = data["module"]
        target.department = data["department"]
        target.requester = data["requester"]
        target.content = data["content"]
        target.category = data["category"]
        target.status = data.get("status") or "pending"
        target.handler = data.get("handler")
        target.handling_opinion = data.get("handlingOpinion")
        target.conclusion = data.get("result")
        target.notes = data.get("notes")
        target.source_import_batch_id = batch.id
        target.source_import_row_id = row.id
        target.updated_by = actor_id
        target.deleted_at = None
        db.session.flush()
        row.target_id = target.id
        row.status = "committed"
    batch.status = "committed"; batch.committed_by = actor_id; batch.committed_at = utcnow()
    batch.summary_json = {**(batch.summary_json or {}), "createdConsultations": created, "updatedConsultations": updated}
    db.session.commit()
    return batch


def _commit_monthly_plans(batch: ImportBatch, actor_id: str) -> ImportBatch:
    rows = _valid_rows(batch)
    if (batch.context_json or {}).get("monthlyWorkbook"):
        periods = sorted({(row.normalized_json or {}).get("period") for row in rows if (row.normalized_json or {}).get("period")})
        if periods:
            existing = db.session.scalars(db.select(ManagementMonthlyPlan).where(
                ManagementMonthlyPlan.period.in_(periods),
                ManagementMonthlyPlan.deleted_at.is_(None),
            )).all()
            for item in existing:
                item.deleted_at = utcnow()
                item.updated_by = actor_id
                item.version += 1
    period_counts: dict[str, int] = {}
    created = updated = 0
    for row in rows:
        data = row.normalized_json or {}
        period = data["period"]
        period_counts[period] = period_counts.get(period, 0) + 1
        sequence = int(data.get("sequence") or period_counts[period])
        # 用更长批次后缀降低碰撞；若编码已存在（含软删除）则 upsert 复活，避免唯一键冲突
        code = data.get("code") or f"JH{period.replace('-', '')}-{sequence:03d}-{batch.id[:8]}"
        target = db.session.scalar(db.select(ManagementMonthlyPlan).where(ManagementMonthlyPlan.business_code == code))
        if target is None:
            # 同月同序号的软删除记录优先复用，避免历史软删堆积
            target = db.session.scalar(
                db.select(ManagementMonthlyPlan).where(
                    ManagementMonthlyPlan.period == period,
                    ManagementMonthlyPlan.sequence_no == sequence,
                    ManagementMonthlyPlan.deleted_at.is_not(None),
                ).order_by(ManagementMonthlyPlan.updated_at.desc())
            )
        if target is None:
            target = ManagementMonthlyPlan(business_code=code, created_by=actor_id)
            db.session.add(target)
            created += 1
        else:
            updated += 1
            target.version = int(target.version or 1) + 1
            if target.business_code != code:
                occupied = db.session.scalar(db.select(ManagementMonthlyPlan.id).where(
                    ManagementMonthlyPlan.business_code == code, ManagementMonthlyPlan.id != target.id))
                target.business_code = code if not occupied else f"{code}-{uuid4().hex[:4]}"
        target.period = period
        target.sequence_no = sequence
        target.module = data["module"]
        target.primary_project = data["primaryProject"]
        target.secondary_plan = data["secondaryPlan"]
        target.deliverable = data.get("deliverable") or data["secondaryPlan"]
        target.owner = data["owner"]
        target.collaborators = data.get("collaborators")
        target.start_date = date.fromisoformat(data["startDate"]) if data.get("startDate") else None
        target.end_date = date.fromisoformat(data["endDate"]) if data.get("endDate") else None
        target.status = data.get("status") or "pending"
        target.progress = int(data.get("progress") or 0)
        target.notes = data.get("notes")
        target.support_needed = data.get("supportNeeded")
        target.source_import_batch_id = batch.id
        target.source_import_row_id = row.id
        target.updated_by = actor_id
        target.deleted_at = None
        db.session.flush()
        row.target_id = target.id
        row.status = "committed"
    batch.status = "committed"; batch.committed_by = actor_id; batch.committed_at = utcnow()
    batch.summary_json = {**(batch.summary_json or {}), "createdMonthlyPlans": created, "updatedMonthlyPlans": updated}
    db.session.commit()
    return batch


def rollback_batch(batch: ImportBatch, actor_id: str) -> ImportBatch:
    if batch.status == "rolled_back":
        return batch
    if batch.status != "committed":
        raise AppError("IMPORT_NOT_COMMITTED", "仅已入库批次可以回滚", 409)
    if batch.template_code == "position-risk-detail":
        targets = db.session.scalars(
            db.select(PositionRiskSourceRecord).where(PositionRiskSourceRecord.batch_id == batch.id)
        ).all()
        for target in targets:
            target.status = "rolled_back"
    elif batch.template_code == "consultation-work-ledger":
        targets = db.session.scalars(db.select(ManagementConsultation).where(
            ManagementConsultation.source_import_batch_id == batch.id,
            ManagementConsultation.deleted_at.is_(None))).all()
        for target in targets:
            target.deleted_at = utcnow(); target.version += 1; target.updated_by = actor_id
    elif batch.template_code == "department-management-ledger":
        target_ids = [row.target_id for row in batch.rows if row.target_id]
        values = db.session.scalars(db.select(ManagementMetricMonthValue).where(
            ManagementMetricMonthValue.id.in_(target_ids or [""]))).all()
        for value in values:
            db.session.delete(value)
    elif batch.template_code == "monthly-priority-plan":
        targets = db.session.scalars(db.select(ManagementMonthlyPlan).where(
            ManagementMonthlyPlan.source_import_batch_id == batch.id,
            ManagementMonthlyPlan.deleted_at.is_(None))).all()
        for target in targets:
            target.deleted_at = utcnow(); target.version += 1; target.updated_by = actor_id
    rows = db.session.scalars(db.select(ImportRow).where(ImportRow.batch_id == batch.id)).all()
    for row in rows:
        if row.status == "committed":
            row.status = "rolled_back"
    batch.status = "rolled_back"
    batch.rolled_back_by = actor_id
    batch.rolled_back_at = utcnow()
    db.session.commit()
    return batch
