from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from sqlalchemy import inspect, text

from app.extensions import db
from app.models import BizOperationLog, SysDataScope, SysPermission, SysRole, SysUser


LEGACY_TABLES = {"users", "roles", "permissions", "user_roles", "role_permissions"}
SPECIAL_PERMISSIONS = {
    "clue_library_view_permission": ("supervision:clue:read", "查看举报投诉线索库", "监察管理"),
    "hr_attendance_permission": ("report:hr-attendance:read", "查看人事考勤报表", "审监报表"),
}


@dataclass
class IdentityMigrationReport:
    mode: str
    legacy_tables: dict[str, bool]
    legacy_users: int = 0
    legacy_roles: int = 0
    legacy_permissions: int = 0
    candidate_users: int = 0
    existing_users: int = 0
    created_users: int = 0
    created_roles: int = 0
    created_permissions: int = 0
    deleted_users: int = 0
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _slug(value: str, fallback: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9_-]+", "_", (value or "").strip()).strip("_").lower()
    return normalized[:80] or fallback


class LegacyIdentityMigration:
    """Read legacy identity tables and populate only V2-prefixed tables."""

    def table_state(self) -> dict[str, bool]:
        available = set(inspect(db.engine).get_table_names())
        return {name: name in available for name in sorted(LEGACY_TABLES)}

    def preview(self) -> IdentityMigrationReport:
        state = self.table_state()
        report = IdentityMigrationReport(mode="dry-run", legacy_tables=state)
        missing = [name for name, exists in state.items() if not exists]
        if missing:
            report.warnings.append(f"缺少旧身份表：{', '.join(missing)}")
            return report
        report.legacy_users = self._count("users")
        report.legacy_roles = self._count("roles")
        report.legacy_permissions = self._count("permissions")
        legacy_usernames = set(db.session.execute(text("SELECT username FROM users")).scalars())
        existing_usernames = set(db.session.execute(db.select(SysUser.username)).scalars())
        report.existing_users = len(legacy_usernames & existing_usernames)
        report.candidate_users = len(legacy_usernames - existing_usernames)
        if report.existing_users:
            report.warnings.append(f"{report.existing_users} 个 username 已存在于 V2，将默认跳过且不覆盖")
        return report

    def apply(self) -> IdentityMigrationReport:
        report = self.preview()
        report.mode = "apply"
        if not all(report.legacy_tables.values()):
            raise RuntimeError("旧身份表不完整，禁止执行迁移")

        permission_rows = db.session.execute(text(
            "SELECT id, name, display_name, module, action, is_active FROM permissions WHERE is_active = 1"
        )).mappings().all()
        role_rows = db.session.execute(text(
            "SELECT id, name, display_name, description, is_active FROM roles WHERE is_active = 1"
        )).mappings().all()
        user_rows = db.session.execute(text(
            "SELECT id, username, email, password_hash, real_name, phone, department, is_active, is_admin, "
            "clue_library_view_permission, hr_attendance_permission, last_login FROM users"
        )).mappings().all()
        role_permission_rows = db.session.execute(text("SELECT role_id, permission_id FROM role_permissions")).mappings().all()
        user_role_rows = db.session.execute(text("SELECT user_id, role_id FROM user_roles")).mappings().all()

        permission_by_legacy_id: dict[int, SysPermission] = {}
        for row in permission_rows:
            code = f"legacy:{_slug(row['name'], str(row['id']))}"
            permission = db.session.scalar(db.select(SysPermission).where(SysPermission.code == code))
            if not permission:
                permission = SysPermission(code=code, name=row["display_name"] or row["name"], module=row["module"] or "旧系统")
                db.session.add(permission)
                report.created_permissions += 1
            permission_by_legacy_id[row["id"]] = permission

        special_permissions = {field: self._ensure_permission(*definition, report) for field, definition in SPECIAL_PERMISSIONS.items()}
        wildcard = self._ensure_permission("*", "全部权限", "系统管理", report)
        platform_admin = self._ensure_role("platform_admin", "平台管理员", "V2 平台最高管理角色", report)
        platform_admin.permissions = list({item.code: item for item in [wildcard, *permission_by_legacy_id.values(), *special_permissions.values()]}.values())

        permission_ids_by_role: dict[int, list[int]] = {}
        for link in role_permission_rows:
            permission_ids_by_role.setdefault(link["role_id"], []).append(link["permission_id"])
        role_by_legacy_id: dict[int, SysRole] = {}
        for row in role_rows:
            role = self._ensure_role(f"legacy_{_slug(row['name'], str(row['id']))}", row["display_name"] or row["name"], row["description"], report)
            role.permissions = [permission_by_legacy_id[item] for item in permission_ids_by_role.get(row["id"], []) if item in permission_by_legacy_id]
            role_by_legacy_id[row["id"]] = role
        default_role = self._ensure_role("legacy_user", "旧系统普通用户", "从旧系统迁移且未配置角色的账号", report)

        role_ids_by_user: dict[int, list[int]] = {}
        for link in user_role_rows:
            role_ids_by_user.setdefault(link["user_id"], []).append(link["role_id"])
        existing = set(db.session.execute(db.select(SysUser.username)).scalars())
        for row in user_rows:
            if row["username"] in existing:
                continue
            roles = [role_by_legacy_id[item] for item in role_ids_by_user.get(row["id"], []) if item in role_by_legacy_id]
            if row["is_admin"]:
                roles.append(platform_admin)
            if not roles:
                roles.append(default_role)
            for field, permission in special_permissions.items():
                if row[field]:
                    special_role = self._ensure_role(f"legacy_{field}", permission.name, "旧系统专项权限映射", report)
                    special_role.permissions = [permission]
                    roles.append(special_role)
            user = SysUser(
                username=row["username"], employee_no=row["username"], password_hash=row["password_hash"],
                name=row["real_name"] or row["username"], email=row["email"], phone=row["phone"],
                department_id=row["department"], status="active" if row["is_active"] else "disabled",
                last_login_at=row["last_login"], source_system="legacy", source_id=str(row["id"]),
                roles=list({role.code: role for role in roles}.values()),
            )
            user.data_scopes = [SysDataScope(scope_type="all" if row["is_admin"] else ("department" if row["department"] else "self"), scope_value=None if row["is_admin"] else row["department"])]
            db.session.add(user)
            report.created_users += 1

        db.session.add(BizOperationLog(actor_id=None, action="migrate", resource_type="legacy_identity",
                                       detail_json=report.to_dict(), trace_id="cli-identity-migration"))
        db.session.commit()
        return report

    def rollback_users(self) -> IdentityMigrationReport:
        """Delete only V2 users carrying an explicit legacy source marker."""
        report = self.preview()
        report.mode = "rollback"
        migrated_users = db.session.scalars(db.select(SysUser).where(SysUser.source_system == "legacy")).all()
        report.deleted_users = len(migrated_users)
        for user in migrated_users:
            db.session.delete(user)
        db.session.add(BizOperationLog(actor_id=None, action="rollback", resource_type="legacy_identity",
                                       detail_json={"deletedUsers": report.deleted_users}, trace_id="cli-identity-rollback"))
        db.session.commit()
        return report

    @staticmethod
    def _count(table: str) -> int:
        if table not in LEGACY_TABLES:
            raise ValueError("Unsupported legacy table")
        return int(db.session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one())

    @staticmethod
    def _ensure_permission(code: str, name: str, module: str, report: IdentityMigrationReport) -> SysPermission:
        item = db.session.scalar(db.select(SysPermission).where(SysPermission.code == code))
        if not item:
            item = SysPermission(code=code, name=name, module=module)
            db.session.add(item)
            report.created_permissions += 1
        return item

    @staticmethod
    def _ensure_role(code: str, name: str, description: str | None, report: IdentityMigrationReport) -> SysRole:
        item = db.session.scalar(db.select(SysRole).where(SysRole.code == code))
        if not item:
            item = SysRole(code=code, name=name, description=description)
            db.session.add(item)
            report.created_roles += 1
        return item
