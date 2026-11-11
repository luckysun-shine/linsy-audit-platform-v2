from app.extensions import db
from app.models import SysPermission, SysRole, SysUser
from app.commands import ROLE_TEMPLATES


def test_system_bootstrap_is_idempotent_and_complete(app):
    runner = app.test_cli_runner()
    first = runner.invoke(args=["init-v2-system"])
    second = runner.invoke(args=["init-v2-system"])
    assert first.exit_code == 0, first.output
    assert second.exit_code == 0, second.output

    with app.app_context():
        permission_codes = set(db.session.scalars(db.select(SysPermission.code)).all())
        role_codes = set(db.session.scalars(db.select(SysRole.code)).all())
        assert {"*", "release:approve", "reports:run:manage", "tools:run:manage"} <= permission_codes
        assert {"platform_admin", *ROLE_TEMPLATES} <= role_codes
        assert db.session.scalar(db.select(db.func.count(SysRole.id))) == len(ROLE_TEMPLATES) + 2


def test_system_bootstrap_can_create_admin_from_explicit_arguments(app):
    result = app.test_cli_runner().invoke(args=[
        "init-v2-system", "--admin-username", "bootstrap_admin",
        "--admin-name", "初始化管理员", "--admin-password", "Bootstrap123!",
    ])
    assert result.exit_code == 0, result.output
    with app.app_context():
        user = db.session.scalar(db.select(SysUser).where(SysUser.username == "bootstrap_admin"))
        assert user is not None
        assert user.check_password("Bootstrap123!")
        assert {role.code for role in user.roles} == {"platform_admin"}
        assert "*" in user.permission_codes
        assert [scope.scope_type for scope in user.data_scopes] == ["all"]


def test_system_bootstrap_rejects_partial_admin_arguments(app):
    result = app.test_cli_runner().invoke(args=["init-v2-system", "--admin-username", "broken"])
    assert result.exit_code != 0
    assert "必须同时提供" in result.output
