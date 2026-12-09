"""全员差旅监管台账与合规看板 API。"""

from __future__ import annotations

from flask import Blueprint, request, send_file

from app.common.errors import AppError
from app.common.response import success
from app.common.security import permission_required
from app.services.travel_compliance import TravelComplianceAnalysisService, TravelComplianceReport

travel_compliance_bp = Blueprint("travel_compliance", __name__)


def _parse_ledger_filters(source: dict) -> dict:
    date_range = source.get("dateRange")
    if isinstance(date_range, str):
        import json

        try:
            date_range = json.loads(date_range)
        except json.JSONDecodeError:
            date_range = None
    if not date_range:
        start_date = (source.get("dateStart") or "").strip()
        end_date = (source.get("dateEnd") or "").strip()
        if start_date or end_date:
            date_range = [start_date or None, end_date or None]
    return {
        "dateRange": date_range,
        "dateStart": (source.get("dateStart") or "").strip(),
        "dateEnd": (source.get("dateEnd") or "").strip(),
        "applyNo": (source.get("applyNo") or "").strip(),
        "applicant": (source.get("applicant") or "").strip(),
        "empNo": (source.get("empNo") or "").strip(),
        "deptName": (source.get("deptName") or "").strip(),
        "applyStatus": (source.get("applyStatus") or "").strip(),
        "complianceType": (source.get("complianceType") or "").strip(),
        "ruleCode": (source.get("ruleCode") or "").strip(),
        "riskLevel": (source.get("riskLevel") or "").strip(),
    }


def _parse_board_filters(source: dict) -> dict:
    keys = (
        "dateStart",
        "dateEnd",
        "range",
        "deptName",
        "riskLevel",
        "category",
        "ruleCode",
        "month",
        "drillDept",
        "empK",
        "keyword",
        "sort",
        "page",
        "pageSize",
    )
    return {key: (source.get(key) or "").strip() for key in keys}


@travel_compliance_bp.get("/ledger")
@permission_required("reports:run:execute")
def query_ledger():
    filters = _parse_ledger_filters(request.args.to_dict())
    result = TravelComplianceReport().query(filters, limit=100)
    return success(
        {
            "list": result.get("list") or [],
            "total": result.get("total") or 0,
            "hasMore": bool(result.get("hasMore")),
            "batchMeta": result.get("batchMeta") or {},
            "tip": result.get("tip") or "",
        },
        result.get("tip") or "查询成功",
    )


@travel_compliance_bp.get("/trip/<trip_id>")
@permission_required("reports:run:execute")
def trip_detail(trip_id: str):
    payload = TravelComplianceReport().get_trip_detail(trip_id)
    if not payload:
        raise AppError("NOT_FOUND", "未找到该行程", 404)
    return success(payload)


@travel_compliance_bp.get("/export")
@permission_required("reports:run:execute")
def export_ledger():
    filters = _parse_ledger_filters(request.args.to_dict())
    export_format = (request.args.get("format") or "excel").strip().lower()
    if export_format not in {"excel", "xlsx", "csv"}:
        raise AppError("VALIDATION_ERROR", "仅支持 excel / csv 导出", 422)
    if export_format == "xlsx":
        export_format = "excel"
    try:
        buffer, filename, mime = TravelComplianceReport().export_file(filters, export_format)
    except Exception as exc:  # noqa: BLE001 - surface DB/export failures to clients
        raise AppError("EXPORT_FAILED", f"导出失败：{exc}", 500) from exc
    return send_file(buffer, mimetype=mime, as_attachment=True, download_name=filename)


@travel_compliance_bp.get("/analysis")
@permission_required("reports:run:execute")
def analysis_board():
    source = request.args.to_dict()
    filters = _parse_board_filters(source)
    force = (source.get("force") or "").strip().lower() in {"1", "true", "yes"}
    try:
        payload = TravelComplianceAnalysisService().get_board(filters, force=force)
    except Exception as exc:  # noqa: BLE001
        raise AppError("QUERY_FAILED", f"获取差旅合规看板失败：{exc}", 500) from exc
    return success(payload)


@travel_compliance_bp.get("/findings")
@permission_required("reports:run:execute")
def findings_list():
    filters = _parse_board_filters(request.args.to_dict())
    try:
        payload = TravelComplianceAnalysisService().list_findings(filters)
    except Exception as exc:  # noqa: BLE001
        raise AppError("QUERY_FAILED", f"获取差旅异常清单失败：{exc}", 500) from exc
    return success(payload)


@travel_compliance_bp.get("/finding/<finding_id>")
@permission_required("reports:run:execute")
def finding_detail(finding_id: str):
    payload = TravelComplianceAnalysisService().finding_detail(finding_id)
    if not payload:
        raise AppError("NOT_FOUND", "未找到该异常", 404)
    return success(payload)


@travel_compliance_bp.get("/employee/<emp_k>")
@permission_required("reports:run:execute")
def employee_profile(emp_k: str):
    payload = TravelComplianceAnalysisService().employee_profile(emp_k)
    if not payload:
        raise AppError("NOT_FOUND", "该员工暂无差旅异常", 404)
    return success(payload)
