from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin


class PositionSkillApplication(TimestampMixin, db.Model):
    __tablename__ = "v2_position_skill_application"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    skill_key = db.Column(db.String(128), nullable=False, index=True)
    skill_name = db.Column(db.String(128), nullable=False, default="")
    reason = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(24), nullable=False, default="pending", index=True)
    review_note = db.Column(db.String(1000), nullable=False, default="")
    applicant_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False, index=True)
    applicant_name = db.Column(db.String(64), nullable=False, default="")
    reviewer_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), index=True)
    reviewer_name = db.Column(db.String(64), nullable=False, default="")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "skillKey": self.skill_key,
            "skillName": self.skill_name,
            "reason": self.reason,
            "status": self.status,
            "statusLabel": {"pending": "待审核", "approved": "已开通", "rejected": "已驳回"}.get(self.status, self.status),
            "reviewNote": self.review_note,
            "applicantId": self.applicant_id,
            "applicantName": self.applicant_name,
            "reviewerName": self.reviewer_name,
            "createdAt": self.created_at.isoformat() if self.created_at else "",
            "updatedAt": self.updated_at.isoformat() if self.updated_at else "",
        }


class PositionSkillRequirement(TimestampMixin, db.Model):
    __tablename__ = "v2_position_skill_requirement"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    title = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(32), nullable=False, default="shared", index=True)
    profile_key = db.Column(db.String(128), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    reason = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(24), nullable=False, default="pending", index=True)
    review_note = db.Column(db.String(1000), nullable=False, default="")
    requester_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False, index=True)
    requester_name = db.Column(db.String(64), nullable=False, default="")
    reviewer_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), index=True)
    reviewer_name = db.Column(db.String(64), nullable=False, default="")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "title": self.title,
            "category": self.category,
            "categoryLabel": {"shared": "公共", "audit": "审计", "supervision": "监察"}.get(self.category, self.category),
            "profileKey": self.profile_key,
            "description": self.description,
            "reason": self.reason,
            "status": self.status,
            "statusLabel": {"pending": "待受理", "accepted": "已受理", "rejected": "已驳回"}.get(self.status, self.status),
            "reviewNote": self.review_note,
            "requesterId": self.requester_id,
            "requesterName": self.requester_name,
            "reviewerName": self.reviewer_name,
            "createdAt": self.created_at.isoformat() if self.created_at else "",
            "updatedAt": self.updated_at.isoformat() if self.updated_at else "",
        }
