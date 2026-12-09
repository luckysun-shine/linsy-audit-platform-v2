from __future__ import annotations

import hashlib
import io
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from flask import current_app
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from app.common.errors import AppError
from app.extensions import db
from app.models import (
    AuditIssue, AuditProject, AuditRectification, BizAttachment, ImportBatch, ImportRow,
    SupervisionCase,
)
from app.models.system import utcnow


MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_ROWS = 10_000
MAX_COLUMNS = 120

HEADER_FILL = PatternFill("solid", fgColor="00586D")
HEADER_FONT = Font(color="FFFFFF", bold=True)
THIN = Border(
    left=Side(style="thin", color="D7E5E2"),
    right=Side(style="thin", color="D7E5E2"),
    top=Side(style="thin", color="D7E5E2"),
    bottom=Side(style="thin", color="D7E5E2"),
)

PROJECT_HEADERS = [
    "【项目编码】", "【项目名称】", "项目状态", "关联问题", "【项目负责人】", "【项目成员】",
    "【项目类型】", "【项目等级】", "【项目来源】", "【覆盖部门】", "任务总数", "已完成任务", "问题总数",
    "【立项时间】", "【计划结项时间】", "【项目概述】", "今日", "关联任务", "实际直接挽损", "实际降本挽损",
    "协助部门", "协助挽损分配比例", "父记录",
]
ISSUE_HEADERS = [
    "【问题编码】", "【归属项目】", "【审计项目名称】", "【审计人员】", "【一级风险类型（L1）】",
    "【二级风险类型（L2）】", "【三级风险类型（L3）】", "【涉及一级部门】", "【涉及二级部门】",
    "【问题概要】", "【问题详情】", "【风险等级】", "【问题发现时间】", "损失/不利影响金额（元）",
    "预计可挽损金额（元）", "关联任务", "父记录", "备注",
]
RECTIFICATION_HEADERS = [
    "【任务编码】", "归属项目", "【任务项】", "【涉及业务部门一级】", "【涉及业务部门二级及以下】",
    "【业务整改负责人】", "【整改协同人】", "【审计跟进人】", "【整改导向风险类型】", "风险等级",
    "完成情况说明", "【归属问题】", "【预计完成时间】", "【审计项目名称】", "【实际完成时间】",
    "【整改状态】", "【紧急类型】", "【预计直接挽损金额】", "【预计降本挽损金额】", "【实际直接挽损】",
    "【实际降本挽损】", "备注", "父记录", "挽损月份",
]

AUDIT_SPECS = {
    "projects": {
        "label": "项目", "sheetAliases": ("项目", "审计项目", "项目列表", "🚩项目"),
        "fields": {
            "code": ("项目编码", "项目编号"), "name": ("项目名称",), "status": ("项目状态",),
            "owner": ("项目负责人",), "members": ("项目成员",), "projectType": ("项目类型",),
            "level": ("项目等级",), "source": ("项目来源",), "departments": ("覆盖部门",),
            "startDate": ("立项时间",), "endDate": ("计划结项时间",), "summary": ("项目概述",),
            "directRecovery": ("实际直接挽损",), "costRecovery": ("实际降本挽损",),
            "assistDepartments": ("协助部门",), "assistRatio": ("协助挽损分配比例",),
        },
        "required": ("code", "name", "status"),
    },
    "issues": {
        "label": "问题发现", "sheetAliases": ("问题发现", "问题", "问题列表", "☑️问题发现"),
        "fields": {
            "code": ("问题编码",), "projectCode": ("归属项目",), "projectName": ("审计项目名称",),
            "auditor": ("审计人员",), "riskL1": ("一级风险类型l1", "一级风险类型"),
            "riskL2": ("二级风险类型l2", "二级风险类型"), "riskL3": ("三级风险类型l3", "三级风险类型"),
            "departmentL1": ("涉及一级部门",), "departmentL2": ("涉及二级部门",),
            "summary": ("问题概要",), "detail": ("问题详情",), "risk": ("风险等级",),
            "foundAt": ("问题发现时间",), "loss": ("损失不利影响金额元",),
            "recoverable": ("预计可挽损金额元",), "notes": ("备注",),
        },
        "required": ("code", "projectCode", "summary"),
    },
    "rectifications": {
        "label": "整改任务", "sheetAliases": ("整改任务", "整改", "任务列表", "⏩️整改任务"),
        "fields": {
            "code": ("任务编码",), "projectCode": ("归属项目",), "title": ("任务项",),
            "departmentL1": ("涉及业务部门一级",), "departmentL2": ("涉及业务部门二级及以下",),
            "owner": ("业务整改负责人",), "collaborators": ("整改协同人",), "auditor": ("审计跟进人",),
            "rectificationType": ("整改导向风险类型",), "risk": ("风险等级",),
            "completionNote": ("完成情况说明",), "issueCodes": ("归属问题",), "dueDate": ("预计完成时间",),
            "projectName": ("审计项目名称",), "completedAt": ("实际完成时间",), "status": ("整改状态",),
            "urgency": ("紧急类型",), "expectedDirectRecovery": ("预计直接挽损金额",),
            "expectedCostRecovery": ("预计降本挽损金额",), "actualDirectRecovery": ("实际直接挽损",),
            "actualCostRecovery": ("实际降本挽损",), "notes": ("备注",), "recoveryPeriod": ("挽损月份",),
            "monthlyRecovery": ("本月挽损金额",),
        },
        "required": ("code", "projectCode", "title"),
    },
}


def _style_header(sheet, headers: list[str]) -> None:
    for col, header in enumerate(headers, start=1):
        cell = sheet.cell(1, col, header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN
        sheet.column_dimensions[cell.column_letter].width = 14 if len(header) < 8 else 18
    sheet.row_dimensions[1].height = 28


def build_audit_workbook_template() -> tuple[io.BytesIO, str]:
    workbook = Workbook()
    guide = workbook.active
    guide.title = "填写说明"
    guide["A1"] = "审计项目管理系统导入模板"
    guide["A1"].font = Font(bold=True, size=14, color="00586D")
    guide.append(["1", "模板结构与现用《审计项目管理系统》一致：🚩项目 / ☑️问题发现 / ⏩️整改任务。"])
    guide.append(["2", "带【】字段为业务主字段；关联问题、任务总数等统计列可留空，系统入库时按明细重算。"])
    guide.append(["3", "问题必须填写归属项目编码；整改任务可填写归属问题（多个用逗号分隔）。"])
    guide.append(["4", "项目状态示例：进行中 / 结项；整改状态示例：整改跟进 / 整改闭环；风险等级：H / M / L。"])
    guide.append(["5", "也可直接上传现用《审计项目管理系统.xlsx》，系统会按三张工作表识别并预检。"])
    guide.column_dimensions["A"].width = 6
    guide.column_dimensions["B"].width = 96

    project = workbook.create_sheet("🚩项目")
    _style_header(project, PROJECT_HEADERS)
    project.append([
        "SJ2026-99", "示例专项审计", "进行中", "", "行歌", "凳33", "经营管理审计", "A", "年度计划",
        "财经中心", "", "", "", "2026-11-01", "2026-12-31", "用于导入模板填写示例", "", "", 0, 0, "", "", "",
    ])

    issue = workbook.create_sheet("☑️问题发现")
    _style_header(issue, ISSUE_HEADERS)
    issue.append([
        "SJ2026-9901", "SJ2026-99", "示例专项审计", "行歌", "经营管理", "经营管理-费用管理",
        "经营管理-费用管理-报销真实性", "财经中心", "费用核算组", "费用附件重复使用风险",
        "抽查发现同一附件用于多笔报销，需进一步核实。", "M", "2026-11-10", 12000, 8000, "", "", "",
    ])

    task = workbook.create_sheet("⏩️整改任务")
    _style_header(task, RECTIFICATION_HEADERS)
    task.append([
        "SJ2026-99ZG01", "SJ2026-99", "完善费用附件查重规则并复核历史异常报销", "财经中心", "费用核算组",
        "业务负责人", "协同人", "行歌", "系统整改", "M", "", "SJ2026-9901", "2026-12-15",
        "示例专项审计", "", "整改跟进", "", 8000, 0, "", "", "", "", "",
    ])

    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer, "审计项目管理系统导入模板.xlsx"


def _norm(value) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", str(value or "").casefold())


def _json_value(value):
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def _unique_headers(values: list) -> list[str]:
    totals = Counter(str(value or "").strip() for value in values if str(value or "").strip())
    seen: Counter = Counter()
    result = []
    for index, value in enumerate(values, start=1):
        header = str(value or "").strip() or f"未命名列{index}"
        seen[header] += 1
        result.append(f"{header}#{seen[header]}" if totals[header] > 1 else header)
    return result


def _base_header(value: str) -> str:
    return re.sub(r"#\d+$", "", value)


def _date(value) -> str | None:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip().replace("/", "-").replace(".", "-")
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        return None


def _amount(value) -> str:
    if value in (None, "", "/", "-"):
        return "0"
    text = re.sub(r"[^0-9.\-]", "", str(value).replace(",", ""))
    try:
        return str(Decimal(text or "0"))
    except InvalidOperation:
        return "0"


def _split_codes(value) -> list[str]:
    return [item.strip() for item in re.split(r"[,，、;；\n]", str(value or "")) if item.strip()]


def _sheet_for(workbook, aliases: tuple[str, ...]):
    normalized = {_norm(alias) for alias in aliases}
    for name in workbook.sheetnames:
        if _norm(name) in normalized:
            return workbook[name]
    for name in workbook.sheetnames:
        if any(alias in _norm(name) for alias in normalized):
            return workbook[name]
    return None


def _audit_rows(workbook) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    sheet_summaries = []
    project_codes, issue_codes = set(), set()
    staged: dict[str, list[dict]] = {}
    for entity, spec in AUDIT_SPECS.items():
        sheet = _sheet_for(workbook, spec["sheetAliases"])
        if sheet is None:
            staged[entity] = []
            sheet_summaries.append({"code": entity, "label": spec["label"], "sourceSheet": None, "totalCount": 0, "validCount": 0, "errorCount": 1, "errors": [{"row": 0, "field": "sheet", "message": f"未识别到{spec['label']}工作表"}]})
            continue
        if sheet.max_row > MAX_ROWS + 1 or sheet.max_column > MAX_COLUMNS:
            raise AppError("IMPORT_LIMIT_EXCEEDED", f"{sheet.title} 超出 {MAX_ROWS} 行或 {MAX_COLUMNS} 列限制", 422)
        header_values = [cell.value for cell in sheet[1]]
        headers = _unique_headers(header_values)
        source_by_norm = {}
        for header in headers:
            source_by_norm.setdefault(_norm(_base_header(header)), header)
        mapping = {}
        for target, aliases in spec["fields"].items():
            for alias in aliases:
                if _norm(alias) in source_by_norm:
                    mapping[target] = source_by_norm[_norm(alias)]
                    break
        missing_headers = [field for field in spec["required"] if field not in mapping]
        entity_rows = []
        for excel_row in sheet.iter_rows(min_row=2):
            if not any(cell.value not in (None, "") for cell in excel_row):
                continue
            source = {headers[index]: _json_value(cell.value) for index, cell in enumerate(excel_row) if index < len(headers)}
            normalized = {field: source.get(header) for field, header in mapping.items()}
            identity_fields = {"projects": ("code", "name"), "issues": ("code", "summary"), "rectifications": ("code", "title")}[entity]
            if not any(normalized.get(field) not in (None, "") for field in identity_fields):
                continue
            normalized.update({"entity": entity, "sourceSheet": sheet.title, "sourceRow": excel_row[0].row})
            errors = []
            for field in spec["required"]:
                if normalized.get(field) in (None, ""):
                    errors.append({"row": excel_row[0].row, "field": field, "message": f"{field}不能为空"})
            for field, header in mapping.items():
                cell = excel_row[headers.index(header)]
                if cell.data_type == "f":
                    errors.append({"row": excel_row[0].row, "field": field, "message": "不接受公式单元格，请粘贴为值"})
            for key in ("startDate", "endDate", "foundAt", "dueDate", "completedAt"):
                if key in normalized and normalized.get(key) not in (None, ""):
                    parsed = _date(normalized[key])
                    if not parsed:
                        errors.append({"row": excel_row[0].row, "field": key, "message": "日期格式无法识别"})
                    normalized[key] = parsed
            for key in ("directRecovery", "costRecovery", "loss", "recoverable", "expectedDirectRecovery", "expectedCostRecovery", "actualDirectRecovery", "actualCostRecovery", "monthlyRecovery"):
                if key in normalized:
                    normalized[key] = _amount(normalized[key])
            if entity == "rectifications":
                normalized["issueCodes"] = _split_codes(normalized.get("issueCodes"))
            item = {"entity": entity, "sourceRow": excel_row[0].row, "source": source, "normalized": normalized, "errors": errors}
            entity_rows.append(item)
        staged[entity] = entity_rows
        if entity == "projects":
            project_codes = {str(item["normalized"].get("code") or "").strip() for item in entity_rows}
        if entity == "issues":
            issue_codes = {str(item["normalized"].get("code") or "").strip() for item in entity_rows}
        seen = set()
        for item in entity_rows:
            code = str(item["normalized"].get("code") or "").strip()
            if code and code in seen:
                item["errors"].append({"row": item["sourceRow"], "field": "code", "message": "编码在文件内重复"})
            seen.add(code)
        sheet_summaries.append({"code": entity, "label": spec["label"], "sourceSheet": sheet.title, "headerRow": 1, "mapping": mapping, "missingHeaders": missing_headers, "totalCount": len(entity_rows)})
    for entity in ("issues", "rectifications"):
        for item in staged.get(entity, []):
            project_code = str(item["normalized"].get("projectCode") or "").strip()
            if project_code and project_code not in project_codes:
                item["errors"].append({"row": item["sourceRow"], "field": "projectCode", "message": f"归属项目 {project_code} 不存在"})
    for item in staged.get("rectifications", []):
        for code in item["normalized"].get("issueCodes") or []:
            if code not in issue_codes:
                item["errors"].append({"row": item["sourceRow"], "field": "issueCodes", "message": f"关联问题 {code} 不存在"})
    for entity in AUDIT_SPECS:
        rows.extend(staged.get(entity, []))
    for summary in sheet_summaries:
        entity_rows = staged.get(summary["code"], [])
        summary["validCount"] = sum(not item["errors"] for item in entity_rows)
        summary["errorCount"] = sum(len(item["errors"]) for item in entity_rows) + len(summary.get("missingHeaders") or [])
        summary["errors"] = [error for item in entity_rows for error in item["errors"]][:100]
    return rows, {"sheets": sheet_summaries, "entityCounts": {entity: len(staged.get(entity, [])) for entity in AUDIT_SPECS}}


def _case_rows(workbook) -> tuple[list[dict], dict]:
    sheet = workbook[workbook.sheetnames[0]]
    if sheet.max_row > MAX_ROWS + 1 or sheet.max_column > MAX_COLUMNS:
        raise AppError("IMPORT_LIMIT_EXCEEDED", f"案件工作表超出 {MAX_ROWS} 行或 {MAX_COLUMNS} 列限制", 422)
    headers = _unique_headers([cell.value for cell in sheet[1]])
    required = {"案件编码", "案件名称"}
    available = {_base_header(header) for header in headers}
    missing = sorted(required - available)
    rows = []
    for excel_row in sheet.iter_rows(min_row=2):
        if not any(cell.value not in (None, "") for cell in excel_row):
            continue
        source = {headers[index]: _json_value(cell.value) for index, cell in enumerate(excel_row) if index < len(headers)}
        normalized = {
            "entity": "caseRow", "sourceSheet": sheet.title, "sourceRow": excel_row[0].row,
            "caseCode": source.get("案件编码"), "caseName": source.get("案件名称"), "status": source.get("案件状态"),
        }
        errors = []
        for field, label in (("caseCode", "案件编码"), ("caseName", "案件名称")):
            if normalized[field] in (None, ""):
                errors.append({"row": excel_row[0].row, "field": field, "message": f"{label}不能为空"})
        for header in ("案件编码", "案件名称"):
            if header in headers and excel_row[headers.index(header)].data_type == "f":
                errors.append({"row": excel_row[0].row, "field": header, "message": "关键字段不接受公式"})
        rows.append({"entity": "caseRow", "sourceRow": excel_row[0].row, "source": source, "normalized": normalized, "errors": errors})
    case_codes = {str(item["normalized"].get("caseCode") or "").strip() for item in rows if item["normalized"].get("caseCode")}
    return rows, {
        "sheets": [{"code": "cases", "label": "监察案件", "sourceSheet": sheet.title, "headerRow": 1,
                    "totalCount": len(rows), "validCount": sum(not item["errors"] for item in rows),
                    "errorCount": sum(len(item["errors"]) for item in rows), "missingHeaders": missing,
                    "duplicateHeaders": [name for name, count in Counter(_base_header(h) for h in headers).items() if count > 1]}],
        "caseCount": len(case_codes), "physicalRowCount": len(rows), "columnCount": len(headers),
    }


def _save_attachment(batch_id: str, content: bytes, filename: str, mime_type: str, actor_id: str) -> BizAttachment:
    suffix = Path(filename).suffix.lower()
    storage_key = f"imports/{batch_id}/{uuid4().hex}{suffix}"
    root = Path(current_app.config["UPLOAD_ROOT"]).resolve()
    target = (root / storage_key).resolve()
    if root not in target.parents:
        raise AppError("INVALID_FILE_PATH", "导入文件路径无效", 400)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    attachment = BizAttachment(
        business_type="business_workbook_import", business_id=batch_id, original_name=filename,
        storage_key=storage_key, mime_type=mime_type or "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        size=len(content), sha256=hashlib.sha256(content).hexdigest(), uploader_id=actor_id,
    )
    db.session.add(attachment)
    db.session.flush()
    return attachment


def preflight_business_workbook(file, actor_id: str, kind: str) -> ImportBatch:
    filename = Path((file.filename or "").replace("\\", "/")).name.strip()
    if Path(filename).suffix.lower() != ".xlsx":
        raise AppError("UNSUPPORTED_FILE_TYPE", "仅支持 .xlsx 文件", 415)
    content = file.read(MAX_FILE_SIZE + 1)
    if not content:
        raise AppError("EMPTY_IMPORT_FILE", "导入文件为空", 422)
    if len(content) > MAX_FILE_SIZE:
        raise AppError("IMPORT_FILE_TOO_LARGE", "导入文件不能超过 20 MB", 413)
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=False)
    except Exception as error:
        raise AppError("INVALID_EXCEL_FILE", "Excel 文件无法读取或已损坏", 422) from error
    if not workbook.sheetnames:
        raise AppError("EMPTY_WORKBOOK", "工作簿不包含工作表", 422)
    batch_id = str(uuid4())
    attachment = _save_attachment(batch_id, content, filename, file.mimetype, actor_id)
    template_code = "audit-workbook" if kind == "audit" else "supervision-case-workbook"
    batch = ImportBatch(
        id=batch_id, template_code=template_code, template_version="1.0", status="uploaded",
        original_name=filename, file_sha256=hashlib.sha256(content).hexdigest(), attachment_id=attachment.id,
        creator_id=actor_id, context_json={"importMode": "upsert"},
    )
    db.session.add(batch)
    db.session.flush()
    rows, summary = _audit_rows(workbook) if kind == "audit" else _case_rows(workbook)
    sequence = 0
    error_samples = []
    for item in rows:
        sequence += 1
        status = "error" if item["errors"] else "valid"
        row = ImportRow(
            batch_id=batch.id, row_number=sequence, source_json=item["source"],
            normalized_json=item["normalized"], status=status, errors_json=item["errors"],
        )
        db.session.add(row)
        error_samples.extend(item["errors"][: max(0, 100 - len(error_samples))])
    batch.total_count = len(rows)
    batch.error_count = sum(bool(item["errors"]) for item in rows)
    batch.valid_count = batch.total_count - batch.error_count
    structural_errors = sum(len(sheet.get("missingHeaders") or []) for sheet in summary["sheets"])
    batch.status = "ready" if batch.total_count and not batch.error_count and not structural_errors else "preflight_failed"
    batch.failure_message = None if batch.status == "ready" else f"{batch.error_count + structural_errors} 项数据或结构问题未通过校验"
    batch.summary_json = {**summary, "errorSamples": error_samples, "structuralErrorCount": structural_errors}
    db.session.commit()
    return batch


def _valid_rows(batch: ImportBatch, entity: str | None = None) -> list[ImportRow]:
    rows = db.session.scalars(db.select(ImportRow).where(
        ImportRow.batch_id == batch.id, ImportRow.status == "valid"
    ).order_by(ImportRow.row_number)).all()
    return [row for row in rows if entity is None or (row.normalized_json or {}).get("entity") == entity]


def _as_date(value):
    return date.fromisoformat(value) if value else None


def _decimal(value) -> Decimal:
    return Decimal(_amount(value))


def _integer(value) -> int:
    try:
        return int(Decimal(_amount(value)))
    except (InvalidOperation, ValueError):
        return 0


def _index_by_code(model, codes: list[str]) -> dict[str, object]:
    items = db.session.scalars(db.select(model).where(model.code.in_(codes or [""]))).all()
    return {item.code: item for item in items}


def commit_audit_workbook(batch: ImportBatch, actor_id: str) -> ImportBatch:
    if batch.status == "committed":
        return batch
    if batch.template_code != "audit-workbook" or batch.status != "ready":
        raise AppError("IMPORT_NOT_READY", "审计工作簿尚未通过预检", 409)
    rows_by_entity = {entity: _valid_rows(batch, entity) for entity in AUDIT_SPECS}
    saved = {"projects": 0, "issues": 0, "rectifications": 0}
    created = {"projects": 0, "issues": 0, "rectifications": 0}
    updated = {"projects": 0, "issues": 0, "rectifications": 0}

    project_codes = [str((row.normalized_json or {}).get("code") or "") for row in rows_by_entity["projects"]]
    related_project_codes = [
        str((row.normalized_json or {}).get("projectCode") or "")
        for entity in ("issues", "rectifications")
        for row in rows_by_entity[entity]
    ]
    projects = _index_by_code(AuditProject, sorted({*project_codes, *related_project_codes} - {""}))
    for row in rows_by_entity["projects"]:
        data = row.normalized_json or {}
        code = str(data["code"])
        target = projects.get(code)
        if target is None:
            target = AuditProject(code=code, name=data["name"], created_by=actor_id,
                                  source_import_batch_id=batch.id, source_import_row_id=row.id, raw_json={})
            db.session.add(target)
            created["projects"] += 1
        else:
            updated["projects"] += 1
        target.name = data["name"]
        target.status = data.get("status") or target.status or "进行中"
        target.owner = data.get("owner")
        target.members = data.get("members")
        target.project_type = data.get("projectType")
        target.level = data.get("level")
        target.source = data.get("source")
        target.departments = data.get("departments")
        target.start_date = _as_date(data.get("startDate"))
        target.planned_end_date = _as_date(data.get("endDate"))
        target.summary = data.get("summary")
        target.direct_recovery = _decimal(data.get("directRecovery"))
        target.cost_recovery = _decimal(data.get("costRecovery"))
        target.raw_json = row.source_json or {}
        db.session.flush()
        projects[target.code] = target
        row.target_id = target.id
        row.status = "committed"
        saved["projects"] += 1

    issues = _index_by_code(AuditIssue, [str((row.normalized_json or {}).get("code") or "") for row in rows_by_entity["issues"]])
    for row in rows_by_entity["issues"]:
        data = row.normalized_json or {}
        project = projects.get(str(data["projectCode"]))
        if project is None:
            raise AppError("AUDIT_PROJECT_NOT_FOUND", f"归属项目 {data['projectCode']} 不存在", 404)
        code = str(data["code"])
        target = issues.get(code)
        if target is None:
            target = AuditIssue(code=code, project_id=project.id, project_code=project.code, summary=data["summary"],
                                created_by=actor_id, source_import_batch_id=batch.id, source_import_row_id=row.id, raw_json={})
            db.session.add(target)
            created["issues"] += 1
        else:
            updated["issues"] += 1
        target.project_id = project.id
        target.project_code = project.code
        target.project_name = data.get("projectName") or project.name
        target.auditor = data.get("auditor")
        target.risk_l1 = data.get("riskL1")
        target.risk_l2 = data.get("riskL2")
        target.risk_l3 = data.get("riskL3")
        target.department_l1 = data.get("departmentL1")
        target.department_l2 = data.get("departmentL2")
        target.summary = data["summary"]
        target.detail = data.get("detail")
        target.risk_level = data.get("risk")
        target.found_at = _as_date(data.get("foundAt"))
        target.loss_amount = _decimal(data.get("loss"))
        target.recoverable_amount = _decimal(data.get("recoverable"))
        target.raw_json = row.source_json or {}
        db.session.flush()
        row.target_id = target.id
        row.status = "committed"
        saved["issues"] += 1

    tasks = _index_by_code(AuditRectification, [str((row.normalized_json or {}).get("code") or "") for row in rows_by_entity["rectifications"]])
    for row in rows_by_entity["rectifications"]:
        data = row.normalized_json or {}
        project = projects.get(str(data["projectCode"]))
        if project is None:
            raise AppError("AUDIT_PROJECT_NOT_FOUND", f"归属项目 {data['projectCode']} 不存在", 404)
        code = str(data["code"])
        target = tasks.get(code)
        if target is None:
            target = AuditRectification(
                code=code, project_id=project.id, project_code=project.code, title=data["title"],
                status=data.get("status") or "待开始", created_by=actor_id,
                source_import_batch_id=batch.id, source_import_row_id=row.id, raw_json={}, issue_codes_json=[],
            )
            db.session.add(target)
            created["rectifications"] += 1
        else:
            updated["rectifications"] += 1
        target.project_id = project.id
        target.project_code = project.code
        target.project_name = data.get("projectName") or project.name
        target.title = data["title"]
        target.department_l1 = data.get("departmentL1")
        target.department_l2 = data.get("departmentL2")
        target.owner = data.get("owner")
        target.collaborators = data.get("collaborators")
        target.auditor = data.get("auditor")
        target.rectification_type = data.get("rectificationType")
        target.risk_level = data.get("risk")
        target.completion_note = data.get("completionNote")
        target.issue_codes_json = data.get("issueCodes") or []
        target.due_date = _as_date(data.get("dueDate"))
        target.completed_at = _as_date(data.get("completedAt"))
        target.status = data.get("status") or target.status or "待开始"
        target.urgency = data.get("urgency")
        target.expected_direct_recovery = _decimal(data.get("expectedDirectRecovery"))
        target.expected_cost_recovery = _decimal(data.get("expectedCostRecovery"))
        target.actual_direct_recovery = _decimal(data.get("actualDirectRecovery"))
        target.actual_cost_recovery = _decimal(data.get("actualCostRecovery"))
        target.recovery_period = data.get("recoveryPeriod")
        target.monthly_recovery = _decimal(data.get("monthlyRecovery"))
        target.notes = data.get("notes")
        target.raw_json = row.source_json or {}
        db.session.flush()
        row.target_id = target.id
        row.status = "committed"
        saved["rectifications"] += 1

    batch.status = "committed"
    batch.committed_by = actor_id
    batch.committed_at = utcnow()
    batch.context_json = {**(batch.context_json or {}), "importMode": "upsert"}
    batch.summary_json = {**(batch.summary_json or {}), "saved": saved, "created": created, "updated": updated}
    db.session.commit()
    return batch


def _first(rows: list[ImportRow], key: str, default=None):
    for row in rows:
        value = (row.source_json or {}).get(key)
        if value not in (None, ""):
            return value
    return default


def _append_unique(items: list[dict], value: dict, keys: tuple[str, ...]):
    if not any(value.get(key) not in (None, "") for key in keys):
        return
    marker = tuple(str(value.get(key) or "").strip() for key in keys)
    if marker not in {tuple(str(item.get(key) or "").strip() for key in keys) for item in items}:
        items.append(value)


def commit_supervision_workbook(batch: ImportBatch, actor_id: str) -> ImportBatch:
    if batch.status == "committed":
        return batch
    if batch.template_code != "supervision-case-workbook" or batch.status != "ready":
        raise AppError("IMPORT_NOT_READY", "监察案件工作簿尚未通过预检", 409)
    grouped: dict[str, list[ImportRow]] = defaultdict(list)
    for row in _valid_rows(batch, "caseRow"):
        grouped[str((row.normalized_json or {}).get("caseCode") or "").strip()].append(row)
    existing = db.session.scalars(db.select(SupervisionCase.code).where(SupervisionCase.code.in_(list(grouped) or [""]))).all()
    if existing:
        raise AppError("IMPORT_TARGET_EXISTS", "目标库已存在相同案件编码，请先处理重复记录", 409, sorted(existing)[:100])
    for code, rows in grouped.items():
        objects, risks, penalties, documents, activities = [], [], [], [], []
        for row in rows:
            source = row.source_json or {}
            _append_unique(objects, {"type": "员工", "name": source.get("员工姓名"), "employeeNo": source.get("员工工号"), "department": source.get("所在部门"), "position": source.get("岗位"), "risk": source.get("是否存在风险") == "是"}, ("name", "employeeNo"))
            _append_unique(objects, {"type": "员工", "name": source.get("员工姓名#2"), "employeeNo": source.get("工号"), "supervisor": source.get("直接主管"), "risk": source.get("是否存在风险") == "是"}, ("name", "employeeNo"))
            _append_unique(objects, {"type": "合作商", "name": source.get("合作商名称"), "category": source.get("合作商类别"), "risk": source.get("是否存在风险") == "是"}, ("type", "name"))
            _append_unique(objects, {"type": "合作商", "name": source.get("合作商名称#2"), "category": source.get("合作商类别"), "risk": source.get("是否处罚") == "是"}, ("type", "name"))
            _append_unique(risks, {"code": source.get("风险编码"), "type": source.get("风险类型"), "urgent": source.get("是否重要紧急") == "是", "date": _date(source.get("发生日期")), "attribute": source.get("风险属性"), "description": source.get("问题描述"), "category": source.get("风险整改分类"), "dueDate": _date(source.get("预计完成日期")), "action": source.get("整改建议"), "status": source.get("风险状态"), "completedAt": _date(source.get("实际完成日期")), "department": source.get("涉及二级部门")}, ("code", "description"))
            _append_unique(penalties, {"name": source.get("处罚对象"), "type": source.get("实际处罚类型") or source.get("处罚类型"), "suggestion": source.get("行政处罚建议"), "actual": source.get("实际行政处罚"), "amount": _amount(source.get("处罚金额（元）")), "status": source.get("状态")}, ("name", "type", "actual"))
            _append_unique(documents, {"type": source.get("单据类型"), "no": source.get("单号"), "status": source.get("状态"), "name": source.get("实例标题"), "category": "审批单据", "version": 1}, ("type", "no"))
            _append_unique(activities, {"title": source.get("单据类型") or "案件数据导入", "content": source.get("状态") or "已导入", "user": source.get("提交人"), "time": source.get("修改时间") or source.get("创建时间")}, ("title", "time", "user"))
        first = rows[0]
        target = SupervisionCase(
            code=code, name=str(_first(rows, "案件名称") or code), source=_first(rows, "案件来源"), nature=_first(rows, "案件性质"),
            case_type=_first(rows, "案件类型"), investigation_line=_first(rows, "调查线分类"), lead=_first(rows, "案件主办人"),
            assistants=_first(rows, "案件协办人"), accepted_at=_as_date(_date(_first(rows, "案件受理日期"))), description=_first(rows, "案件描述"),
            department=_first(rows, "案件涉及二级部门"), status=_first(rows, "案件状态", "调查中"), closed_at=_as_date(_date(_first(rows, "内部结案日期"))),
            has_risk=_first(rows, "是否存在风险") == "是", source_detail=_first(rows, "案件来源详情"), conclusion=_first(rows, "调查结论"),
            suggestion=_first(rows, "监察建议"), penalty_amount=sum((_decimal((row.source_json or {}).get("处罚金额（元）")) for row in rows), Decimal("0")),
            recovery_amount=sum((_decimal((row.source_json or {}).get("挽损金额（元）")) for row in rows), Decimal("0")),
            cost_reduction_amount=sum((_decimal((row.source_json or {}).get("降本金额（元）")) for row in rows), Decimal("0")),
            direct_people=max((_integer((row.source_json or {}).get("直接处罚人数")) for row in rows), default=0),
            accountability_people=max((_integer((row.source_json or {}).get("追责人数")) for row in rows), default=0),
            objects_json=objects, risks_json=risks, penalties_json=penalties, documents_json=documents, activities_json=activities,
            raw_header_json=first.source_json, source_import_batch_id=batch.id, source_import_row_id=first.id, created_by=actor_id,
        )
        db.session.add(target); db.session.flush()
        for row in rows:
            row.target_id = target.id; row.status = "committed"
    batch.status = "committed"; batch.committed_by = actor_id; batch.committed_at = utcnow()
    batch.summary_json = {**(batch.summary_json or {}), "savedCases": len(grouped)}
    db.session.commit()
    return batch


def rollback_business_workbook(batch: ImportBatch, actor_id: str) -> ImportBatch:
    if batch.status == "rolled_back":
        return batch
    if batch.status != "committed":
        raise AppError("IMPORT_NOT_COMMITTED", "仅已入库批次可以回滚", 409)
    if batch.template_code == "audit-workbook":
        for model in (AuditRectification, AuditIssue, AuditProject):
            for target in db.session.scalars(db.select(model).where(model.source_import_batch_id == batch.id)).all():
                db.session.delete(target)
    elif batch.template_code == "supervision-case-workbook":
        for target in db.session.scalars(db.select(SupervisionCase).where(SupervisionCase.source_import_batch_id == batch.id)).all():
            db.session.delete(target)
    else:
        raise AppError("IMPORT_HANDLER_NOT_AVAILABLE", "该导入批次不属于审计或监察模块", 422)
    for row in db.session.scalars(db.select(ImportRow).where(ImportRow.batch_id == batch.id)).all():
        row.status = "rolled_back"; row.target_id = None
    batch.status = "rolled_back"; batch.rolled_back_by = actor_id; batch.rolled_back_at = utcnow()
    db.session.commit()
    return batch
