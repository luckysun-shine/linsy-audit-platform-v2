from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from app.extensions import db
from app.models import (
    SupervisionCase, SupervisionCaseDocument, SupervisionCaseObject,
    SupervisionCasePenalty, SupervisionCaseRisk,
)


SECTIONS = ("objects", "risks", "penalties", "documents")


class SupervisionDetailMigration:
    """Normalize imported JSON details without deleting their source snapshots."""

    def __init__(self, actor_id: str):
        self.actor_id = actor_id

    def preview(self) -> dict:
        return self._run(apply=False)

    def apply(self) -> dict:
        try:
            report = self._run(apply=True)
            db.session.commit()
            return report
        except Exception:
            db.session.rollback()
            raise

    def _run(self, apply: bool) -> dict:
        counts = {section: 0 for section in SECTIONS}
        cases = db.session.scalars(db.select(SupervisionCase).order_by(SupervisionCase.code)).all()
        affected = 0
        skipped = 0
        for case in cases:
            header = dict(case.raw_header_json or {})
            normalized = set(header.get("detailsNormalizedSections", []))
            pending = []
            for section, values in self._source_sections(case).items():
                if section in normalized or not values:
                    continue
                pending.append(section)
                counts[section] += len(values)
                if apply:
                    self._insert(case, section, values)
            if not pending:
                skipped += 1
                continue
            affected += 1
            if apply:
                header["detailsNormalizedSections"] = sorted(normalized | set(pending))
                header["detailsNormalizedAt"] = datetime.now(timezone.utc).isoformat()
                case.raw_header_json = header
        return {
            "mode": "apply" if apply else "preview",
            "caseCount": len(cases), "affectedCases": affected, "skippedCases": skipped,
            "detailCounts": counts, "sourceJsonRetained": True,
        }

    @staticmethod
    def _source_sections(case: SupervisionCase) -> dict[str, list]:
        return {
            "objects": [item for item in (case.objects_json or []) if isinstance(item, dict)],
            "risks": [item for item in (case.risks_json or []) if isinstance(item, dict)],
            "penalties": [item for item in (case.penalties_json or []) if isinstance(item, dict)],
            "documents": [item for item in (case.documents_json or []) if isinstance(item, dict)],
        }

    def _insert(self, case: SupervisionCase, section: str, values: list[dict]) -> None:
        for index, value in enumerate(values, 1):
            if section == "objects":
                db.session.add(SupervisionCaseObject(
                    case_id=case.id, case_code=case.code,
                    object_type=self._text(value, "type", "objectType", default="其他"),
                    name=self._text(value, "name", "objectName", default=f"历史调查对象{index}"),
                    detail=self._text(value, "detail", "description", "department"),
                    risk_flag=bool(value.get("risk") or value.get("riskFlag")),
                    status=self._text(value, "status", default="investigating"), created_by=self.actor_id,
                ))
            elif section == "risks":
                db.session.add(SupervisionCaseRisk(
                    code=f"MIG-R-{case.code}-{index:03d}", case_id=case.id, case_code=case.code,
                    risk_type=self._text(value, "type", "riskType", default="历史案件风险"),
                    urgent=bool(value.get("urgent")),
                    description=self._text(value, "description", "content", default="历史案件风险记录"),
                    action=self._text(value, "action", "rectification", default="待补充整改要求"),
                    department=self._text(value, "department", "ownerDepartment", default=case.department or "待明确"),
                    due_date=self._date(value.get("dueDate"), case.accepted_at),
                    status=self._text(value, "status", default="进行中"),
                    progress_json=[], created_by=self.actor_id,
                ))
            elif section == "penalties":
                db.session.add(SupervisionCasePenalty(
                    code=f"MIG-P-{case.code}-{index:03d}", case_id=case.id, case_code=case.code,
                    subject_name=self._text(value, "name", "subjectName", default=f"历史处罚对象{index}"),
                    subject_type=self._text(value, "type", "subjectType", default="其他"),
                    suggestion=self._text(value, "suggestion", default="历史处罚建议"),
                    actual=self._text(value, "actual"), amount=self._decimal(value.get("amount")),
                    status=self._text(value, "status", default="待审批"),
                    direct_people=max(self._integer(value.get("directPeople")), 0),
                    accountability_people=max(self._integer(value.get("accountabilityPeople")), 0),
                    executed_at=self._optional_date(value.get("executedAt")), created_by=self.actor_id,
                ))
            elif section == "documents":
                db.session.add(SupervisionCaseDocument(
                    code=f"MIG-D-{case.code}-{index:03d}", case_id=case.id, case_code=case.code,
                    document_type=self._text(value, "type", "documentType", default="历史材料"),
                    name=self._text(value, "name", default=f"历史案件材料{index}"),
                    status=self._text(value, "status", default="已归档"),
                    category=self._text(value, "category", default="其他材料"),
                    version=max(self._integer(value.get("version"), 1), 1), created_by=self.actor_id,
                ))

    @staticmethod
    def _text(value: dict, *keys: str, default: str = "") -> str:
        for key in keys:
            result = str(value.get(key) or "").strip()
            if result:
                return result
        return default

    @staticmethod
    def _date(value: Any, accepted_at: date | None) -> date:
        parsed = SupervisionDetailMigration._optional_date(value)
        return parsed or (accepted_at or date.today()) + timedelta(days=90)

    @staticmethod
    def _optional_date(value: Any) -> date | None:
        try:
            return date.fromisoformat(str(value)) if value else None
        except ValueError:
            return None

    @staticmethod
    def _decimal(value: Any) -> Decimal:
        try:
            return max(Decimal(str(value or 0)), Decimal("0"))
        except InvalidOperation:
            return Decimal("0")

    @staticmethod
    def _integer(value: Any, default: int = 0) -> int:
        try:
            return int(value if value not in (None, "") else default)
        except (TypeError, ValueError):
            return default
