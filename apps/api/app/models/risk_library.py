from __future__ import annotations

from app.extensions import db
from app.models.system import utcnow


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
