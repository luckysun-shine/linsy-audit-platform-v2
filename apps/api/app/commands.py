import click
import json
from flask import Flask

from app.extensions import db
from app.models import SysPermission, SysRole, SysUser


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
    ("supervision:workspace:write", "维护监察案件、线索和走访", "监察管理"),
    ("supervision:workspace:all", "查看全部监察业务和敏感内容", "监察管理"),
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
]


def register_commands(app: Flask) -> None:
    @app.cli.command("init-v2-admin")
    @click.option("--username", prompt=True)
    @click.option("--name", prompt="姓名")
    @click.password_option(confirmation_prompt=True)
    def init_v2_admin(username: str, name: str, password: str) -> None:
        """Create/update V2 permission data and the first administrator."""
        if len(password) < 8:
            raise click.ClickException("密码至少 8 位")
        permissions = []
        for code, label, module in BASE_PERMISSIONS:
            permission = db.session.scalar(db.select(SysPermission).where(SysPermission.code == code))
            if not permission:
                permission = SysPermission(code=code, name=label, module=module)
                db.session.add(permission)
            permissions.append(permission)
        wildcard = db.session.scalar(db.select(SysPermission).where(SysPermission.code == "*"))
        if not wildcard:
            wildcard = SysPermission(code="*", name="全部权限", module="系统管理")
            db.session.add(wildcard)
        role = db.session.scalar(db.select(SysRole).where(SysRole.code == "platform_admin"))
        if not role:
            role = SysRole(code="platform_admin", name="平台管理员", description="V2 平台最高管理角色")
            db.session.add(role)
        role.permissions = [wildcard, *permissions]
        user = db.session.scalar(db.select(SysUser).where(SysUser.username == username))
        if not user:
            user = SysUser(username=username, name=name, status="active", password_hash="")
            db.session.add(user)
        user.name = name
        user.status = "active"
        user.set_password(password)
        user.roles = [role]
        db.session.commit()
        click.echo(f"V2 管理员 {username} 初始化完成。")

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
