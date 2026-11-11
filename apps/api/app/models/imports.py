from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin


class ImportBatch(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_import_batch"

    template_code = db.Column(db.String(64), nullable=False, index=True)
    template_version = db.Column(db.String(32), nullable=False, default="1.0")
    status = db.Column(db.String(24), nullable=False, default="uploaded", index=True)
    original_name = db.Column(db.String(255), nullable=False)
    sheet_name = db.Column(db.String(128))
    header_row = db.Column(db.Integer)
    file_sha256 = db.Column(db.String(64), nullable=False, index=True)
    attachment_id = db.Column(db.String(36), db.ForeignKey("v2_biz_attachment.id"), nullable=False)
    mapping_json = db.Column(db.JSON)
    context_json = db.Column(db.JSON)
    summary_json = db.Column(db.JSON)
    total_count = db.Column(db.Integer, nullable=False, default=0)
    valid_count = db.Column(db.Integer, nullable=False, default=0)
    error_count = db.Column(db.Integer, nullable=False, default=0)
    creator_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False, index=True)
    committed_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"))
    committed_at = db.Column(db.DateTime)
    rolled_back_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"))
    rolled_back_at = db.Column(db.DateTime)
    failure_message = db.Column(db.Text)
    rows = db.relationship(
        "ImportRow", back_populates="batch", cascade="all, delete-orphan",
        lazy="selectin", order_by="ImportRow.row_number",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id, "templateCode": self.template_code,
            "templateVersion": self.template_version, "status": self.status,
            "originalName": self.original_name, "sheetName": self.sheet_name,
            "headerRow": self.header_row, "fileSha256": self.file_sha256,
            "attachmentId": self.attachment_id, "mapping": self.mapping_json or {},
            "context": self.context_json or {}, "summary": self.summary_json or {},
            "totalCount": self.total_count, "validCount": self.valid_count,
            "errorCount": self.error_count, "failureMessage": self.failure_message,
            "creatorId": self.creator_id,
            "committedAt": self.committed_at.isoformat() if self.committed_at else None,
            "rolledBackAt": self.rolled_back_at.isoformat() if self.rolled_back_at else None,
            "createdAt": self.created_at.isoformat(), "updatedAt": self.updated_at.isoformat(),
        }


class ImportRow(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_import_row"
    __table_args__ = (db.UniqueConstraint("batch_id", "row_number", name="uq_v2_import_row_number"),)

    batch_id = db.Column(
        db.String(36), db.ForeignKey("v2_sys_import_batch.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    row_number = db.Column(db.Integer, nullable=False)
    source_json = db.Column(db.JSON, nullable=False)
    normalized_json = db.Column(db.JSON)
    status = db.Column(db.String(16), nullable=False, index=True)
    errors_json = db.Column(db.JSON)
    target_id = db.Column(db.String(36))
    batch = db.relationship("ImportBatch", back_populates="rows")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "rowNumber": self.row_number, "status": self.status,
            "source": self.source_json or {}, "normalized": self.normalized_json or {},
            "errors": self.errors_json or [], "targetId": self.target_id,
        }


class PositionRiskSourceRecord(TimestampMixin, db.Model):
    __tablename__ = "v2_risk_position_source_record"
    __table_args__ = (
        db.UniqueConstraint("batch_id", "import_row_id", name="uq_v2_position_source_import_row"),
    )

    batch_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_batch.id"), nullable=False, index=True)
    import_row_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_row.id"), nullable=False)
    version_id = db.Column(db.String(36), db.ForeignKey("v2_risk_position_version.id"), nullable=False, index=True)
    employee_name = db.Column(db.String(128))
    position_name = db.Column(db.String(128), nullable=False, index=True)
    department = db.Column(db.String(128), nullable=False, index=True)
    dimension_json = db.Column(db.JSON, nullable=False)
    evaluation_json = db.Column(db.JSON, nullable=False)
    status = db.Column(db.String(16), nullable=False, default="active", index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "batchId": self.batch_id, "importRowId": self.import_row_id,
            "versionId": self.version_id, "employeeName": self.employee_name,
            "positionName": self.position_name, "department": self.department,
            "dimensions": self.dimension_json or {}, "evaluation": self.evaluation_json or {},
            "status": self.status, "createdAt": self.created_at.isoformat(),
        }
