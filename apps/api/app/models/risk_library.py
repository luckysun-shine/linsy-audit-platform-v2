from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin, utcnow


class RiskType(db.Model):
    """Current risk taxonomy row. Mirrors the legacy risk_types record."""

    __tablename__ = "v2_risk_type"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    legacy_id = db.Column(db.Integer, unique=True)
    level1_risk = db.Column(db.String(255), nullable=False, default="")
    level2_risk = db.Column(db.String(255), nullable=False, default="")
    level3_risk = db.Column(db.String(500), nullable=False, default="")
    remark = db.Column(db.Text, nullable=False, default="")
    example = db.Column(db.Text, nullable=False, default="")
    modify_description = db.Column(db.Text, nullable=False, default="")
    adjuster = db.Column(db.String(128), nullable=False, default="")
    version = db.Column(db.Integer, nullable=False, default=1)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class RiskTypeHistory(db.Model):
    """Replaced version of a risk type. The current row stays on v2_risk_type."""

    __tablename__ = "v2_risk_type_history"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    legacy_id = db.Column(db.Integer, unique=True)
    risk_type_id = db.Column(db.Integer, db.ForeignKey("v2_risk_type.id", ondelete="CASCADE"), nullable=False, index=True)
    level1_risk = db.Column(db.String(255), nullable=False, default="")
    level2_risk = db.Column(db.String(255), nullable=False, default="")
    level3_risk = db.Column(db.String(500), nullable=False, default="")
    remark = db.Column(db.Text, nullable=False, default="")
    example = db.Column(db.Text, nullable=False, default="")
    modify_description = db.Column(db.Text, nullable=False, default="")
    adjuster = db.Column(db.String(128), nullable=False, default="")
    version = db.Column(db.Integer, nullable=False)
    change_type = db.Column(db.String(16), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class RiskCoverageSnapshot(TimestampMixin, db.Model):
    """Persisted coverage-rate snapshot for audit and period comparison."""

    __tablename__ = "v2_risk_coverage_snapshot"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    period = db.Column(db.String(64), nullable=False, default="")
    formula_version = db.Column(db.String(32), nullable=False, default="COV-2.1")
    as_of = db.Column(db.DateTime, nullable=False, default=utcnow)
    scope = db.Column(db.String(16), nullable=False, default="all")  # all | self
    source = db.Column(db.String(32), nullable=False, default="database")
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id", ondelete="SET NULL"), index=True)
    created_by_name = db.Column(db.String(128), nullable=False, default="")
    summary_json = db.Column(db.JSON, nullable=False, default=dict)
    formula_json = db.Column(db.JSON, nullable=False, default=dict)
    department_cards_json = db.Column(db.JSON, nullable=False, default=list)
    risk_structure_json = db.Column(db.JSON, nullable=False, default=list)
    note = db.Column(db.String(500), nullable=False, default="")

    def to_api_dict(self) -> dict:
        return {
            "code": self.code,
            "period": self.period,
            "formulaVersion": self.formula_version,
            "asOf": self.as_of.strftime("%Y-%m-%d %H:%M") if self.as_of else "",
            "scope": self.scope,
            "source": self.source,
            "createdBy": self.created_by_name,
            "createdAt": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else "",
            "summary": self.summary_json or {},
            "formula": self.formula_json or {},
            "departmentCards": self.department_cards_json or [],
            "riskStructure": self.risk_structure_json or [],
            "note": self.note or "",
        }
