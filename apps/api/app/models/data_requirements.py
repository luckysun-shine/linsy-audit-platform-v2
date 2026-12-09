from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin


class DataRequirement(TimestampMixin, db.Model):
    __tablename__ = "v2_data_requirement"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    title = db.Column(db.String(500), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    data_scope = db.Column(db.Text, nullable=False, default="")
    requested_on = db.Column(db.Date, nullable=False, index=True)
    requester = db.Column(db.String(128), nullable=False, index=True)
    department = db.Column(db.String(128), nullable=False, index=True)
    priority = db.Column(db.String(16), nullable=False, default="normal", index=True)
    assignee = db.Column(db.String(128), nullable=False, default="", index=True)
    status = db.Column(db.String(24), nullable=False, default="pending", index=True)
    expected_date = db.Column(db.Date, index=True)
    completed_date = db.Column(db.Date)
    current_sql = db.Column(db.Text, nullable=False, default="")
    delivery_result = db.Column(db.Text, nullable=False, default="")
    acceptance_note = db.Column(db.Text, nullable=False, default="")
    block_reason = db.Column(db.Text, nullable=False, default="")
    progress = db.Column(db.Integer, nullable=False, default=0)
    project_id = db.Column(db.String(36), db.ForeignKey("v2_model_project.id", ondelete="SET NULL"), index=True)
    project_name = db.Column(db.String(255), nullable=False, default="")
    legacy_id = db.Column(db.String(80), unique=True)
    version = db.Column(db.Integer, nullable=False, default=1)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    updated_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    deleted_at = db.Column(db.DateTime)

    deliveries = db.relationship("DataRequirementDelivery", back_populates="requirement", cascade="all, delete-orphan", lazy="select")
    revisions = db.relationship("DataRequirementRevision", back_populates="requirement", cascade="all, delete-orphan", lazy="select")

    def to_dict(self, include_detail: bool = True) -> dict:
        data = {
            "id": self.id, "code": self.code, "title": self.title, "description": self.description,
            "dataScope": self.data_scope, "requestedOn": self.requested_on.isoformat(),
            "requester": self.requester, "department": self.department, "priority": self.priority,
            "assignee": self.assignee, "status": self.status,
            "expectedDate": self.expected_date.isoformat() if self.expected_date else "",
            "completedDate": self.completed_date.isoformat() if self.completed_date else "",
            "progress": self.progress, "version": self.version, "updatedAt": self.updated_at.isoformat(),
            "projectId": self.project_id or "", "projectName": self.project_name or "",
            "deliveryResult": self.delivery_result or "", "acceptanceNote": self.acceptance_note or "",
            "blockReason": self.block_reason or "",
            "sql": self.current_sql if include_detail else "",
            "deliveries": [row.to_dict() for row in sorted(self.deliveries, key=lambda row: row.sequence_no)] if include_detail else [],
        }
        return data


class DataRequirementDelivery(TimestampMixin, db.Model):
    __tablename__ = "v2_data_requirement_delivery"
    __table_args__ = (db.UniqueConstraint("requirement_id", "sequence_no", name="uq_v2_data_requirement_delivery_sequence"),)

    requirement_id = db.Column(db.String(36), db.ForeignKey("v2_data_requirement.id", ondelete="CASCADE"), nullable=False, index=True)
    sequence_no = db.Column(db.Integer, nullable=False)
    delivery_type = db.Column(db.String(24), nullable=False, default="analysis", index=True)
    title = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(24), nullable=False, default="pending", index=True)
    planned_at = db.Column(db.Date)
    completed_at = db.Column(db.DateTime)
    sql_version = db.Column(db.Integer, nullable=False, default=0)
    sql_code = db.Column(db.Text, nullable=False, default="")
    result_note = db.Column(db.Text, nullable=False, default="")
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    requirement = db.relationship("DataRequirement", back_populates="deliveries")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "sequenceNo": self.sequence_no, "type": self.delivery_type,
            "title": self.title, "status": self.status,
            "plannedAt": self.planned_at.isoformat() if self.planned_at else "",
            "completedAt": self.completed_at.isoformat() if self.completed_at else "",
            "sqlVersion": self.sql_version, "sqlCode": self.sql_code, "resultNote": self.result_note,
            "createdBy": self.created_by, "createdAt": self.created_at.isoformat(),
        }


class DataRequirementRevision(TimestampMixin, db.Model):
    __tablename__ = "v2_data_requirement_revision"
    __table_args__ = (db.UniqueConstraint("requirement_id", "revision_no", name="uq_v2_data_requirement_revision"),)

    requirement_id = db.Column(db.String(36), db.ForeignKey("v2_data_requirement.id", ondelete="CASCADE"), nullable=False, index=True)
    revision_no = db.Column(db.Integer, nullable=False)
    action = db.Column(db.String(32), nullable=False, default="update")
    snapshot_json = db.Column(db.JSON, nullable=False)
    change_note = db.Column(db.String(1000), nullable=False, default="")
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    requirement = db.relationship("DataRequirement", back_populates="revisions")

    def to_dict(self) -> dict:
        return {"id": self.id, "revisionNo": self.revision_no, "action": self.action,
                "snapshot": self.snapshot_json, "changeNote": self.change_note,
                "createdBy": self.created_by, "createdAt": self.created_at.isoformat()}
