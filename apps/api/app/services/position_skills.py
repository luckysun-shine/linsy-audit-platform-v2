from __future__ import annotations

from app.common.audit import write_operation
from app.common.errors import AppError
from app.extensions import db
from app.models.position_skills import PositionSkillApplication, PositionSkillRequirement
from app.models.system import utcnow
from app.services.position_skill_pack import CATEGORY_LABELS, catalog_skill, load_position_skill_catalog


APPLICATION_STATUSES = {"pending", "approved", "rejected"}
REQUIREMENT_STATUSES = {"pending", "accepted", "rejected"}
CATEGORIES = set(CATEGORY_LABELS)


class PositionSkillService:
    def __init__(self, actor):
        self.actor = actor

    def workspace(self, query: str = "", category: str = "", profile_key: str = "") -> dict:
        catalog = load_position_skill_catalog()
        skills = list(catalog.get("skills") or [])
        needle = query.strip().lower()
        if needle:
            skills = [
                item for item in skills
                if needle in " ".join(
                    [
                        str(item.get("displayName") or ""),
                        str(item.get("skillKey") or ""),
                        str(item.get("description") or ""),
                        str(item.get("categoryLabel") or ""),
                    ]
                ).lower()
            ]
        if category:
            skills = [item for item in skills if item.get("category") == category]
        if profile_key:
            skills = [item for item in skills if profile_key in (item.get("applicableProfiles") or [])]
        granted = {
            row.skill_key
            for row in db.session.scalars(
                db.select(PositionSkillApplication).filter_by(applicant_id=self.actor.id, status="approved")
            ).all()
        }
        pending = {
            row.skill_key
            for row in db.session.scalars(
                db.select(PositionSkillApplication).filter_by(applicant_id=self.actor.id, status="pending")
            ).all()
        }
        items = []
        for item in skills:
            row = dict(item)
            key = str(row.get("skillKey") or "")
            row["grantStatus"] = "approved" if key in granted else "pending" if key in pending else "none"
            row["grantStatusLabel"] = {"approved": "已开通", "pending": "申请中", "none": "未申请"}[row["grantStatus"]]
            items.append(row)
        applications = self.list_applications()
        requirements = self.list_requirements()
        all_skills = list(catalog.get("skills") or [])
        return {
            "package": catalog.get("package") or {},
            "profiles": catalog.get("profiles") or [],
            "items": items,
            "source": catalog.get("source"),
            "complete": bool(catalog.get("complete")),
            "expectedSkillCount": catalog.get("expectedSkillCount") or len(all_skills),
            "sourceNote": catalog.get("sourceNote") or "",
            "summary": {
                "total": len(all_skills),
                "shared": sum(item.get("category") == "shared" for item in all_skills),
                "audit": sum(item.get("category") == "audit" for item in all_skills),
                "supervision": sum(item.get("category") == "supervision" for item in all_skills),
                "profiles": len(catalog.get("profiles") or []),
                "myApplications": len(applications["items"]),
                "pendingApplications": sum(item["status"] == "pending" for item in applications["items"]),
                "requirements": len(requirements["items"]),
            },
            "permissions": {
                "review": self._can_review(),
                "apply": True,
            },
        }

    def skill_detail(self, skill_key: str) -> dict:
        skill = catalog_skill(skill_key)
        if not skill:
            raise AppError("SKILL_NOT_FOUND", "岗位技能不存在", 404)
        workspace = self.workspace()
        current = next((item for item in workspace["items"] if item["skillKey"] == skill_key), skill)
        return current

    def list_applications(self, mine_only: bool = False) -> dict:
        stmt = db.select(PositionSkillApplication).order_by(PositionSkillApplication.created_at.desc())
        if mine_only or not self._can_review():
            stmt = stmt.filter_by(applicant_id=self.actor.id)
        rows = db.session.scalars(stmt).all()
        return {"items": [row.to_dict() for row in rows], "total": len(rows)}

    def apply(self, data: dict) -> dict:
        skill_key = str(data.get("skillKey") or "").strip()
        reason = str(data.get("reason") or "").strip()
        skill = catalog_skill(skill_key)
        if not skill:
            raise AppError("SKILL_NOT_FOUND", "岗位技能不存在", 404)
        if len(reason) < 4:
            raise AppError("VALIDATION_ERROR", "请填写申请原因", 422)
        existing = db.session.scalar(
            db.select(PositionSkillApplication).where(
                PositionSkillApplication.applicant_id == self.actor.id,
                PositionSkillApplication.skill_key == skill_key,
                PositionSkillApplication.status.in_(("pending", "approved")),
            )
        )
        if existing:
            raise AppError("SKILL_APPLICATION_EXISTS", "该技能已申请或已开通", 409)
        item = PositionSkillApplication(
            code=self._next_code(PositionSkillApplication, "SA"),
            skill_key=skill_key,
            skill_name=str(skill.get("displayName") or skill_key),
            reason=reason,
            status="pending",
            applicant_id=self.actor.id,
            applicant_name=self.actor.name,
        )
        db.session.add(item)
        db.session.flush()
        write_operation(self.actor.id, "position_skill.apply", "position_skill_application", item.id, {"skillKey": skill_key})
        db.session.commit()
        return item.to_dict()

    def review_application(self, application_id: str, data: dict) -> dict:
        if not self._can_review():
            raise AppError("PERMISSION_DENIED", "无权审核技能申请", 403)
        item = db.session.get(PositionSkillApplication, application_id)
        if not item:
            raise AppError("NOT_FOUND", "技能申请不存在", 404)
        action = str(data.get("action") or "").strip()
        note = str(data.get("note") or "").strip()
        if action not in {"approve", "reject"}:
            raise AppError("VALIDATION_ERROR", "审核动作无效", 422)
        if item.status != "pending":
            raise AppError("INVALID_STATUS", "当前申请不可再审核", 409)
        if action == "reject" and len(note) < 2:
            raise AppError("VALIDATION_ERROR", "驳回时请填写说明", 422)
        item.status = "approved" if action == "approve" else "rejected"
        item.review_note = note
        item.reviewer_id = self.actor.id
        item.reviewer_name = self.actor.name
        item.updated_at = utcnow()
        write_operation(self.actor.id, f"position_skill.{action}", "position_skill_application", item.id, {"skillKey": item.skill_key})
        db.session.commit()
        return item.to_dict()

    def list_requirements(self, mine_only: bool = False) -> dict:
        stmt = db.select(PositionSkillRequirement).order_by(PositionSkillRequirement.created_at.desc())
        if mine_only or not self._can_review():
            stmt = stmt.filter_by(requester_id=self.actor.id)
        rows = db.session.scalars(stmt).all()
        return {"items": [row.to_dict() for row in rows], "total": len(rows)}

    def submit_requirement(self, data: dict) -> dict:
        title = str(data.get("title") or "").strip()
        description = str(data.get("description") or "").strip()
        reason = str(data.get("reason") or "").strip()
        category = str(data.get("category") or "shared").strip() or "shared"
        profile_key = str(data.get("profileKey") or "").strip()
        if len(title) < 2:
            raise AppError("VALIDATION_ERROR", "请填写技能需求名称", 422)
        if len(description) < 4:
            raise AppError("VALIDATION_ERROR", "请填写技能需求说明", 422)
        if category not in CATEGORIES:
            raise AppError("VALIDATION_ERROR", "技能类别无效", 422)
        item = PositionSkillRequirement(
            code=self._next_code(PositionSkillRequirement, "SR"),
            title=title,
            category=category,
            profile_key=profile_key,
            description=description,
            reason=reason,
            status="pending",
            requester_id=self.actor.id,
            requester_name=self.actor.name,
        )
        db.session.add(item)
        db.session.flush()
        write_operation(self.actor.id, "position_skill.require", "position_skill_requirement", item.id, {"title": title})
        db.session.commit()
        return item.to_dict()

    def review_requirement(self, requirement_id: str, data: dict) -> dict:
        if not self._can_review():
            raise AppError("PERMISSION_DENIED", "无权处理技能需求", 403)
        item = db.session.get(PositionSkillRequirement, requirement_id)
        if not item:
            raise AppError("NOT_FOUND", "技能需求不存在", 404)
        action = str(data.get("action") or "").strip()
        note = str(data.get("note") or "").strip()
        if action not in {"accept", "reject"}:
            raise AppError("VALIDATION_ERROR", "处理动作无效", 422)
        if item.status != "pending":
            raise AppError("INVALID_STATUS", "当前需求不可再处理", 409)
        if action == "reject" and len(note) < 2:
            raise AppError("VALIDATION_ERROR", "驳回时请填写说明", 422)
        item.status = "accepted" if action == "accept" else "rejected"
        item.review_note = note
        item.reviewer_id = self.actor.id
        item.reviewer_name = self.actor.name
        item.updated_at = utcnow()
        write_operation(self.actor.id, f"position_skill.requirement.{action}", "position_skill_requirement", item.id, {"title": item.title})
        db.session.commit()
        return item.to_dict()

    def _can_review(self) -> bool:
        codes = set(self.actor.permission_codes)
        return "*" in codes or "knowledge:document:publish" in codes

    @staticmethod
    def _next_code(model, prefix: str) -> str:
        stamp = utcnow().strftime("%Y%m%d")
        like = f"{prefix}{stamp}-%"
        codes = [row[0] for row in db.session.query(model.code).filter(model.code.like(like)).all()]
        numbers = [int(code.rsplit("-", 1)[-1]) for code in codes if code.rsplit("-", 1)[-1].isdigit()]
        return f"{prefix}{stamp}-{max(numbers, default=0) + 1:03d}"
