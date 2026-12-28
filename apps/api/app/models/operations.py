from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin


class OpsSubscription(TimestampMixin, db.Model):
    """Per-user subscription for report catalog items or tool catalog items."""

    __tablename__ = "v2_ops_subscription"
    __table_args__ = (
        db.UniqueConstraint("user_id", "resource_type", "resource_id", name="uq_v2_ops_subscription_user_resource"),
    )

    user_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_type = db.Column(db.String(16), nullable=False, index=True)  # report | tool
    resource_id = db.Column(db.String(64), nullable=False, index=True)
    enabled = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "userId": self.user_id,
            "resourceType": self.resource_type,
            "resourceId": self.resource_id,
            "enabled": self.enabled,
            "updatedAt": self.updated_at.isoformat(sep=" ", timespec="seconds") if self.updated_at else "",
        }


class OpsOperationTask(TimestampMixin, db.Model):
    """Persisted report export / tool execution tasks."""

    __tablename__ = "v2_ops_operation_task"

    user_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id", ondelete="CASCADE"), nullable=False, index=True)
    domain = db.Column(db.String(16), nullable=False, index=True)  # report | tool
    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    resource_id = db.Column(db.String(64), nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False, default="")
    kind = db.Column(db.String(32), nullable=False, default="export")
    format = db.Column(db.String(16), nullable=False, default="")
    status = db.Column(db.String(24), nullable=False, default="queued", index=True)
    progress = db.Column(db.Integer, nullable=False, default=0)
    total = db.Column(db.Integer, nullable=False, default=0)
    completed = db.Column(db.Integer, nullable=False, default=0)
    filters_json = db.Column(db.JSON, nullable=False, default=dict)
    requested_at = db.Column(db.DateTime, nullable=False)
    finished_at = db.Column(db.DateTime)
    retention_until = db.Column(db.DateTime)
    operator_name = db.Column(db.String(128), nullable=False, default="")
    error = db.Column(db.String(1000), nullable=False, default="")
    result_storage_key = db.Column(db.String(500), nullable=False, default="")
    result_file_name = db.Column(db.String(255), nullable=False, default="")
    result_mime_type = db.Column(db.String(128), nullable=False, default="")

    def to_api_dict(self) -> dict:
        result_ready = self.status == "completed" and bool(self.result_storage_key)
        payload = {
            "code": self.code,
            "name": self.name,
            "kind": self.kind,
            "format": self.format or None,
            "status": self.status,
            "progress": self.progress,
            "filters": self.filters_json or {},
            "requestedAt": self.requested_at.strftime("%Y-%m-%d %H:%M") if self.requested_at else "",
            "createdAt": self.requested_at.strftime("%Y-%m-%d %H:%M") if self.requested_at else "",
            "finishedAt": self.finished_at.strftime("%Y-%m-%d %H:%M") if self.finished_at else "",
            "retentionUntil": self.retention_until.strftime("%Y-%m-%d %H:%M") if self.retention_until else "",
            "operator": self.operator_name,
            "error": self.error or "",
            "resultReady": result_ready,
            "resultFileName": self.result_file_name or "",
            "downloadPath": (
                f"/api/v2/operations/{'report' if self.domain == 'report' else 'tool'}-tasks/{self.code}/result"
                if result_ready else ""
            ),
        }
        if self.domain == "report":
            payload["reportId"] = self.resource_id
        else:
            payload["toolId"] = self.resource_id
            payload["total"] = self.total
            payload["completed"] = self.completed
        return payload

