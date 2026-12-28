from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin


class AuditProject(TimestampMixin, db.Model):
    __tablename__ = "v2_audit_project"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    name = db.Column(db.String(255), nullable=False, index=True)
    status = db.Column(db.String(32), nullable=False, default="进行中", index=True)
    owner = db.Column(db.String(128), index=True)
    members = db.Column(db.Text)
    project_type = db.Column(db.String(128))
    level = db.Column(db.String(32))
    source = db.Column(db.String(128))
    departments = db.Column(db.Text)
    start_date = db.Column(db.Date)
    planned_end_date = db.Column(db.Date)
    summary = db.Column(db.Text)
    direct_recovery = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    cost_recovery = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    raw_json = db.Column(db.JSON, nullable=False)
    source_import_batch_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_batch.id"), index=True)
    source_import_row_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_row.id"), unique=True)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class AuditIssue(TimestampMixin, db.Model):
    __tablename__ = "v2_audit_issue"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    project_id = db.Column(db.String(36), db.ForeignKey("v2_audit_project.id", ondelete="CASCADE"), nullable=False, index=True)
    project_code = db.Column(db.String(64), nullable=False, index=True)
    project_name = db.Column(db.String(255))
    auditor = db.Column(db.String(255))
    risk_l1 = db.Column(db.String(255))
    risk_l2 = db.Column(db.String(255))
    risk_l3 = db.Column(db.String(255))
    department_l1 = db.Column(db.String(255))
    department_l2 = db.Column(db.String(255))
    summary = db.Column(db.Text, nullable=False)
    detail = db.Column(db.Text)
    risk_level = db.Column(db.String(32), index=True)
    found_at = db.Column(db.Date)
    loss_amount = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    recoverable_amount = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    raw_json = db.Column(db.JSON, nullable=False)
    source_import_batch_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_batch.id"), index=True)
    source_import_row_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_row.id"), unique=True)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class AuditRectification(TimestampMixin, db.Model):
    __tablename__ = "v2_audit_rectification"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    project_id = db.Column(db.String(36), db.ForeignKey("v2_audit_project.id", ondelete="CASCADE"), nullable=False, index=True)
    project_code = db.Column(db.String(64), nullable=False, index=True)
    project_name = db.Column(db.String(255))
    title = db.Column(db.Text, nullable=False)
    department_l1 = db.Column(db.String(255))
    department_l2 = db.Column(db.String(255))
    owner = db.Column(db.String(255), index=True)
    collaborators = db.Column(db.String(255))
    auditor = db.Column(db.String(255))
    rectification_type = db.Column(db.String(255))
    risk_level = db.Column(db.String(32))
    completion_note = db.Column(db.Text)
    issue_codes_json = db.Column(db.JSON, nullable=False, default=list)
    due_date = db.Column(db.Date)
    completed_at = db.Column(db.Date)
    status = db.Column(db.String(64), nullable=False, index=True)
    urgency = db.Column(db.String(64))
    expected_direct_recovery = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    expected_cost_recovery = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    actual_direct_recovery = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    actual_cost_recovery = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    recovery_period = db.Column(db.String(16))
    monthly_recovery = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    notes = db.Column(db.Text)
    raw_json = db.Column(db.JSON, nullable=False)
    source_import_batch_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_batch.id"), index=True)
    source_import_row_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_row.id"), unique=True)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class SupervisionCase(TimestampMixin, db.Model):
    __tablename__ = "v2_supervision_case"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    name = db.Column(db.String(500), nullable=False, index=True)
    source = db.Column(db.String(500))
    nature = db.Column(db.String(255))
    case_type = db.Column(db.String(255))
    investigation_line = db.Column(db.String(255))
    lead = db.Column(db.String(255), index=True)
    assistants = db.Column(db.Text)
    accepted_at = db.Column(db.Date)
    description = db.Column(db.Text)
    department = db.Column(db.Text)
    status = db.Column(db.String(64), nullable=False, index=True)
    closed_at = db.Column(db.Date)
    has_risk = db.Column(db.Boolean, nullable=False, default=False)
    source_detail = db.Column(db.Text)
    conclusion = db.Column(db.Text)
    suggestion = db.Column(db.Text)
    penalty_amount = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    recovery_amount = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    cost_reduction_amount = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    direct_people = db.Column(db.Integer, nullable=False, default=0)
    accountability_people = db.Column(db.Integer, nullable=False, default=0)
    objects_json = db.Column(db.JSON, nullable=False, default=list)
    risks_json = db.Column(db.JSON, nullable=False, default=list)
    penalties_json = db.Column(db.JSON, nullable=False, default=list)
    documents_json = db.Column(db.JSON, nullable=False, default=list)
    activities_json = db.Column(db.JSON, nullable=False, default=list)
    raw_header_json = db.Column(db.JSON, nullable=False)
    source_import_batch_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_batch.id"), index=True)
    source_import_row_id = db.Column(db.String(36), db.ForeignKey("v2_sys_import_row.id"))
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class AuditRecovery(TimestampMixin, db.Model):
    __tablename__ = "v2_audit_recovery"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    project_id = db.Column(db.String(36), db.ForeignKey("v2_audit_project.id", ondelete="CASCADE"), nullable=False, index=True)
    project_code = db.Column(db.String(64), nullable=False, index=True)
    project_name = db.Column(db.String(255), nullable=False)
    period = db.Column(db.String(7), nullable=False, index=True)
    recovery_type = db.Column(db.String(16), nullable=False, index=True)
    amount = db.Column(db.Numeric(20, 2), nullable=False)
    basis = db.Column(db.Text, nullable=False)
    confirmer = db.Column(db.String(255), nullable=False)
    auditor = db.Column(db.String(255))
    status = db.Column(db.String(32), nullable=False, default="pending_business", index=True)
    evidence_count = db.Column(db.Integer, nullable=False, default=0)
    confirmed_at = db.Column(db.Date)
    activity_json = db.Column(db.JSON, nullable=False, default=list)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class AuditRectificationProgress(TimestampMixin, db.Model):
    __tablename__ = "v2_audit_rectification_progress"

    task_id = db.Column(db.String(36), db.ForeignKey("v2_audit_rectification.id", ondelete="CASCADE"), nullable=False, index=True)
    task_code = db.Column(db.String(64), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    attachments_json = db.Column(db.JSON, nullable=False, default=list)
    operator_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    operator_name = db.Column(db.String(255), nullable=False)


class SupervisionCaseTimeline(TimestampMixin, db.Model):
    __tablename__ = "v2_supervision_case_timeline"

    case_id = db.Column(db.String(36), db.ForeignKey("v2_supervision_case.id", ondelete="CASCADE"), nullable=False, index=True)
    case_code = db.Column(db.String(64), nullable=False, index=True)
    event_type = db.Column(db.String(64), nullable=False, default="progress", index=True)
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)
    attachment_count = db.Column(db.Integer, nullable=False, default=0)
    operator_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    operator_name = db.Column(db.String(255), nullable=False)


class SupervisionCaseObject(TimestampMixin, db.Model):
    __tablename__ = "v2_supervision_case_object"

    case_id = db.Column(db.String(36), db.ForeignKey("v2_supervision_case.id", ondelete="CASCADE"), nullable=False, index=True)
    case_code = db.Column(db.String(64), nullable=False, index=True)
    object_type = db.Column(db.String(64), nullable=False, index=True)
    name = db.Column(db.String(500), nullable=False, index=True)
    detail = db.Column(db.Text)
    risk_flag = db.Column(db.Boolean, nullable=False, default=False, index=True)
    profile_type = db.Column(db.String(32))
    profile_id = db.Column(db.String(64))
    status = db.Column(db.String(32), nullable=False, default="investigating", index=True)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class SupervisionCaseRisk(TimestampMixin, db.Model):
    __tablename__ = "v2_supervision_case_risk"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    case_id = db.Column(db.String(36), db.ForeignKey("v2_supervision_case.id", ondelete="CASCADE"), nullable=False, index=True)
    case_code = db.Column(db.String(64), nullable=False, index=True)
    risk_type = db.Column(db.String(255), nullable=False, index=True)
    urgent = db.Column(db.Boolean, nullable=False, default=False, index=True)
    description = db.Column(db.Text, nullable=False)
    action = db.Column(db.Text, nullable=False)
    department = db.Column(db.String(255), nullable=False, index=True)
    due_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(32), nullable=False, default="进行中", index=True)
    progress_json = db.Column(db.JSON, nullable=False, default=list)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class SupervisionCasePenalty(TimestampMixin, db.Model):
    __tablename__ = "v2_supervision_case_penalty"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    case_id = db.Column(db.String(36), db.ForeignKey("v2_supervision_case.id", ondelete="CASCADE"), nullable=False, index=True)
    case_code = db.Column(db.String(64), nullable=False, index=True)
    subject_name = db.Column(db.String(500), nullable=False, index=True)
    subject_type = db.Column(db.String(64), nullable=False)
    suggestion = db.Column(db.Text, nullable=False)
    actual = db.Column(db.Text)
    amount = db.Column(db.Numeric(20, 2), nullable=False, default=0)
    status = db.Column(db.String(32), nullable=False, default="待审批", index=True)
    direct_people = db.Column(db.Integer, nullable=False, default=0)
    accountability_people = db.Column(db.Integer, nullable=False, default=0)
    executed_at = db.Column(db.Date)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class SupervisionCaseDocument(TimestampMixin, db.Model):
    __tablename__ = "v2_supervision_case_document"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    case_id = db.Column(db.String(36), db.ForeignKey("v2_supervision_case.id", ondelete="CASCADE"), nullable=False, index=True)
    case_code = db.Column(db.String(64), nullable=False, index=True)
    document_type = db.Column(db.String(64), nullable=False, index=True)
    name = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(32), nullable=False, default="已归档", index=True)
    category = db.Column(db.String(64), nullable=False, index=True)
    version = db.Column(db.Integer, nullable=False, default=1)
    attachment_id = db.Column(db.String(36), db.ForeignKey("v2_biz_attachment.id"), index=True)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class SupervisionClue(TimestampMixin, db.Model):
    __tablename__ = "v2_supervision_clue"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    title = db.Column(db.String(500), nullable=False, index=True)
    source = db.Column(db.String(255), nullable=False)
    received_at = db.Column(db.Date, nullable=False, index=True)
    reporter_type = db.Column(db.String(64), nullable=False)
    reporter_identity = db.Column(db.String(255), nullable=False, default="")
    contact = db.Column(db.String(255), nullable=False, default="")
    sensitivity = db.Column(db.String(16), nullable=False, index=True)
    credibility = db.Column(db.Integer, nullable=False, default=50)
    status = db.Column(db.String(32), nullable=False, default="pending_assessment", index=True)
    owner = db.Column(db.String(255), index=True)
    department = db.Column(db.String(255), index=True)
    deadline = db.Column(db.Date, nullable=False, index=True)
    summary = db.Column(db.Text, nullable=False)
    related_objects_json = db.Column(db.JSON, nullable=False, default=list)
    case_code = db.Column(db.String(64), index=True)
    feedback = db.Column(db.Text)
    activity_json = db.Column(db.JSON, nullable=False, default=list)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)


class SupervisionVisit(TimestampMixin, db.Model):
    __tablename__ = "v2_supervision_visit"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    visited_at = db.Column(db.Date, nullable=False, index=True)
    visit_type = db.Column(db.String(128), nullable=False, index=True)
    visit_object = db.Column(db.String(500), nullable=False, index=True)
    region = db.Column(db.String(255), nullable=False)
    case_code = db.Column(db.String(64), index=True)
    purpose = db.Column(db.Text, nullable=False)
    participants_json = db.Column(db.JSON, nullable=False, default=list)
    owner = db.Column(db.String(255), nullable=False, index=True)
    summary = db.Column(db.Text, nullable=False)
    conclusion = db.Column(db.Text, nullable=False)
    follow_ups_json = db.Column(db.JSON, nullable=False, default=list)
    status = db.Column(db.String(32), nullable=False, default="submitted", index=True)
    attachment_count = db.Column(db.Integer, nullable=False, default=0)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
