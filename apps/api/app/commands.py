import click
import json
import secrets
from pathlib import Path
from flask import Flask
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models import SysDataScope, SysPermission, SysRole, SysUser


BASE_PERMISSIONS = [
    ("system:user:read", "查看用户", "系统管理"),
    ("system:user:write", "维护用户", "系统管理"),
    ("system:role:read", "查看角色权限", "系统管理"),
    ("system:role:write", "维护角色权限", "系统管理"),
    ("system:log:read", "查看操作日志", "系统管理"),
    ("system:config:read", "查看系统配置", "系统管理"),
    ("system:config:write", "维护系统配置", "系统管理"),
    ("system:position-risk:read", "查看岗位风险配置", "系统管理"),
    ("system:position-risk:write", "维护岗位风险草稿", "系统管理"),
    ("system:position-risk:publish", "发布岗位风险版本", "系统管理"),
    ("system:import:read", "查看导入批次", "系统管理"),
    ("system:import:write", "执行导入预检", "系统管理"),
    ("system:import:commit", "确认与回滚导入", "系统管理"),
    ("management:ledger:read", "查看部门管理台账", "管理驾驶舱"),
    ("management:ledger:write", "维护部门管理台账", "管理驾驶舱"),
    ("management:consultation:read", "查看咨询类工作台账", "管理驾驶舱"),
    ("management:consultation:write", "维护咨询类工作台账", "管理驾驶舱"),
    ("management:plan:read", "查看月度计划", "管理驾驶舱"),
    ("management:plan:write", "维护月度计划", "管理驾驶舱"),
    ("management:weekly:read", "查看部门周报", "管理驾驶舱"),
    ("management:weekly:write", "维护并分析部门周报", "管理驾驶舱"),
    ("management:dashboard:read", "查看角色化管理看板", "管理驾驶舱"),
    ("audit:workspace:read", "查看审计业务工作台", "审计业务台账"),
    ("audit:workspace:write", "维护审计业务工作台", "审计业务台账"),
    ("supervision:workspace:read", "查看监察案件、线索和走访", "监察管理"),
    ("supervision:workspace:write", "导入案件档案并维护线索、走访", "监察管理"),
    ("supervision:workspace:all", "查看全部监察业务和敏感内容", "监察管理"),
    ("supervision:clue:sensitive", "查看线索举报人敏感身份与联系方式", "监察管理"),
    ("graph:read", "查看合作商关系图谱", "监察管理"),
    ("supervision:case:approve", "（已停用）案件立案/结论审批改在 OA 办理", "监察案件台账"),
    ("supervision:case:archive", "（已停用）案件结案归档改在 OA 办理", "监察案件台账"),
    ("supervision:attachment:write", "（已停用）案件材料随 OA 导入展示，平台仅下载", "监察案件台账"),
    ("risk:governance:read", "查看风险分类、配置和覆盖率", "风险管理"),
    ("risk:governance:write", "维护风险分类和配置草稿", "风险管理"),
    ("risk:governance:publish", "发布风险配置版本", "风险管理"),
    ("risk:governance:execute", "执行风险评估任务", "风险管理"),
    ("risk:governance:all", "查看全部风险覆盖明细", "风险管理"),
    ("supervision:profile:read", "查看员工与合作商画像", "监察管理"),
    ("supervision:profile:write", "维护画像关注与处置", "监察管理"),
    ("supervision:profile:execute", "执行合作商风险评估", "监察管理"),
    ("supervision:profile:all", "查看全部画像敏感信息", "监察管理"),
    ("knowledge:document:read", "查看知识库文档", "知识库管理"),
    ("knowledge:document:write", "维护知识库文档草稿", "知识库管理"),
    ("knowledge:document:publish", "审核发布和废止知识文档", "知识库管理"),
    ("models:project:read", "查看模型项目台账", "模型列表"),
    ("models:project:write", "维护模型项目台账", "模型列表"),
    ("models:sql:read", "查看模型 SQL 版本", "模型列表"),
    ("models:sql:write", "维护模型 SQL 版本", "模型列表"),
    ("models:run:execute", "发起模型执行", "模型列表"),
    ("models:run:manage", "维护模型执行结果", "模型列表"),
    ("models:requirement:read", "查看数据需求台账", "模型列表"),
    ("models:requirement:write", "维护数据需求台账", "模型列表"),
    ("reports:catalog:read", "查看审监报表目录", "审监报表"),
    ("reports:subscription:write", "维护报表订阅", "审监报表"),
    ("reports:run:execute", "执行审监报表", "审监报表"),
    ("reports:run:manage", "管理报表运行记录", "审监报表"),
    ("tools:catalog:read", "查看审监工具目录", "审监工具"),
    ("tools:subscription:write", "维护工具订阅", "审监工具"),
    ("tools:run:execute", "执行审监工具", "审监工具"),
    ("tools:run:manage", "管理工具运行记录", "审监工具"),
    ("release:read", "查看上线准备状态", "上线管理"),
    ("release:execute", "执行上线准备检查", "上线管理"),
    ("release:approve", "审批上线切换", "上线管理"),
]


COMMON_STAFF_PERMISSIONS = {
    "risk:governance:read",
    "knowledge:document:read", "knowledge:document:write",
    "reports:catalog:read", "reports:subscription:write", "reports:run:execute",
    "tools:catalog:read", "tools:subscription:write", "tools:run:execute",
}
MANAGER_COMMON_PERMISSIONS = COMMON_STAFF_PERMISSIONS | {
    "management:dashboard:read",
    "management:ledger:read", "management:ledger:write",
    "management:consultation:read", "management:consultation:write",
    "management:plan:read", "management:plan:write",
    "management:weekly:read", "management:weekly:write",
    "knowledge:document:publish",
    "reports:run:manage", "tools:run:manage",
}
RETIRED_CASE_PERMISSIONS = {
    "supervision:case:approve",
    "supervision:case:archive",
    "supervision:attachment:write",
}

ROLE_TEMPLATES = {
    "audit_supervision_lead": (
        "审监负责人", "统筹审计、监察、数字化和风险管理工作",
        MANAGER_COMMON_PERMISSIONS | {
            code for code, _, _ in BASE_PERMISSIONS
            if code.startswith(("management:", "audit:", "supervision:", "risk:", "models:"))
            and code not in RETIRED_CASE_PERMISSIONS
        },
    ),
    "supervision_lead": (
        "监察负责人", "负责案件归档导入、举报线索、走访和监察画像管理（案件正式办理在 OA）",
        MANAGER_COMMON_PERMISSIONS | {
            code for code, _, _ in BASE_PERMISSIONS
            if code.startswith(("supervision:", "risk:governance:"))
            and code not in RETIRED_CASE_PERMISSIONS
        },
    ),
    "audit_lead": (
        "审计负责人", "负责审计项目、问题、整改和挽损管理",
        MANAGER_COMMON_PERMISSIONS | {
            "audit:workspace:read", "audit:workspace:write", "risk:governance:all",
        },
    ),
    "digital_lead": (
        "数字化负责人", "负责模型项目、数据需求和数字化支持工作",
        MANAGER_COMMON_PERMISSIONS | {
            code for code, _, _ in BASE_PERMISSIONS if code.startswith("models:")
        } | {"management:ledger:read", "management:consultation:read", "management:weekly:read"},
    ),
    "inspector": (
        "监察人员", "查看案件归档结果，办理举报线索、走访和画像处置",
        COMMON_STAFF_PERMISSIONS | {
            "management:dashboard:read", "supervision:workspace:read", "supervision:workspace:write",
            "supervision:profile:read", "supervision:profile:write", "supervision:profile:execute",
        },
    ),
    "auditor": (
        "审计人员", "办理审计项目、问题、整改和挽损事项",
        COMMON_STAFF_PERMISSIONS | {
            "management:dashboard:read", "audit:workspace:read", "audit:workspace:write",
        },
    ),
    "business_staff": (
        "全员", "使用风险管理、知识库、审监报表和审监工具",
        COMMON_STAFF_PERMISSIONS,
    ),
}


def _seed_access_catalog() -> tuple[dict[str, SysPermission], dict[str, SysRole]]:
    permission_by_code: dict[str, SysPermission] = {}
    for code, label, module in BASE_PERMISSIONS:
        permission = db.session.scalar(db.select(SysPermission).where(SysPermission.code == code))
        if not permission:
            permission = SysPermission(code=code, name=label, module=module)
            db.session.add(permission)
        else:
            permission.name, permission.module = label, module
        permission_by_code[code] = permission

    wildcard = db.session.scalar(db.select(SysPermission).where(SysPermission.code == "*"))
    if not wildcard:
        wildcard = SysPermission(code="*", name="全部权限", module="系统管理")
        db.session.add(wildcard)
    permission_by_code["*"] = wildcard
    db.session.flush()

    role_by_code: dict[str, SysRole] = {}
    admin_role = db.session.scalar(db.select(SysRole).where(SysRole.code == "platform_admin"))
    if not admin_role:
        admin_role = SysRole(code="platform_admin", name="平台管理员")
        db.session.add(admin_role)
    admin_role.name = "平台管理员"
    admin_role.description = "V2 平台最高管理角色"
    admin_role.permissions = [
        permission for code, permission in permission_by_code.items()
        if code not in RETIRED_CASE_PERMISSIONS
    ]
    role_by_code[admin_role.code] = admin_role

    for code, (name, description, permission_codes) in ROLE_TEMPLATES.items():
        role = db.session.scalar(db.select(SysRole).where(SysRole.code == code))
        if not role:
            role = SysRole(code=code, name=name)
            db.session.add(role)
        role.name, role.description = name, description
        role.permissions = [permission_by_code[item] for item in sorted(permission_codes)]
        role_by_code[code] = role
    for user in admin_role.users:
        if not any(scope.scope_type == "all" for scope in user.data_scopes):
            user.data_scopes = [SysDataScope(scope_type="all")]
    db.session.flush()
    return permission_by_code, role_by_code


def _upsert_admin(username: str, name: str, password: str, admin_role: SysRole) -> SysUser:
    if len(password) < 8:
        raise click.ClickException("密码至少 8 位")
    user = db.session.scalar(db.select(SysUser).where(SysUser.username == username))
    if not user:
        user = SysUser(username=username, name=name, status="active", password_hash="")
        db.session.add(user)
    user.name = name
    user.status = "active"
    user.set_password(password)
    user.roles = [admin_role]
    if not any(scope.scope_type == "all" for scope in user.data_scopes):
        user.data_scopes = [SysDataScope(scope_type="all")]
    return user


def register_commands(app: Flask) -> None:
    @app.cli.command("init-v2-system")
    @click.option("--admin-username", envvar="V2_BOOTSTRAP_ADMIN_USERNAME")
    @click.option("--admin-name", default="系统管理员", show_default=True)
    @click.option("--admin-password", envvar="V2_BOOTSTRAP_ADMIN_PASSWORD", hide_input=True)
    def init_v2_system(admin_username: str | None, admin_name: str, admin_password: str | None) -> None:
        """Idempotently initialize the complete V2 permission and role catalog."""
        if bool(admin_username) != bool(admin_password):
            raise click.ClickException("创建管理员时必须同时提供 --admin-username 和 --admin-password")
        permission_by_code, role_by_code = _seed_access_catalog()
        if admin_username and admin_password:
            _upsert_admin(admin_username.strip(), admin_name.strip(), admin_password, role_by_code["platform_admin"])
        db.session.commit()
        click.echo(
            f"V2 初始化完成：{len(permission_by_code)} 个权限点、{len(role_by_code)} 个标准角色；"
            + (f"管理员 {admin_username} 已创建/更新。" if admin_username else "未创建管理员账号。")
        )

    @app.cli.command("import-v2-workbook")
    @click.option("--kind", type=click.Choice(["audit", "supervision"]), required=True)
    @click.option("--file", "file_path", type=click.Path(exists=True, dir_okay=False, path_type=Path), required=True)
    @click.option("--confirm", default="", help="正式入库必须传入 IMPORT_V2_WORKBOOK。")
    def import_v2_workbook(kind: str, file_path: Path, confirm: str) -> None:
        """Import a verified audit or supervision workbook into the V2 database."""
        if confirm != "IMPORT_V2_WORKBOOK":
            raise click.ClickException("操作被拒绝：请同时传入 --confirm IMPORT_V2_WORKBOOK")
        from app.services.business_workbook_import import (
            commit_audit_workbook, commit_supervision_workbook, preflight_business_workbook,
        )

        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "system_migration"))
        if not actor:
            actor = SysUser(
                username="system_migration", name="数据迁移操作员", status="disabled",
                password_hash="", source_system="bootstrap", source_id="business-workbook-import",
            )
            actor.set_password(secrets.token_urlsafe(48))
            db.session.add(actor)
            db.session.commit()
        with file_path.open("rb") as source:
            upload = FileStorage(
                stream=source, filename=file_path.name,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            batch = preflight_business_workbook(upload, actor.id, kind)
        if batch.status != "ready":
            raise click.ClickException(json.dumps(batch.to_dict(), ensure_ascii=True, indent=2))
        batch = commit_audit_workbook(batch, actor.id) if kind == "audit" else commit_supervision_workbook(batch, actor.id)
        click.echo(json.dumps({
            "batchId": batch.id, "kind": kind, "status": batch.status,
            "total": batch.total_count, "valid": batch.valid_count,
            "errors": batch.error_count, "summary": batch.summary_json,
        }, ensure_ascii=True, indent=2))

    @app.cli.command("init-v2-admin")
    @click.option("--username", prompt=True)
    @click.option("--name", prompt="姓名")
    @click.password_option(confirmation_prompt=True)
    def init_v2_admin(username: str, name: str, password: str) -> None:
        """Create/update V2 permission data and the first administrator."""
        _, roles = _seed_access_catalog()
        _upsert_admin(username.strip(), name.strip(), password, roles["platform_admin"])
        db.session.commit()
        click.echo(f"V2 权限、标准角色及管理员 {username} 初始化完成。")

    @app.cli.command("init-v2-uat-users")
    @click.option("--password", envvar="V2_UAT_PASSWORD", required=True, prompt="UAT 账号初始密码", hide_input=True, help="UAT 账号统一初始密码，至少 8 位。")
    @click.option("--confirm", default="", help="正式写入必须传入 INIT_V2_UAT_USERS。")
    def init_v2_uat_users(password: str, confirm: str) -> None:
        """Idempotently create standard-role accounts for business UAT permission checks."""
        if confirm != "INIT_V2_UAT_USERS":
            raise click.ClickException("操作被拒绝：请同时传入 --confirm INIT_V2_UAT_USERS")
        if len(password) < 8:
            raise click.ClickException("密码至少 8 位")
        _, roles = _seed_access_catalog()
        roster = (
            ("uat_supervision_lead", "UAT监察负责人", "supervision_lead", "all"),
            ("uat_audit_lead", "UAT审计负责人", "audit_lead", "all"),
            ("uat_digital_lead", "UAT数字化负责人", "digital_lead", "all"),
            ("uat_inspector", "UAT监察人员", "inspector", "self"),
            ("uat_auditor", "UAT审计人员", "auditor", "self"),
            ("uat_staff", "UAT全员", "business_staff", "self"),
            ("uat_lead", "UAT审监负责人", "audit_supervision_lead", "all"),
        )
        created = updated = 0
        for username, name, role_code, scope_type in roster:
            role = roles.get(role_code)
            if not role:
                raise click.ClickException(f"缺少标准角色 {role_code}，请先执行 init-v2-system")
            user = db.session.scalar(db.select(SysUser).where(SysUser.username == username))
            if not user:
                user = SysUser(
                    username=username, name=name, status="active", password_hash="",
                    source_system="uat-seed", source_id=username,
                )
                db.session.add(user)
                created += 1
            else:
                user.name = name
                user.status = "active"
                updated += 1
            user.set_password(password)
            user.roles = [role]
            user.data_scopes = [SysDataScope(scope_type=scope_type)]
        db.session.commit()
        click.echo(json.dumps({
            "created": created,
            "updated": updated,
            "accounts": [
                {"username": username, "name": name, "role": role_code, "scope": scope_type}
                for username, name, role_code, scope_type in roster
            ],
            "note": "仅用于测试/UAT 环境。正式上线前请停用或改密，并完成真实业务账号导入。",
        }, ensure_ascii=False, indent=2))

    @app.cli.command("dispatch-model-schedules")
    @click.option("--limit", default=20, show_default=True, help="本轮最多触发的到期模型数量。")
    @click.option("--sync-pending/--no-sync-pending", default=True, show_default=True, help="同时回写进行中的同步运行状态。")
    def dispatch_model_schedules(limit: int, sync_pending: bool) -> None:
        """Dispatch due model projects that have schedule_enabled and next_run_at <= now."""
        from app.services.model_schedule import dispatch_due_model_projects, sync_pending_model_runs

        payload = {}
        if sync_pending:
            payload["sync"] = sync_pending_model_runs()
        payload["dispatch"] = dispatch_due_model_projects(limit=max(1, int(limit)))
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))

    @app.cli.command("dispatch-ops-operation-tasks")
    @click.option("--limit", default=20, show_default=True, help="本轮最多推进的任务数量。")
    @click.option("--rounds", default=3, show_default=True, help="连续推进轮数，便于一次跑完 queued→completed。")
    def dispatch_ops_operation_tasks(limit: int, rounds: int) -> None:
        """Advance queued/running report export and tool operation tasks."""
        from app.services.ops_operation_executor import dispatch_ops_operation_tasks as dispatch_ops

        result = dispatch_ops(limit=max(1, int(limit)), rounds=max(1, int(rounds)))
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))

    @app.cli.command("normalize-supervision-details")
    @click.option("--apply", "apply_changes", is_flag=True, help="将历史 JSON 案件明细写入结构化明细表。")
    @click.option("--confirm", default="", help="正式执行必须传入 NORMALIZE_SUPERVISION_DETAILS。")
    def normalize_supervision_details(apply_changes: bool, confirm: str) -> None:
        """Preview or normalize imported supervision detail JSON."""
        from app.services.supervision_detail_migration import SupervisionDetailMigration

        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "system_migration"))
        if not actor:
            raise click.ClickException("缺少 system_migration 迁移账号，请先执行一次业务工作簿导入")
        service = SupervisionDetailMigration(actor.id)
        if not apply_changes:
            click.echo(json.dumps(service.preview(), ensure_ascii=False, indent=2))
            click.echo("DRY-RUN：未写入任何数据。")
            return
        if confirm != "NORMALIZE_SUPERVISION_DETAILS":
            raise click.ClickException("操作被拒绝：请同时传入 --confirm NORMALIZE_SUPERVISION_DETAILS")
        click.echo(json.dumps(service.apply(), ensure_ascii=False, indent=2))

    @app.cli.command("migrate-legacy-identities")
    @click.option("--apply", "apply_changes", is_flag=True, help="写入 V2 表；不传时仅预检。")
    @click.option("--rollback", "rollback_changes", is_flag=True, help="仅删除带 legacy 来源标识的 V2 迁移账号。")
    @click.option("--confirm", default="", help="写入时必须明确传入 APPLY_V2_IDENTITY。")
    @click.option("--allow-production", is_flag=True, help="允许在生产环境执行，仍需确认口令。")
    def migrate_legacy_identities(apply_changes: bool, rollback_changes: bool, confirm: str, allow_production: bool) -> None:
        """Preview or migrate legacy users/roles without modifying legacy tables."""
        from flask import current_app
        from app.services.identity_migration import LegacyIdentityMigration

        service = LegacyIdentityMigration()
        if apply_changes and rollback_changes:
            raise click.ClickException("--apply 与 --rollback 不能同时使用")
        if not apply_changes and not rollback_changes:
            click.echo(json.dumps(service.preview().to_dict(), ensure_ascii=False, indent=2))
            click.echo("DRY-RUN：未写入任何数据。")
            return
        expected = "ROLLBACK_V2_IDENTITY" if rollback_changes else "APPLY_V2_IDENTITY"
        if confirm != expected:
            raise click.ClickException(f"操作被拒绝：请同时传入 --confirm {expected}")
        if current_app.config["ENV_NAME"] == "production" and not allow_production:
            raise click.ClickException("生产环境写入被拒绝：应先在测试库演练；确需执行请增加 --allow-production")
        try:
            report = service.rollback_users() if rollback_changes else service.apply()
        except Exception:
            db.session.rollback()
            raise
        click.echo(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))

    @app.cli.command("import-legacy-risk-types")
    @click.option("--apply", "apply_changes", is_flag=True, help="写入 V2 风险类型库；不传时只统计旧库行数。")
    @click.option("--refresh", is_flag=True, help="用旧库内容覆盖相同 ID 的已有记录。")
    @click.option("--confirm", default="", help="正式写入必须传入 IMPORT_LEGACY_RISK_TYPES。")
    def import_legacy_risk_types(apply_changes: bool, refresh: bool, confirm: str) -> None:
        """Copy the legacy risk type library into V2. The legacy database is only read."""
        from app.services.legacy_risk_source import legacy_risk_database_uri, read_legacy_risk_types
        from app.services.risk_governance import RiskGovernanceService

        try:
            uri = legacy_risk_database_uri()
            types, histories = read_legacy_risk_types(uri)
        except Exception as error:
            raise click.ClickException(str(error)) from error
        summary = {
            "legacyTypes": len(types),
            "legacyActive": sum(bool(int(row.get("is_active") or 0)) for row in types),
            "legacyHistory": len(histories),
        }
        if not apply_changes:
            click.echo(json.dumps(summary, ensure_ascii=False, indent=2))
            click.echo("DRY-RUN：未写入任何数据。")
            return
        if confirm != "IMPORT_LEGACY_RISK_TYPES":
            raise click.ClickException("操作被拒绝：请同时传入 --confirm IMPORT_LEGACY_RISK_TYPES")
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "system_migration"))
        if not actor:
            actor = SysUser(
                username="system_migration", name="数据迁移操作员", status="disabled",
                password_hash="", source_system="bootstrap", source_id="legacy-risk-types",
            )
            actor.set_password(secrets.token_urlsafe(48))
            db.session.add(actor)
            db.session.commit()
        result = RiskGovernanceService(actor).copy_legacy(types, histories, refresh=refresh)
        click.echo(json.dumps({**summary, **result}, ensure_ascii=False, indent=2))

    @app.cli.command("import-personal-ledger")
    @click.option("--file", "sqlite_path", type=click.Path(exists=True, dir_okay=False), default=r"D:\cursor_develop\personworks\audit-ai-workbench-ui\workbench-v2\data\workbench.db")
    @click.option("--apply", "apply_changes", is_flag=True, help="写入 V2 MySQL；不传时只统计。")
    @click.option("--refresh", is_flag=True, help="用个人工作台内容覆盖相同原编号的已有记录。")
    @click.option("--confirm", default="", help="正式写入必须传入 IMPORT_PERSONAL_LEDGER。")
    def import_personal_ledger_command(sqlite_path: str, apply_changes: bool, refresh: bool, confirm: str) -> None:
        """Copy the personal monitoring ledger and data requests into V2 MySQL."""
        from app.services.personal_ledger_import import import_personal_ledger, preview_personal_ledger

        try:
            summary = preview_personal_ledger(sqlite_path)
        except Exception as error:
            raise click.ClickException(f"无法读取个人工作台数据库：{error}") from error
        if not apply_changes:
            click.echo(json.dumps(summary, ensure_ascii=False, indent=2))
            click.echo("DRY-RUN：未写入任何数据。")
            return
        if confirm != "IMPORT_PERSONAL_LEDGER":
            raise click.ClickException("操作被拒绝：请同时传入 --confirm IMPORT_PERSONAL_LEDGER")
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "system_migration"))
        if not actor:
            actor = SysUser(
                username="system_migration", name="数据迁移操作员", status="disabled",
                password_hash="", source_system="bootstrap", source_id="personal-ledger",
            )
            actor.set_password(secrets.token_urlsafe(48))
            db.session.add(actor)
            db.session.commit()
        result = import_personal_ledger(sqlite_path, actor.id, refresh=refresh)
        click.echo(json.dumps({**summary, **result}, ensure_ascii=False, indent=2))

    @app.cli.command("import-monitor-project-ledger")
    @click.option(
        "--file", "excel_path", type=click.Path(exists=True, dir_okay=False),
        default=str(Path(__file__).resolve().parents[1] / "fixtures" / "审监监测台账_1103.xlsx"),
    )
    @click.option("--apply", "apply_changes", is_flag=True, help="写入 V2 MySQL；不传时只预检。")
    @click.option("--refresh", is_flag=True, help="用台账内容覆盖相同编号的已有记录。")
    @click.option("--confirm", default="", help="正式写入必须传入 IMPORT_MONITOR_PROJECT_LEDGER。")
    def import_monitor_project_ledger_command(excel_path: str, apply_changes: bool, refresh: bool, confirm: str) -> None:
        """Initialize model project ledger from 《审监监测台账》 Excel."""
        from app.services.monitor_project_ledger_import import (
            import_monitor_project_ledger, preview_monitor_project_ledger,
        )

        try:
            summary = preview_monitor_project_ledger(excel_path)
        except Exception as error:
            raise click.ClickException(f"无法读取审监监测台账：{error}") from error
        if not apply_changes:
            click.echo(json.dumps(summary, ensure_ascii=False, indent=2))
            click.echo("DRY-RUN：未写入任何数据。")
            return
        if confirm != "IMPORT_MONITOR_PROJECT_LEDGER":
            raise click.ClickException("操作被拒绝：请同时传入 --confirm IMPORT_MONITOR_PROJECT_LEDGER")
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "system_migration"))
        if not actor:
            actor = SysUser(
                username="system_migration", name="数据迁移操作员", status="disabled",
                password_hash="", source_system="bootstrap", source_id="monitor-project-ledger",
            )
            actor.set_password(secrets.token_urlsafe(48))
            db.session.add(actor)
            db.session.commit()
        result = import_monitor_project_ledger(excel_path, actor.id, refresh=refresh)
        click.echo(json.dumps({**summary, **result}, ensure_ascii=False, indent=2))

    @app.cli.command("setup-neo4j-indexes")
    def setup_neo4j_indexes() -> None:
        """Create Neo4j constraints/indexes for graph MVP (does not migrate full data)."""
        from app.services.neo4j_graph import Neo4jGraphService

        service = Neo4jGraphService()
        try:
            health = service.health()
            if health.get("status") != "UP":
                raise click.ClickException(f"Neo4j 不可用：{health.get('message')}")
            result = service.ensure_indexes()
            click.echo(json.dumps(result, ensure_ascii=False, indent=2))
        finally:
            service.close()
