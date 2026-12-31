from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.extensions import db
from app.models import (
    AuditRectification,
    InboxReadState,
    ManagementMonthlyPlan,
    ModelRunRecord,
    SupervisionClue,
    WeeklyReport,
)
from app.models.system import utcnow
from app.services.parameter_store import get_parameter


def _item(key: str, title: str, detail: str, tone: str, path: str, category: str) -> dict:
    return {
        "key": key,
        "title": title,
        "detail": detail,
        "tone": tone,
        "path": path,
        "category": category,
    }


class InboxService:
    def __init__(self, user: Any):
        self.user = user
        self.today = date.today()

    def list_items(self) -> dict:
        enabled = get_parameter("notification.site_enabled", True)
        if enabled is False or enabled in {"false", "0", "False", 0}:
            return {"enabled": False, "items": [], "unreadCount": 0, "total": 0}

        items: list[dict] = []
        soon = self.today + timedelta(days=3)

        clues = db.session.scalars(
            db.select(SupervisionClue)
            .where(SupervisionClue.status.in_(["pending_assessment", "pending_assignment", "investigating"]))
            .order_by(SupervisionClue.deadline.asc())
            .limit(40)
        ).all()
        for row in clues:
            if row.deadline <= soon:
                late = row.deadline < self.today
                items.append(
                    _item(
                        f"clue:{row.code}",
                        row.title,
                        f"线索 {row.code} · {'已逾期' if late else '临期'} {row.deadline.isoformat()}",
                        "danger" if late else "warning",
                        "/supervision/clues",
                        "clue",
                    )
                )

        rectifications = db.session.scalars(
            db.select(AuditRectification)
            .where(AuditRectification.status.notin_(["completed", "closed", "cancelled"]))
            .order_by(AuditRectification.due_date.asc())
            .limit(40)
        ).all()
        for row in rectifications:
            due = getattr(row, "due_date", None)
            if due and due < self.today:
                items.append(
                    _item(
                        f"rectification:{row.code if hasattr(row, 'code') else row.id}",
                        getattr(row, "title", None) or getattr(row, "name", None) or "整改事项",
                        f"整改逾期 · 截止日期 {due.isoformat()}",
                        "danger",
                        "/audit/rectifications",
                        "rectification",
                    )
                )

        runs = db.session.scalars(
            db.select(ModelRunRecord)
            .where(ModelRunRecord.status.in_(["failed", "error"]))
            .order_by(ModelRunRecord.created_at.desc())
            .limit(20)
        ).all()
        for row in runs:
            items.append(
                _item(
                    f"model-run:{row.id}",
                    getattr(row, "run_code", None) or "模型运行失败",
                    getattr(row, "message", None) or "模型运行失败，需处理",
                    "danger",
                    "/models/projects",
                    "model",
                )
            )

        reports = db.session.scalars(
            db.select(WeeklyReport)
            .where(WeeklyReport.risk_count > 0)
            .order_by(WeeklyReport.updated_at.desc())
            .limit(15)
        ).all()
        for row in reports:
            items.append(
                _item(
                    f"weekly:{row.id}",
                    row.subject or "部门周报风险",
                    f"{row.department or ''} · 风险 {row.risk_count} 项",
                    "warning",
                    "/management/weekly-overview",
                    "weekly",
                )
            )

        plans = db.session.scalars(
            db.select(ManagementMonthlyPlan)
            .where(ManagementMonthlyPlan.status.in_(["risk", "overdue", "active", "in_progress"]))
            .order_by(ManagementMonthlyPlan.end_date.asc())
            .limit(20)
        ).all()
        for row in plans:
            if row.status in {"completed", "cancelled"}:
                continue
            late = bool(row.end_date and row.end_date < self.today)
            if late or row.status in {"risk", "overdue"}:
                items.append(
                    _item(
                        f"plan:{row.id}",
                        row.primary_project or "月度计划",
                        f"{row.module} · {'已逾期' if late else row.status}",
                        "danger" if late else "warning",
                        "/management/monthly-plan",
                        "plan",
                    )
                )

        # Deduplicate by key and cap.
        seen: set[str] = set()
        unique: list[dict] = []
        for item in items:
            if item["key"] in seen:
                continue
            seen.add(item["key"])
            unique.append(item)
        unique = unique[:50]

        read_keys = set()
        user_id = getattr(self.user, "id", None)
        if user_id and unique:
            keys = [item["key"] for item in unique]
            rows = db.session.scalars(
                db.select(InboxReadState).where(
                    InboxReadState.user_id == user_id,
                    InboxReadState.item_key.in_(keys),
                )
            ).all()
            read_keys = {row.item_key for row in rows}

        for item in unique:
            item["read"] = item["key"] in read_keys

        unread = sum(1 for item in unique if not item["read"])
        return {
            "enabled": True,
            "items": unique,
            "unreadCount": unread,
            "total": len(unique),
            "persisted": True,
        }

    def mark_read(self, item_key: str) -> dict:
        user_id = getattr(self.user, "id", None)
        if not user_id:
            return {"persisted": False, "itemKey": item_key}
        key = str(item_key or "").strip()
        if not key:
            return {"persisted": False, "itemKey": item_key}
        row = db.session.scalar(
            db.select(InboxReadState).where(
                InboxReadState.user_id == user_id,
                InboxReadState.item_key == key,
            )
        )
        now = utcnow()
        if row:
            row.read_at = now
            row.updated_at = now
        else:
            db.session.add(InboxReadState(user_id=user_id, item_key=key, read_at=now))
        db.session.commit()
        return {"persisted": True, "itemKey": key, "readAt": now.isoformat()}
