from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class TimestampMixin:
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid4()))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


user_roles = db.Table(
    "v2_sys_user_role",
    db.Column("user_id", db.String(36), db.ForeignKey("v2_sys_user.id", ondelete="CASCADE"), primary_key=True),
    db.Column("role_id", db.String(36), db.ForeignKey("v2_sys_role.id", ondelete="CASCADE"), primary_key=True),
)
role_permissions = db.Table(
    "v2_sys_role_permission",
    db.Column("role_id", db.String(36), db.ForeignKey("v2_sys_role.id", ondelete="CASCADE"), primary_key=True),
    db.Column("permission_id", db.String(36), db.ForeignKey("v2_sys_permission.id", ondelete="CASCADE"), primary_key=True),
)


class SysUser(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_user"
    __table_args__ = (db.UniqueConstraint("source_system", "source_id", name="uq_v2_user_source"),)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    employee_no = db.Column(db.String(64), unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(64), nullable=False)
    email = db.Column(db.String(255))
    phone = db.Column(db.String(32))
    department_id = db.Column(db.String(64), index=True)
    status = db.Column(db.String(16), nullable=False, default="active", index=True)
    failed_login_count = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime)
    last_login_at = db.Column(db.DateTime)
    source_system = db.Column(db.String(32), index=True)
    source_id = db.Column(db.String(64))
    roles = db.relationship("SysRole", secondary=user_roles, back_populates="users", lazy="selectin")
    data_scopes = db.relationship("SysDataScope", back_populates="user", cascade="all, delete-orphan", lazy="selectin")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def permission_codes(self) -> set[str]:
        return {permission.code for role in self.roles for permission in role.permissions}

    def to_dict(self, include_access: bool = False) -> dict:
        data = {"id": self.id, "username": self.username, "employeeNo": self.employee_no, "name": self.name,
                "email": self.email, "phone": self.phone, "departmentId": self.department_id,
                "status": self.status, "lastLoginAt": self.last_login_at.isoformat() if self.last_login_at else None,
                "sourceSystem": self.source_system, "sourceId": self.source_id,
                "roles": [role.to_dict() for role in self.roles]}
        if include_access:
            data["permissions"] = sorted(self.permission_codes)
            data["dataScopes"] = [scope.to_dict() for scope in self.data_scopes]
        return data


class SysRole(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_role"
    code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(64), nullable=False)
    description = db.Column(db.String(255))
    users = db.relationship("SysUser", secondary=user_roles, back_populates="roles")
    permissions = db.relationship("SysPermission", secondary=role_permissions, back_populates="roles", lazy="selectin")

    def to_dict(self) -> dict:
        return {"id": self.id, "code": self.code, "name": self.name, "description": self.description,
                "permissions": [item.code for item in self.permissions], "userCount": len(self.users)}


class SysPermission(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_permission"
    code = db.Column(db.String(128), unique=True, nullable=False, index=True)
    name = db.Column(db.String(128), nullable=False)
    module = db.Column(db.String(64), nullable=False)
    roles = db.relationship("SysRole", secondary=role_permissions, back_populates="permissions")

    def to_dict(self) -> dict:
        return {"id": self.id, "code": self.code, "name": self.name, "module": self.module}


class SysDataScope(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_data_scope"
    user_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id", ondelete="CASCADE"), nullable=False, index=True)
    scope_type = db.Column(db.String(32), nullable=False, default="self")
    scope_value = db.Column(db.String(255))
    user = db.relationship("SysUser", back_populates="data_scopes")

    def to_dict(self) -> dict:
        return {"id": self.id, "type": self.scope_type, "value": self.scope_value}


class SysRevokedToken(db.Model):
    __tablename__ = "v2_sys_revoked_token"
    jti = db.Column(db.String(36), primary_key=True)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    revoked_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class BizAttachment(TimestampMixin, db.Model):
    __tablename__ = "v2_biz_attachment"
    business_type = db.Column(db.String(64), nullable=False, index=True)
    business_id = db.Column(db.String(64), nullable=False, index=True)
    original_name = db.Column(db.String(255), nullable=False)
    storage_key = db.Column(db.String(255), nullable=False, unique=True)
    mime_type = db.Column(db.String(128), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    sha256 = db.Column(db.String(64), nullable=False)
    category = db.Column(db.String(64), nullable=False, default="其他材料", index=True)
    version = db.Column(db.Integer, nullable=False, default=1)
    parent_id = db.Column(db.String(36), db.ForeignKey("v2_biz_attachment.id"), index=True)
    metadata_json = db.Column(db.JSON, nullable=False, default=dict)
    uploader_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    deleted_at = db.Column(db.DateTime)

    def to_dict(self) -> dict:
        return {"id": self.id, "businessType": self.business_type, "businessId": self.business_id,
                "name": self.original_name, "mimeType": self.mime_type, "size": self.size,
                "sha256": self.sha256, "category": self.category, "version": self.version,
                "parentId": self.parent_id, "metadata": self.metadata_json or {},
                "uploaderId": self.uploader_id, "createdAt": self.created_at.isoformat()}


class BizOperationLog(TimestampMixin, db.Model):
    __tablename__ = "v2_biz_operation_log"
    actor_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), index=True)
    action = db.Column(db.String(64), nullable=False, index=True)
    resource_type = db.Column(db.String(64), nullable=False)
    resource_id = db.Column(db.String(64))
    detail_json = db.Column(db.JSON)
    trace_id = db.Column(db.String(64), index=True)
    ip_address = db.Column(db.String(64))

    def to_dict(self) -> dict:
        return {"id": self.id, "actorId": self.actor_id, "action": self.action,
                "resourceType": self.resource_type, "resourceId": self.resource_id,
                "detail": self.detail_json, "traceId": self.trace_id, "createdAt": self.created_at.isoformat()}


class SysAsyncTask(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_async_task"
    task_type = db.Column(db.String(64), nullable=False, index=True)
    status = db.Column(db.String(16), nullable=False, default="pending", index=True)
    progress = db.Column(db.Integer, nullable=False, default=0)
    payload_json = db.Column(db.JSON)
    result_json = db.Column(db.JSON)
    error_message = db.Column(db.Text)
    creator_id = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False, index=True)
    started_at = db.Column(db.DateTime)
    finished_at = db.Column(db.DateTime)

    def to_dict(self) -> dict:
        return {"id": self.id, "type": self.task_type, "status": self.status, "progress": self.progress,
                "payload": self.payload_json, "result": self.result_json, "error": self.error_message,
                "creatorId": self.creator_id, "createdAt": self.created_at.isoformat()}


class SysDictionary(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_dictionary"
    __table_args__ = (db.UniqueConstraint("dict_type", "code", name="uq_v2_dictionary_type_code"),)
    dict_type = db.Column(db.String(64), nullable=False, index=True)
    code = db.Column(db.String(64), nullable=False)
    label = db.Column(db.String(128), nullable=False)
    value = db.Column(db.String(255))
    parent_code = db.Column(db.String(64))
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(16), nullable=False, default="active", index=True)
    description = db.Column(db.String(255))
    extra_json = db.Column(db.JSON)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "type": self.dict_type, "code": self.code, "label": self.label,
            "value": self.value, "parentCode": self.parent_code, "sortOrder": self.sort_order,
            "status": self.status, "description": self.description, "extra": self.extra_json or {},
            "updatedAt": self.updated_at.isoformat(),
        }


class SysParameter(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_parameter"
    key = db.Column(db.String(128), unique=True, nullable=False, index=True)
    group_code = db.Column(db.String(64), nullable=False, index=True)
    label = db.Column(db.String(128), nullable=False)
    value_payload = db.Column(db.Text)
    value_type = db.Column(db.String(16), nullable=False, default="string")
    encrypted = db.Column(db.Boolean, nullable=False, default=False)
    version = db.Column(db.Integer, nullable=False, default=1)
    description = db.Column(db.String(255))
    updated_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"))
    revisions = db.relationship(
        "SysParameterRevision", back_populates="parameter", cascade="all, delete-orphan", lazy="selectin"
    )


class SysParameterRevision(TimestampMixin, db.Model):
    __tablename__ = "v2_sys_parameter_revision"
    __table_args__ = (db.UniqueConstraint("parameter_id", "version", name="uq_v2_parameter_revision_version"),)
    parameter_id = db.Column(
        db.String(36), db.ForeignKey("v2_sys_parameter.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version = db.Column(db.Integer, nullable=False)
    value_payload = db.Column(db.Text)
    value_type = db.Column(db.String(16), nullable=False)
    encrypted = db.Column(db.Boolean, nullable=False, default=False)
    change_note = db.Column(db.String(255))
    changed_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    parameter = db.relationship("SysParameter", back_populates="revisions")


class PositionRiskVersion(TimestampMixin, db.Model):
    __tablename__ = "v2_risk_position_version"
    version_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(128), nullable=False)
    description = db.Column(db.String(500))
    status = db.Column(db.String(16), nullable=False, default="draft", index=True)
    source_version_id = db.Column(db.String(36), db.ForeignKey("v2_risk_position_version.id"))
    created_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"), nullable=False)
    published_by = db.Column(db.String(36), db.ForeignKey("v2_sys_user.id"))
    published_at = db.Column(db.DateTime)
    publish_note = db.Column(db.String(500))
    dimensions = db.relationship(
        "PositionRiskDimension", back_populates="version", cascade="all, delete-orphan",
        lazy="selectin", order_by="PositionRiskDimension.sort_order",
    )
    rules = db.relationship(
        "PositionRiskRule", back_populates="version", cascade="all, delete-orphan",
        lazy="selectin", order_by="PositionRiskRule.sort_order",
    )

    def to_dict(self, include_config: bool = False) -> dict:
        data = {
            "id": self.id, "versionCode": self.version_code, "name": self.name,
            "description": self.description, "status": self.status,
            "sourceVersionId": self.source_version_id, "createdBy": self.created_by,
            "publishedBy": self.published_by,
            "publishedAt": self.published_at.isoformat() if self.published_at else None,
            "publishNote": self.publish_note, "dimensionCount": len(self.dimensions),
            "ruleCount": len(self.rules), "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }
        if include_config:
            data["dimensions"] = [item.to_dict() for item in self.dimensions]
            data["rules"] = [item.to_dict() for item in self.rules]
        return data


class PositionRiskDimension(TimestampMixin, db.Model):
    __tablename__ = "v2_risk_position_dimension"
    __table_args__ = (db.UniqueConstraint("version_id", "code", name="uq_v2_position_dimension_code"),)
    version_id = db.Column(
        db.String(36), db.ForeignKey("v2_risk_position_version.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    code = db.Column(db.String(64), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    category = db.Column(db.String(64), nullable=False)
    description = db.Column(db.String(255))
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    version = db.relationship("PositionRiskVersion", back_populates="dimensions")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "code": self.code, "name": self.name, "category": self.category,
            "description": self.description, "sortOrder": self.sort_order, "enabled": self.enabled,
        }


class PositionRiskRule(TimestampMixin, db.Model):
    __tablename__ = "v2_risk_position_rule"
    __table_args__ = (db.UniqueConstraint("version_id", "code", name="uq_v2_position_rule_code"),)
    version_id = db.Column(
        db.String(36), db.ForeignKey("v2_risk_position_version.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    code = db.Column(db.String(64), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    description = db.Column(db.String(500))
    dimension_codes = db.Column(db.JSON, nullable=False)
    high_count = db.Column(db.Integer, nullable=False)
    high_medium_count = db.Column(db.Integer, nullable=False)
    medium_count = db.Column(db.Integer, nullable=False)
    medium_medium_count = db.Column(db.Integer, nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    version = db.relationship("PositionRiskVersion", back_populates="rules")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "code": self.code, "name": self.name,
            "description": self.description, "dimensionCodes": self.dimension_codes or [],
            "highRiskThreshold": {"count": self.high_count, "mediumCount": self.high_medium_count},
            "mediumRiskThreshold": {"count": self.medium_count, "mediumCount": self.medium_medium_count},
            "sortOrder": self.sort_order, "enabled": self.enabled,
        }
