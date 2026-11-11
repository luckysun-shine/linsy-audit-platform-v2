from __future__ import annotations

import time

from flask import Blueprint, request

from app.common.audit import write_operation
from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.extensions import db
from app.models import WeeklyAnalysisRevision, WeeklyMailSetting, WeeklyReport, WeeklySyncBatch
from app.models.system import utcnow
from app.services.parameter_store import decode_value, encode_value
from app.services.weekly_ai_analysis import WeeklyAIError, analyse_weekly_report, test_ai_connection
from app.services.weekly_mail_connector import (
    WeeklyMailError, connect, error_message, list_folders, mask_account, safe_close,
    sync_weekly_messages, validate_config,
)


weekly_reports_bp = Blueprint("weekly_reports", __name__)


def _setting(user_id: str, create: bool = False) -> WeeklyMailSetting | None:
    item = db.session.scalar(db.select(WeeklyMailSetting).where(WeeklyMailSetting.owner_id == user_id))
    if not item and create:
        item = WeeklyMailSetting(owner_id=user_id)
        db.session.add(item)
        db.session.flush()
    return item


def _secret(payload: str | None) -> str:
    return str(decode_value(payload, True) or "") if payload else ""


def _mail_config(item: WeeklyMailSetting, overrides: dict | None = None) -> dict:
    source = overrides or {}
    password = source.get("password") or _secret(item.mail_password_payload)
    return validate_config({
        "host": source.get("host", item.mail_host), "port": source.get("port", item.mail_port),
        "security": source.get("security", item.mail_security), "account": source.get("account", item.mail_account),
        "password": password, "folder": source.get("folder", item.mail_folder),
    })


def _ai_config(item: WeeklyMailSetting, overrides: dict | None = None) -> dict:
    source = overrides or {}
    return {
        "baseUrl": source.get("baseUrl", item.ai_base_url),
        "model": source.get("model", item.ai_model),
        "apiKey": source.get("apiKey") or _secret(item.ai_key_payload),
        "timeout": source.get("timeout", item.ai_timeout),
    }


def _keywords(value: str) -> list[str]:
    return [part.strip() for part in str(value or "").replace("｜", "|").split("|") if part.strip()]


def _connector_error(exc: Exception) -> AppError:
    status, message = error_message(exc)
    return AppError("WEEKLY_MAIL_ERROR", message, status)


def _analysis_payload(item: WeeklyReport) -> dict:
    return {
        "summary": item.summary or "", "metrics": item.metrics_json or [],
        "completed": item.completed_json or [], "nextPlan": item.next_plan_json or [],
        "risks": item.risks_json or [], "coordination": item.coordination_json or [],
        "riskCount": item.risk_count, "riskLevel": item.risk_level,
        "analysisSource": item.analysis_source, "analysisModel": item.analysis_model or "",
    }


def _apply_analysis(item: WeeklyReport, analysis: dict, user_id: str, source: str = "ai") -> None:
    item.summary = str(analysis.get("summary") or "")
    item.metrics_json = analysis.get("metrics") or []
    item.completed_json = analysis.get("completed") or []
    item.next_plan_json = analysis.get("nextPlan") or []
    item.risks_json = analysis.get("risks") or []
    item.coordination_json = analysis.get("coordination") or []
    item.risk_count = int(analysis.get("riskCount") or len(item.risks_json))
    item.risk_level = str(analysis.get("riskLevel") or "low")
    item.analysis_source = str(analysis.get("analysisSource") or source)
    item.analysis_model = str(analysis.get("analysisModel") or "")
    item.review_status = "pending" if source == "ai" else item.review_status
    item.version += 1
    revision_no = max((revision.revision_no for revision in item.revisions), default=0) + 1
    db.session.add(WeeklyAnalysisRevision(
        report=item, revision_no=revision_no, source=source, model=item.analysis_model,
        result_json=_analysis_payload(item), created_by=user_id,
    ))


@weekly_reports_bp.get("/settings")
@permission_required("management:weekly:read")
def get_settings():
    user = current_user()
    item = _setting(user.id)
    return success(item.to_dict() if item else None)


@weekly_reports_bp.put("/settings")
@permission_required("management:weekly:write")
def save_settings():
    user = current_user()
    item = _setting(user.id, True)
    data = request.get_json(silent=True) or {}
    mail = data.get("mail") if isinstance(data.get("mail"), dict) else data
    ai = data.get("ai") if isinstance(data.get("ai"), dict) else {}
    security = str(mail.get("security", item.mail_security)).lower()
    port = int(mail.get("port", item.mail_port))
    limit = int(mail.get("limit", item.sync_limit))
    timeout = int(ai.get("timeout", item.ai_timeout))
    if security not in {"ssl", "starttls"} or not 1 <= port <= 65535:
        raise AppError("VALIDATION_ERROR", "邮箱安全方式或端口无效", 422)
    if not 1 <= limit <= 50 or not 10 <= timeout <= 180:
        raise AppError("VALIDATION_ERROR", "同步数量应为 1—50，AI 超时应为 10—180 秒", 422)
    item.mail_host = str(mail.get("host", item.mail_host)).strip()
    item.mail_port, item.mail_security = port, security
    item.mail_account = str(mail.get("account", item.mail_account)).strip()
    item.mail_folder = str(mail.get("folder", item.mail_folder)).strip() or "INBOX"
    item.include_sent = bool(mail.get("includeSent", item.include_sent))
    item.subject_keywords = str(mail.get("subjectKeywords", item.subject_keywords)).strip()
    item.sync_limit = limit
    if mail.get("password"):
        item.mail_password_payload = encode_value(str(mail["password"]), True)
    item.ai_base_url = str(ai.get("baseUrl", item.ai_base_url)).strip().rstrip("/")
    item.ai_model = str(ai.get("model", item.ai_model)).strip()
    item.ai_timeout = timeout
    if ai.get("apiKey"):
        item.ai_key_payload = encode_value(str(ai["apiKey"]), True)
    item.status = "configured" if item.mail_host and item.mail_account and item.mail_password_payload else "unconfigured"
    write_operation(user.id, "update", "weekly_mail_setting", item.id)
    db.session.commit()
    return success(item.to_dict(), "周报连接设置已保存")


@weekly_reports_bp.post("/connection-test")
@permission_required("management:weekly:write")
def connection_test():
    user = current_user()
    item = _setting(user.id, True)
    client = None
    try:
        payload = request.get_json(silent=True) or {}
        config = _mail_config(item, payload.get("mail") if isinstance(payload.get("mail"), dict) else payload)
        started = time.perf_counter()
        client = connect(config)
        status, rows = client.select(config["folder"], readonly=True)
        if status != "OK":
            raise WeeklyMailError(f'无法以只读方式打开邮箱文件夹：{config["folder"]}')
        folders = list_folders(client, config["folder"])
        item.last_tested_at, item.status = utcnow(), "connected"
        db.session.commit()
        return success({
            "server": config["host"], "port": config["port"], "security": config["security"],
            "account": mask_account(config["account"]), "folder": config["folder"],
            "messageCount": int(rows[0] or 0), "latencyMs": round((time.perf_counter() - started) * 1000),
            "folders": [{"name": row.name, "label": row.display_name, "kind": row.kind} for row in folders if row.selectable],
            "sentFolderDetected": any(row.kind == "sent" and row.selectable for row in folders),
        }, "邮箱连接测试成功")
    except Exception as exc:
        db.session.rollback()
        raise _connector_error(exc) from exc
    finally:
        safe_close(client)


@weekly_reports_bp.post("/sync")
@permission_required("management:weekly:write")
def sync_reports():
    user = current_user()
    item = _setting(user.id)
    if not item:
        raise AppError("WEEKLY_SETTING_REQUIRED", "请先保存周报邮箱连接设置", 422)
    batch = WeeklySyncBatch(setting_id=item.id, status="running", started_at=utcnow(), created_by=user.id)
    db.session.add(batch)
    db.session.commit()
    client = None
    try:
        config = _mail_config(item)
        client = connect(config)
        result = sync_weekly_messages(client, item.mail_folder, item.include_sent, _keywords(item.subject_keywords), item.sync_limit)
        created_count = updated_count = 0
        for source in result["reports"]:
            report = db.session.scalar(db.select(WeeklyReport).where(WeeklyReport.message_key == source["messageKey"]))
            if not report:
                report = WeeklyReport(message_key=source["messageKey"], sync_batch_id=batch.id)
                db.session.add(report)
                created_count += 1
            else:
                report.sync_batch_id = batch.id
                report.deleted_at = None
                updated_count += 1
            report.week_label, report.department = source["week"], source["department"]
            report.sender, report.sender_email = source["sender"], source.get("senderEmail")
            report.recipients_json, report.received_label = source.get("recipients") or [], source.get("receivedAt") or ""
            report.subject, report.folder = source["subject"], source.get("folder") or "INBOX"
            report.folder_label, report.direction = source.get("folderLabel") or "收件箱", source.get("direction") or "incoming"
            report.body, report.body_html = source.get("body") or "", source.get("bodyHtml") or ""
            report.attachments_json = source.get("attachments") or []
            if report.analysis_source != "ai":
                report.summary, report.metrics_json = source.get("summary") or "", source.get("metrics") or []
                report.completed_json, report.next_plan_json = source.get("completed") or [], source.get("nextPlan") or []
                report.risks_json, report.coordination_json = source.get("risks") or [], source.get("coordination") or []
                report.risk_count, report.risk_level = source.get("riskCount") or 0, source.get("riskLevel") or "low"
                report.analysis_source, report.analysis_model = "rules", ""
        batch.status, batch.scanned_count, batch.matched_count = "completed", result["scannedCount"], result["matchedCount"]
        batch.created_count, batch.updated_count = created_count, updated_count
        batch.folders_json, batch.warnings_json, batch.finished_at = result["folders"], result["warnings"], utcnow()
        item.last_synced_at, item.status = utcnow(), "connected"
        write_operation(user.id, "sync", "weekly_report", batch.id, {"matched": batch.matched_count})
        db.session.commit()
        return success({**batch.to_dict(), "reports": _list_reports(None, None)}, "部门周报同步完成")
    except Exception as exc:
        db.session.rollback()
        try:
            failed = db.session.get(WeeklySyncBatch, batch.id)
            if failed:
                failed.status, failed.error_message, failed.finished_at = "failed", str(exc)[:1000], utcnow()
                db.session.commit()
        except Exception:
            db.session.rollback()
        raise _connector_error(exc) from exc
    finally:
        safe_close(client)


def _list_reports(week: str | None, department: str | None) -> list[dict]:
    statement = db.select(WeeklyReport).where(WeeklyReport.deleted_at.is_(None))
    if week:
        statement = statement.where(WeeklyReport.week_label == week)
    if department:
        statement = statement.where(WeeklyReport.department == department)
    statement = statement.order_by(WeeklyReport.updated_at.desc())
    return [item.to_dict() for item in db.session.scalars(statement).unique().all()]


@weekly_reports_bp.get("")
@permission_required("management:weekly:read")
def list_reports():
    return success(_list_reports(request.args.get("week"), request.args.get("department")))


@weekly_reports_bp.get("/summary")
@permission_required("management:weekly:read")
def report_summary():
    rows = _list_reports(request.args.get("week"), request.args.get("department"))
    departments = {row["department"] for row in rows}
    return success({
        "received": len(rows), "departments": len(departments),
        "riskCount": sum(row["riskCount"] for row in rows),
        "highRiskCount": sum(1 for row in rows for risk in row["risks"] if risk.get("level") == "high"),
        "coordinationCount": sum(len(row["coordination"]) for row in rows),
        "pendingReviewCount": sum(row["reviewStatus"] == "pending" for row in rows),
    })


@weekly_reports_bp.post("/ai-test")
@permission_required("management:weekly:write")
def ai_test():
    user = current_user()
    item = _setting(user.id)
    if not item:
        raise AppError("WEEKLY_SETTING_REQUIRED", "请先保存 AI 模型设置", 422)
    try:
        return success(test_ai_connection({"aiConfig": _ai_config(item, (request.get_json(silent=True) or {}).get("ai"))}), "AI 模型连接成功")
    except WeeklyAIError as exc:
        raise AppError("WEEKLY_AI_ERROR", str(exc), 422) from exc


def _analyze(item: WeeklyReport, setting: WeeklyMailSetting, user_id: str, overrides: dict | None = None) -> dict:
    try:
        analysis = analyse_weekly_report({"aiConfig": _ai_config(setting, overrides), "report": item.to_dict()})
    except WeeklyAIError as exc:
        raise AppError("WEEKLY_AI_ERROR", str(exc), 422) from exc
    _apply_analysis(item, analysis, user_id, "ai")
    return analysis


@weekly_reports_bp.post("/<report_id>/analyze")
@permission_required("management:weekly:write")
def analyze_report(report_id: str):
    user = current_user()
    item = db.session.get(WeeklyReport, report_id)
    setting = _setting(user.id)
    if not item or item.deleted_at:
        raise AppError("NOT_FOUND", "周报不存在", 404)
    if not setting:
        raise AppError("WEEKLY_SETTING_REQUIRED", "请先保存 AI 模型设置", 422)
    analysis = _analyze(item, setting, user.id, (request.get_json(silent=True) or {}).get("ai"))
    write_operation(user.id, "analyze", "weekly_report", item.id, {"model": item.analysis_model})
    db.session.commit()
    return success({**item.to_dict(), **analysis}, "AI 周报分析完成")


@weekly_reports_bp.post("/analyze-batch")
@permission_required("management:weekly:write")
def analyze_batch():
    user = current_user()
    setting = _setting(user.id)
    if not setting:
        raise AppError("WEEKLY_SETTING_REQUIRED", "请先保存 AI 模型设置", 422)
    data = request.get_json(silent=True) or {}
    ids = [str(value) for value in data.get("reportIds") or []]
    statement = db.select(WeeklyReport).where(WeeklyReport.deleted_at.is_(None))
    if ids:
        statement = statement.where(WeeklyReport.id.in_(ids))
    elif data.get("week"):
        statement = statement.where(WeeklyReport.week_label == str(data["week"]))
    reports = db.session.scalars(statement.order_by(WeeklyReport.created_at)).unique().all()
    succeeded, failed = [], []
    for item in reports:
        try:
            _analyze(item, setting, user.id, data.get("ai"))
            db.session.commit()
            succeeded.append(item.id)
        except AppError as exc:
            db.session.rollback()
            failed.append({"id": item.id, "subject": item.subject, "message": exc.message})
    write_operation(user.id, "analyze_batch", "weekly_report", None, {"success": len(succeeded), "failed": len(failed)})
    db.session.commit()
    return success({"successCount": len(succeeded), "failedCount": len(failed), "succeeded": succeeded, "failed": failed})


@weekly_reports_bp.put("/<report_id>/review")
@permission_required("management:weekly:write")
def review_report(report_id: str):
    user = current_user()
    item = db.session.get(WeeklyReport, report_id)
    if not item or item.deleted_at:
        raise AppError("NOT_FOUND", "周报不存在", 404)
    data = request.get_json(silent=True) or {}
    if int(data.get("version") or 0) != item.version:
        raise AppError("VERSION_CONFLICT", "周报已被其他人更新，请刷新后重试", 409)
    analysis = {**_analysis_payload(item), **{key: data[key] for key in (
        "summary", "metrics", "completed", "nextPlan", "risks", "coordination", "riskCount", "riskLevel"
    ) if key in data}}
    analysis["analysisSource"], analysis["analysisModel"] = "manual", item.analysis_model or ""
    _apply_analysis(item, analysis, user.id, "manual")
    item.department = str(data.get("department", item.department)).strip() or "未识别部门"
    item.review_status = str(data.get("reviewStatus") or "approved")
    if item.review_status not in {"pending", "approved", "rejected"}:
        raise AppError("VALIDATION_ERROR", "复核状态无效", 422)
    item.reviewed_by, item.reviewed_at = user.id, utcnow()
    write_operation(user.id, "review", "weekly_report", item.id, {"status": item.review_status})
    db.session.commit()
    return success(item.to_dict(), "周报分析复核已保存")


@weekly_reports_bp.get("/<report_id>/revisions")
@permission_required("management:weekly:read")
def list_revisions(report_id: str):
    item = db.session.get(WeeklyReport, report_id)
    if not item or item.deleted_at:
        raise AppError("NOT_FOUND", "周报不存在", 404)
    return success([revision.to_dict() for revision in sorted(item.revisions, key=lambda row: row.revision_no, reverse=True)])
