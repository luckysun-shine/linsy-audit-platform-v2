from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin, utcnow


class InboxReadState(TimestampMixin, db.Model):
    __tablename__ = "v2_inbox_read_state"
    __table_args__ = (
        db.UniqueConstraint("user_id", "item_key", name="uq_v2_inbox_read_user_item"),
    )

    user_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id", ondelete="CASCADE"), nullable=False, index=True)
    item_key = db.Column(db.String(191), nullable=False)
    read_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ReleaseUatCase(TimestampMixin, db.Model):
    __tablename__ = "v2_release_uat_case"

    code = db.Column(db.String(32), nullable=False, unique=True, index=True)
    role_name = db.Column(db.String(64), nullable=False, default="")
    scenario = db.Column(db.String(255), nullable=False, default="")
    status = db.Column(db.String(32), nullable=False, default="pending", index=True)
    owner = db.Column(db.String(128), nullable=False, default="")
    evidence = db.Column(db.Text, nullable=False, default="")
    tester = db.Column(db.String(128), nullable=False, default="")
    recorded_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id", ondelete="SET NULL"), index=True)

    def to_api_dict(self) -> dict:
        return {
            "code": self.code,
            "role": self.role_name,
            "scenario": self.scenario,
            "status": self.status,
            "owner": self.owner,
            "evidence": self.evidence or "",
            "tester": self.tester or "",
            "persisted": True,
        }


class ReleaseSignOff(TimestampMixin, db.Model):
    __tablename__ = "v2_release_signoff"

    role_code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    role_name = db.Column(db.String(128), nullable=False, default="")
    status = db.Column(db.String(32), nullable=False, default="pending", index=True)
    note = db.Column(db.Text, nullable=False, default="")
    signer = db.Column(db.String(128), nullable=False, default="")
    signed_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id", ondelete="SET NULL"), index=True)
    signed_at = db.Column(db.DateTime)

    def to_api_dict(self) -> dict:
        return {
            "role": self.role_code,
            "name": self.role_name,
            "status": self.status,
            "note": self.note or "",
            "signer": self.signer or "",
            "signedAt": self.signed_at.isoformat() if self.signed_at else "",
            "persisted": True,
        }
