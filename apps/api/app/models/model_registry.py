from __future__ import annotations

from app.extensions import db
from app.models.system import TimestampMixin


class ModelProject(TimestampMixin, db.Model):
    __tablename__ = "v2_model_project"

    code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    name = db.Column(db.String(255), nullable=False, index=True)
    project_type = db.Column(db.String(64), nullable=False, default="风险监测模型", index=True)
    business_domain = db.Column(db.String(128), nullable=False, default="")
    owner = db.Column(db.String(128), nullable=False, default="")
    status = db.Column(db.String(24), nullable=False, default="planning", index=True)
    semantic_version = db.Column(db.String(32), nullable=False, default="V0.1")
    description = db.Column(db.Text, nullable=False, default="")

    run_cycle = db.Column(db.String(32), nullable=False, default="按需执行")
    cron_expression = db.Column(db.String(255), nullable=False, default="")
    schedule_window = db.Column(db.String(255), nullable=False, default="待配置")
    schedule_enabled = db.Column(db.Boolean, nullable=False, default=False)
    retry_enabled = db.Column(db.Boolean, nullable=False, default=False)
    retry_count = db.Column(db.Integer, nullable=False, default=0)
    timeout_minutes = db.Column(db.Integer, nullable=False, default=30)
    alert_owners = db.Column(db.String(500), nullable=False, default="")
    last_run_at = db.Column(db.DateTime)
    next_run_at = db.Column(db.DateTime)
    sync_pipeline_id = db.Column(db.Integer, index=True)
    health_note = db.Column(db.String(500), nullable=False, default="待完善逻辑与调度")

    model_logic = db.Column(db.Text, nullable=False, default="")
    input_scope = db.Column(db.Text, nullable=False, default="待配置")
    rules_json = db.Column(db.JSON, nullable=False, default=list)
    output_description = db.Column(db.Text, nullable=False, default="待配置")
    update_order = db.Column(db.Text, nullable=False, default="")
    validation_rule = db.Column(db.Text, nullable=False, default="待配置")
    parameters_json = db.Column(db.JSON, nullable=False, default=list)
    output_location = db.Column(db.String(1000), nullable=False, default="")
    maintenance_note = db.Column(db.Text, nullable=False, default="")
    legacy_id = db.Column(db.String(80), unique=True)
    ledger_category = db.Column(db.String(64), nullable=False, default="", index=True)
    monitor_cycle = db.Column(db.String(16), nullable=False, default="按需")
    cycle_note = db.Column(db.Text, nullable=False, default="")
    plan_detail = db.Column(db.Text, nullable=False, default="")
    code_backup = db.Column(db.Text, nullable=False, default="")
    code_note = db.Column(db.Text, nullable=False, default="")
    next_action = db.Column(db.String(1000), nullable=False, default="")
    assistant = db.Column(db.String(128), nullable=False, default="")
    plan_priority = db.Column(db.String(16), nullable=False, default="", index=True)
    planned_online_at = db.Column(db.DateTime)
    actual_online_at = db.Column(db.DateTime)
    progress = db.Column(db.Integer, nullable=False, default=0)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    version = db.Column(db.Integer, nullable=False, default=1)
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    updated_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    deleted_at = db.Column(db.DateTime)

    sql_versions = db.relationship("ModelSqlVersion", back_populates="project", cascade="all, delete-orphan", lazy="selectin")
    dependencies = db.relationship("ModelDependencyStep", back_populates="project", cascade="all, delete-orphan", lazy="selectin")
    runs = db.relationship("ModelRunRecord", back_populates="project", cascade="all, delete-orphan", lazy="selectin")
    revisions = db.relationship("ModelProjectRevision", back_populates="project", cascade="all, delete-orphan", lazy="selectin")
    steps = db.relationship("ModelProjectStep", back_populates="project", cascade="all, delete-orphan", lazy="selectin")
    executions = db.relationship("ModelProjectExecution", back_populates="project", cascade="all, delete-orphan", lazy="selectin")

    @property
    def latest_sql(self):
        return max(self.sql_versions, key=lambda row: row.version_no, default=None)

    def to_dict(self, include_detail: bool = True) -> dict:
        latest_sql = self.latest_sql
        rows = sorted(self.runs, key=lambda row: row.started_at, reverse=True)
        data = {
            "id": self.id, "code": self.code, "name": self.name, "projectType": self.project_type,
            "businessDomain": self.business_domain, "owner": self.owner, "status": self.status,
            "version": self.semantic_version, "lockVersion": self.version, "description": self.description,
            "runCycle": self.run_cycle, "cron": self.cron_expression, "scheduleWindow": self.schedule_window,
            "scheduleEnabled": self.schedule_enabled, "retryEnabled": self.retry_enabled,
            "retryCount": self.retry_count, "timeoutMinutes": self.timeout_minutes,
            "alertOwners": self.alert_owners, "lastRunDate": self.last_run_at.isoformat(sep=" ", timespec="minutes") if self.last_run_at else "",
            "nextRunDate": self.next_run_at.isoformat(sep=" ", timespec="minutes") if self.next_run_at else "",
            "syncPipelineId": self.sync_pipeline_id,
            "healthNote": self.health_note, "updatedAt": self.updated_at.isoformat(),
            "runCount": len(rows), "latestRunStatus": rows[0].status if rows else "",
            "ledgerCategory": self.ledger_category or "", "monitorCycle": self.monitor_cycle or "",
            "nextAction": self.next_action or "", "progress": self.progress or 0,
            "assistant": self.assistant or "", "planPriority": self.plan_priority or "",
            "plannedOnlineDate": self.planned_online_at.date().isoformat() if self.planned_online_at else "",
            "actualOnlineDate": self.actual_online_at.date().isoformat() if self.actual_online_at else "",
            "pendingSteps": sum(step.status != "done" for step in self.steps),
            "needsAttention": self.needs_attention,
        }
        if include_detail:
            tables = [row.object_name for row in sorted(self.dependencies, key=lambda row: row.sequence_no) if row.dependency_type == "table"]
            procedures = [row.object_name for row in sorted(self.dependencies, key=lambda row: row.sequence_no) if row.dependency_type in {"procedure", "script"}]
            data.update({
                "modelLogic": self.model_logic, "inputScope": self.input_scope, "rules": self.rules_json or [],
                "outputDescription": self.output_description, "sqlCode": latest_sql.sql_code if latest_sql else "",
                "sqlVersion": latest_sql.version_no if latest_sql else 0,
                "sourceTables": "\n".join(tables), "procedure": "\n".join(procedures),
                "updateOrder": self.update_order, "validationRule": self.validation_rule,
                "parameters": self.parameters_json or [], "outputLocation": self.output_location,
                "maintenanceNote": self.maintenance_note,
                "dependencies": [row.to_dict() for row in sorted(self.dependencies, key=lambda row: row.sequence_no)],
                "runs": [row.to_dict() for row in rows],
                "cycleNote": self.cycle_note or "", "planDetail": self.plan_detail or "",
                "codeBackup": self.code_backup or "", "codeNote": self.code_note or "",
                "steps": [row.to_dict() for row in sorted(self.steps, key=lambda row: (row.sort_order, row.created_at))],
                "executions": [row.to_dict() for row in sorted(self.executions, key=lambda row: row.executed_at, reverse=True)],
                "sqlScripts": [row.to_dict() for row in sorted(self.sql_versions, key=lambda row: row.version_no)],
            })
        return data

    @property
    def needs_attention(self) -> bool:
        if any(step.status != "done" for step in self.steps):
            return True
        return self.status in {"maintenance", "developing"}


class ModelSqlVersion(TimestampMixin, db.Model):
    __tablename__ = "v2_model_sql_version"
    __table_args__ = (db.UniqueConstraint("project_id", "version_no", name="uq_v2_model_sql_version"),)

    project_id = db.Column(db.String(36), db.ForeignKey("v2_model_project.id", ondelete="CASCADE"), nullable=False, index=True)
    version_no = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(200), nullable=False, default="")
    sql_code = db.Column(db.Text, nullable=False, default="")
    change_note = db.Column(db.String(1000), nullable=False, default="")
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    project = db.relationship("ModelProject", back_populates="sql_versions")

    def to_dict(self) -> dict:
        return {"id": self.id, "versionNo": self.version_no, "title": self.title or "",
                "sqlCode": self.sql_code, "changeNote": self.change_note,
                "createdBy": self.created_by, "createdAt": self.created_at.isoformat()}


class ModelDependencyStep(TimestampMixin, db.Model):
    __tablename__ = "v2_model_dependency_step"
    __table_args__ = (db.UniqueConstraint("project_id", "sequence_no", name="uq_v2_model_dependency_sequence"),)

    project_id = db.Column(db.String(36), db.ForeignKey("v2_model_project.id", ondelete="CASCADE"), nullable=False, index=True)
    sequence_no = db.Column(db.Integer, nullable=False)
    dependency_type = db.Column(db.String(24), nullable=False, index=True)
    object_name = db.Column(db.String(500), nullable=False)
    description = db.Column(db.String(1000), nullable=False, default="")
    required = db.Column(db.Boolean, nullable=False, default=True)
    project = db.relationship("ModelProject", back_populates="dependencies")

    def to_dict(self) -> dict:
        return {"id": self.id, "sequenceNo": self.sequence_no, "type": self.dependency_type,
                "objectName": self.object_name, "description": self.description, "required": self.required}


class ModelRunRecord(TimestampMixin, db.Model):
    __tablename__ = "v2_model_run_record"

    project_id = db.Column(db.String(36), db.ForeignKey("v2_model_project.id", ondelete="CASCADE"), nullable=False, index=True)
    run_code = db.Column(db.String(64), nullable=False, unique=True, index=True)
    sql_version_id = db.Column(db.String(36), db.ForeignKey("v2_model_sql_version.id"))
    started_at = db.Column(db.DateTime, nullable=False, index=True)
    finished_at = db.Column(db.DateTime)
    trigger_type = db.Column(db.String(32), nullable=False, default="手动执行")
    status = db.Column(db.String(24), nullable=False, default="queued", index=True)
    duration_seconds = db.Column(db.Integer, nullable=False, default=0)
    processed_rows = db.Column(db.Integer, nullable=False, default=0)
    operator_name = db.Column(db.String(128), nullable=False, default="")
    message = db.Column(db.String(1000), nullable=False, default="")
    log_text = db.Column(db.Text, nullable=False, default="")
    sync_run_id = db.Column(db.Integer, index=True)
    project = db.relationship("ModelProject", back_populates="runs")

    def to_dict(self) -> dict:
        seconds = self.duration_seconds or 0
        duration = f"{seconds // 60}分{seconds % 60}秒" if seconds >= 60 else f"{seconds}秒"
        return {"id": self.id, "runCode": self.run_code,
                "startedAt": self.started_at.isoformat(sep=" ", timespec="minutes"),
                "finishedAt": self.finished_at.isoformat(sep=" ", timespec="seconds") if self.finished_at else "",
                "trigger": self.trigger_type, "status": self.status, "duration": duration,
                "durationSeconds": seconds, "rows": self.processed_rows, "operator": self.operator_name,
                "message": self.message, "log": self.log_text, "sqlVersionId": self.sql_version_id or "",
                "syncRunId": self.sync_run_id}


class ModelProjectRevision(TimestampMixin, db.Model):
    __tablename__ = "v2_model_project_revision"
    __table_args__ = (db.UniqueConstraint("project_id", "revision_no", name="uq_v2_model_project_revision"),)

    project_id = db.Column(db.String(36), db.ForeignKey("v2_model_project.id", ondelete="CASCADE"), nullable=False, index=True)
    revision_no = db.Column(db.Integer, nullable=False)
    snapshot_json = db.Column(db.JSON, nullable=False)
    change_note = db.Column(db.String(1000), nullable=False, default="")
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    project = db.relationship("ModelProject", back_populates="revisions")

    def to_dict(self) -> dict:
        return {"id": self.id, "revisionNo": self.revision_no, "snapshot": self.snapshot_json,
                "changeNote": self.change_note, "createdBy": self.created_by, "createdAt": self.created_at.isoformat()}


class ModelProjectStep(TimestampMixin, db.Model):
    __tablename__ = "v2_model_project_step"

    project_id = db.Column(db.String(36), db.ForeignKey("v2_model_project.id", ondelete="CASCADE"), nullable=False, index=True)
    legacy_id = db.Column(db.String(80), unique=True)
    title = db.Column(db.String(200), nullable=False)
    detail = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="pending", index=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    done_at = db.Column(db.DateTime)
    project = db.relationship("ModelProject", back_populates="steps")

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "detail": self.detail or "", "status": self.status,
                "sortOrder": self.sort_order, "doneAt": self.done_at.isoformat() if self.done_at else ""}


class ModelProjectExecution(TimestampMixin, db.Model):
    __tablename__ = "v2_model_project_execution"

    project_id = db.Column(db.String(36), db.ForeignKey("v2_model_project.id", ondelete="CASCADE"), nullable=False, index=True)
    legacy_id = db.Column(db.String(80), unique=True)
    executed_at = db.Column(db.DateTime, nullable=False, index=True)
    result = db.Column(db.String(16), nullable=False, default="success")
    summary = db.Column(db.Text, nullable=False, default="")
    evidence_note = db.Column(db.Text, nullable=False, default="")
    project = db.relationship("ModelProject", back_populates="executions")

    def to_dict(self) -> dict:
        return {"id": self.id, "executedAt": self.executed_at.isoformat(sep=" ", timespec="minutes"),
                "result": self.result, "summary": self.summary or "", "evidenceNote": self.evidence_note or ""}
