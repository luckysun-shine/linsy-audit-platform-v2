from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin


class ManagementMetric(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_metric_definition"
    __table_args__ = (
        db.UniqueConstraint("year", "module", "name", name="uq_v2_mgmt_metric_year_module_name"),
    )

    year = db.Column(db.Integer, nullable=False, index=True)
    module = db.Column(db.String(32), nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    annual_target = db.Column(db.Numeric(18, 4), nullable=False, default=0)
    unit = db.Column(db.String(32), nullable=False, default="项")
    aggregation = db.Column(db.String(16), nullable=False, default="sum")
    status = db.Column(db.String(16), nullable=False, default="active", index=True)
    version = db.Column(db.Integer, nullable=False, default=1)
    creator_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    values = db.relationship(
        "ManagementMetricMonthValue", back_populates="metric", cascade="all, delete-orphan", lazy="selectin"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id, "year": self.year, "module": self.module, "name": self.name,
            "annualTarget": float(self.annual_target or 0), "unit": self.unit,
            "aggregation": self.aggregation, "status": self.status, "version": self.version,
            "createdAt": self.created_at.isoformat(), "updatedAt": self.updated_at.isoformat(),
        }


class ManagementMetricMonthValue(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_metric_month_value"
    __table_args__ = (
        db.UniqueConstraint("metric_id", "period", name="uq_v2_mgmt_metric_period"),
    )

    metric_id = db.Column(
        db.String(36), db.ForeignKey("v2_mgmt_metric_definition.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period = db.Column(db.String(7), nullable=False, index=True)
    plan_value = db.Column(db.Numeric(18, 4))
    actual_value = db.Column(db.Numeric(18, 4))
    note = db.Column(db.Text)
    source = db.Column(db.String(500))
    version = db.Column(db.Integer, nullable=False, default=1)
    updated_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    metric = db.relationship("ManagementMetric", back_populates="values")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "metricId": self.metric_id, "period": self.period,
            "planValue": float(self.plan_value) if self.plan_value is not None else None,
            "actualValue": float(self.actual_value) if self.actual_value is not None else None,
            "note": self.note or "", "source": self.source or "", "version": self.version,
            "updatedAt": self.updated_at.isoformat(),
        }


class ManagementWorkDetail(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_work_detail"

    detail_type = db.Column(db.String(32), nullable=False, index=True)
    period = db.Column(db.String(7), index=True)
    business_code = db.Column(db.String(64), index=True)
    title = db.Column(db.String(500), nullable=False)
    department = db.Column(db.String(128), index=True)
    owner = db.Column(db.String(128), index=True)
    status = db.Column(db.String(32), nullable=False, default="pending", index=True)
    occurred_on = db.Column(db.Date)
    closed_on = db.Column(db.Date)
    amount = db.Column(db.Numeric(18, 2))
    data_json = db.Column(db.JSON, nullable=False, default=dict)
    source_import_batch_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_batch.id"), index=True)
    source_import_row_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_row.id"))
    version = db.Column(db.Integer, nullable=False, default=1)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    updated_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    deleted_at = db.Column(db.DateTime)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "detailType": self.detail_type, "period": self.period,
            "businessCode": self.business_code, "title": self.title,
            "department": self.department, "owner": self.owner, "status": self.status,
            "occurredOn": self.occurred_on.isoformat() if self.occurred_on else None,
            "closedOn": self.closed_on.isoformat() if self.closed_on else None,
            "amount": float(self.amount) if self.amount is not None else None,
            "data": self.data_json or {}, "version": self.version,
            "createdAt": self.created_at.isoformat(), "updatedAt": self.updated_at.isoformat(),
        }


class ManagementConsultation(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_consultation"
    __table_args__ = (
        db.UniqueConstraint("registration_code", name="uq_v2_mgmt_consultation_code"),
    )

    registration_code = db.Column(db.String(64), nullable=False, index=True)
    period = db.Column(db.String(7), nullable=False, index=True)
    module = db.Column(db.String(32), nullable=False, index=True)
    department = db.Column(db.String(128), nullable=False, index=True)
    requester = db.Column(db.String(128), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(32), nullable=False, index=True)
    status = db.Column(db.String(32), nullable=False, default="pending", index=True)
    handler = db.Column(db.String(128), index=True)
    handling_opinion = db.Column(db.Text)
    conclusion = db.Column(db.Text)
    notes = db.Column(db.Text)
    source_import_batch_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_batch.id"), index=True)
    source_import_row_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_row.id"))
    version = db.Column(db.Integer, nullable=False, default=1)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    updated_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    deleted_at = db.Column(db.DateTime)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "code": self.registration_code, "consultMonth": self.period,
            "module": self.module, "department": self.department, "requester": self.requester,
            "content": self.content, "category": self.category, "status": self.status,
            "handler": self.handler or "", "handlingOpinion": self.handling_opinion or "",
            "result": self.conclusion or "", "notes": self.notes or "", "version": self.version,
            "createdAt": self.created_at.isoformat(), "updatedAt": self.updated_at.isoformat(),
        }


class ManagementMonthlyPlan(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_monthly_plan"
    __table_args__ = (db.UniqueConstraint("business_code", name="uq_v2_mgmt_monthly_plan_code"),)

    business_code = db.Column(db.String(64), nullable=False, index=True)
    period = db.Column(db.String(7), nullable=False, index=True)
    sequence_no = db.Column(db.Integer, nullable=False, default=1)
    module = db.Column(db.String(32), nullable=False, index=True)
    primary_project = db.Column(db.String(255), nullable=False)
    secondary_plan = db.Column(db.Text, nullable=False)
    deliverable = db.Column(db.Text, nullable=False)
    owner = db.Column(db.String(128), nullable=False, index=True)
    collaborators = db.Column(db.String(500))
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date, index=True)
    actual_completion_date = db.Column(db.Date)
    status = db.Column(db.String(24), nullable=False, default="pending", index=True)
    progress = db.Column(db.Integer, nullable=False, default=0)
    notes = db.Column(db.Text)
    support_needed = db.Column(db.Text)
    source_plan_id = db.Column(db.String(36), db.ForeignKey("v2_mgmt_monthly_plan.id"))
    source_import_batch_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_batch.id"), index=True)
    source_import_row_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_row.id"))
    version = db.Column(db.Integer, nullable=False, default=1)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    updated_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    deleted_at = db.Column(db.DateTime)
    progress_logs = db.relationship("ManagementPlanProgress", back_populates="plan", cascade="all, delete-orphan", lazy="selectin")

    def to_dict(self) -> dict:
        logs = sorted(self.progress_logs, key=lambda item: (item.review_no or 99, item.created_at))
        reviews = {item.review_no: item for item in logs if item.review_no in {1, 2}}
        return {
            "id": self.id, "code": self.business_code, "month": self.period,
            "sequence": self.sequence_no, "module": self.module,
            "primaryProject": self.primary_project, "secondaryPlan": self.secondary_plan,
            "deliverable": self.deliverable, "owner": self.owner,
            "collaborators": self.collaborators or "",
            "startDate": self.start_date.isoformat() if self.start_date else "",
            "endDate": self.end_date.isoformat() if self.end_date else "",
            "actualCompletionDate": self.actual_completion_date.isoformat() if self.actual_completion_date else "",
            "status": self.status, "progress": self.progress, "notes": self.notes or "",
            "supportNeeded": self.support_needed or "", "version": self.version,
            "sourcePlanId": self.source_plan_id,
            "review1Status": reviews[1].status if 1 in reviews else "pending",
            "review1": reviews[1].content if 1 in reviews else "",
            "review2Status": reviews[2].status if 2 in reviews else "pending",
            "review2": reviews[2].content if 2 in reviews else "",
            "progressLogs": [item.to_dict() for item in logs],
            "createdAt": self.created_at.isoformat(), "updatedAt": self.updated_at.isoformat(),
        }


class ManagementPlanProgress(TimestampMixin, db.Model):
    __tablename__ = "v2_mgmt_plan_progress"
    __table_args__ = (db.UniqueConstraint("plan_id", "review_no", name="uq_v2_mgmt_plan_review_no"),)

    plan_id = db.Column(db.String(36), db.ForeignKey("v2_mgmt_monthly_plan.id", ondelete="CASCADE"), nullable=False, index=True)
    review_no = db.Column(db.Integer)
    status = db.Column(db.String(24), nullable=False, default="pending")
    progress = db.Column(db.Integer, nullable=False, default=0)
    content = db.Column(db.Text)
    risk_note = db.Column(db.Text)
    support_needed = db.Column(db.Text)
    recorded_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    plan = db.relationship("ManagementMonthlyPlan", back_populates="progress_logs")

    def to_dict(self) -> dict:
        return {"id": self.id, "reviewNo": self.review_no, "status": self.status,
                "progress": self.progress, "content": self.content or "", "riskNote": self.risk_note or "",
                "supportNeeded": self.support_needed or "", "createdAt": self.created_at.isoformat()}
