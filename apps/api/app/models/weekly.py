from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin


class WeeklyMailSetting(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_weekly_mail_setting"

    owner_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False, unique=True, index=True)
    mail_host = db.Column(db.String(255), nullable=False, default="imap.qiye.aliyun.com")
    mail_port = db.Column(db.Integer, nullable=False, default=993)
    mail_security = db.Column(db.String(16), nullable=False, default="ssl")
    mail_account = db.Column(db.String(255), nullable=False, default="")
    mail_password_payload = db.Column(db.Text)
    mail_folder = db.Column(db.String(255), nullable=False, default="INBOX")
    include_sent = db.Column(db.Boolean, nullable=False, default=True)
    subject_keywords = db.Column(db.String(1000), nullable=False, default="周报 | Weekly Report | 部门周工作")
    sync_limit = db.Column(db.Integer, nullable=False, default=20)
    ai_base_url = db.Column(db.String(1000), nullable=False, default="")
    ai_model = db.Column(db.String(255), nullable=False, default="")
    ai_key_payload = db.Column(db.Text)
    ai_timeout = db.Column(db.Integer, nullable=False, default=60)
    status = db.Column(db.String(24), nullable=False, default="unconfigured", index=True)
    last_tested_at = db.Column(db.DateTime)
    last_synced_at = db.Column(db.DateTime)

    def to_dict(self) -> dict:
        account = self.mail_account or ""
        local, separator, domain = account.partition("@")
        masked_account = f"{local[:2]}***@{domain}" if separator else (f"{local[:2]}***" if local else "")
        return {
            "id": self.id,
            "mail": {
                "host": self.mail_host, "port": self.mail_port, "security": self.mail_security,
                "account": account, "maskedAccount": masked_account, "hasPassword": bool(self.mail_password_payload),
                "folder": self.mail_folder, "includeSent": self.include_sent,
                "subjectKeywords": self.subject_keywords, "limit": self.sync_limit,
            },
            "ai": {
                "baseUrl": self.ai_base_url, "model": self.ai_model,
                "hasApiKey": bool(self.ai_key_payload), "timeout": self.ai_timeout,
            },
            "status": self.status,
            "lastTestedAt": self.last_tested_at.isoformat() if self.last_tested_at else None,
            "lastSyncedAt": self.last_synced_at.isoformat() if self.last_synced_at else None,
            "updatedAt": self.updated_at.isoformat(),
        }


class WeeklySyncBatch(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_weekly_sync_batch"

    setting_id = db.Column(db.String(36), db.ForeignKey("v2_mgmt_weekly_mail_setting.id"), nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False, default="running", index=True)
    scanned_count = db.Column(db.Integer, nullable=False, default=0)
    matched_count = db.Column(db.Integer, nullable=False, default=0)
    created_count = db.Column(db.Integer, nullable=False, default=0)
    updated_count = db.Column(db.Integer, nullable=False, default=0)
    folders_json = db.Column(db.JSON, nullable=False, default=list)
    warnings_json = db.Column(db.JSON, nullable=False, default=list)
    error_message = db.Column(db.Text)
    started_at = db.Column(db.DateTime, nullable=False)
    finished_at = db.Column(db.DateTime)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "status": self.status, "scannedCount": self.scanned_count,
            "matchedCount": self.matched_count, "createdCount": self.created_count,
            "updatedCount": self.updated_count, "folders": self.folders_json or [],
            "warnings": self.warnings_json or [], "errorMessage": self.error_message or "",
            "startedAt": self.started_at.isoformat(),
            "finishedAt": self.finished_at.isoformat() if self.finished_at else None,
        }


class WeeklyReport(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_weekly_report"
    __table_args__ = (db.UniqueConstraint("message_key", name="uq_v2_mgmt_weekly_report_message_key"),)

    message_key = db.Column(db.String(500), nullable=False, index=True)
    week_label = db.Column(db.String(32), nullable=False, index=True)
    department = db.Column(db.String(128), nullable=False, default="未识别部门", index=True)
    sender = db.Column(db.String(255), nullable=False, default="")
    sender_email = db.Column(db.String(255), index=True)
    recipients_json = db.Column(db.JSON, nullable=False, default=list)
    received_label = db.Column(db.String(64), nullable=False, default="")
    subject = db.Column(db.String(1000), nullable=False)
    folder = db.Column(db.String(500), nullable=False, default="INBOX")
    folder_label = db.Column(db.String(255), nullable=False, default="收件箱")
    direction = db.Column(db.String(16), nullable=False, default="incoming", index=True)
    body = db.Column(db.Text)
    body_html = db.Column(db.Text)
    attachments_json = db.Column(db.JSON, nullable=False, default=list)
    summary = db.Column(db.Text)
    metrics_json = db.Column(db.JSON, nullable=False, default=list)
    completed_json = db.Column(db.JSON, nullable=False, default=list)
    next_plan_json = db.Column(db.JSON, nullable=False, default=list)
    risks_json = db.Column(db.JSON, nullable=False, default=list)
    coordination_json = db.Column(db.JSON, nullable=False, default=list)
    risk_count = db.Column(db.Integer, nullable=False, default=0)
    risk_level = db.Column(db.String(16), nullable=False, default="low", index=True)
    analysis_source = db.Column(db.String(16), nullable=False, default="rules")
    analysis_model = db.Column(db.String(255))
    review_status = db.Column(db.String(24), nullable=False, default="pending", index=True)
    reviewed_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"))
    reviewed_at = db.Column(db.DateTime)
    version = db.Column(db.Integer, nullable=False, default=1)
    sync_batch_id = db.Column(db.String(36), db.ForeignKey("v2_mgmt_weekly_sync_batch.id"), nullable=False, index=True)
    deleted_at = db.Column(db.DateTime)
    revisions = db.relationship("WeeklyAnalysisRevision", back_populates="report", cascade="all, delete-orphan", lazy="selectin")

    def to_dict(self, include_body: bool = True) -> dict:
        result = {
            "id": self.id, "messageKey": self.message_key, "week": self.week_label,
            "department": self.department, "sender": self.sender, "senderEmail": self.sender_email or "",
            "recipients": self.recipients_json or [], "receivedAt": self.received_label,
            "subject": self.subject, "folder": self.folder, "folderLabel": self.folder_label,
            "direction": self.direction, "attachments": self.attachments_json or [],
            "summary": self.summary or "", "metrics": self.metrics_json or [],
            "completed": self.completed_json or [], "nextPlan": self.next_plan_json or [],
            "risks": self.risks_json or [], "coordination": self.coordination_json or [],
            "riskCount": self.risk_count, "riskLevel": self.risk_level,
            "analysisSource": self.analysis_source, "analysisModel": self.analysis_model or "",
            "reviewStatus": self.review_status, "version": self.version,
            "updatedAt": self.updated_at.isoformat(),
        }
        if include_body:
            result.update({"body": self.body or "", "bodyHtml": self.body_html or ""})
        return result


class WeeklyAnalysisRevision(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_weekly_analysis_revision"
    __table_args__ = (db.UniqueConstraint("report_id", "revision_no", name="uq_v2_weekly_analysis_revision"),)

    report_id = db.Column(db.String(36), db.ForeignKey("v2_mgmt_weekly_report.id", ondelete="CASCADE"), nullable=False, index=True)
    revision_no = db.Column(db.Integer, nullable=False)
    source = db.Column(db.String(24), nullable=False)
    model = db.Column(db.String(255))
    result_json = db.Column(db.JSON, nullable=False)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    report = db.relationship("WeeklyReport", back_populates="revisions")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "revisionNo": self.revision_no, "source": self.source,
            "model": self.model or "", "result": self.result_json,
            "createdAt": self.created_at.isoformat(),
        }
