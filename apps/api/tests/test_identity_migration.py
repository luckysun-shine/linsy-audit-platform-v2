from sqlalchemy import text
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import SysUser
from app.services.identity_migration import LegacyIdentityMigration


def _create_legacy_identity_sample(app):
    with app.app_context():
        statements = [
            """CREATE TABLE users (
                id INTEGER PRIMARY KEY, username VARCHAR(80) UNIQUE NOT NULL, email VARCHAR(120) NOT NULL,
                password_hash VARCHAR(255) NOT NULL, real_name VARCHAR(50), phone VARCHAR(20), department VARCHAR(100),
                is_active BOOLEAN, is_admin BOOLEAN, clue_library_view_permission BOOLEAN,
                hr_attendance_permission BOOLEAN, last_login DATETIME)""",
            """CREATE TABLE roles (id INTEGER PRIMARY KEY, name VARCHAR(50), display_name VARCHAR(100),
                description TEXT, is_active BOOLEAN)""",
            """CREATE TABLE permissions (id INTEGER PRIMARY KEY, name VARCHAR(100), display_name VARCHAR(100),
                module VARCHAR(50), action VARCHAR(50), is_active BOOLEAN)""",
            "CREATE TABLE user_roles (user_id INTEGER, role_id INTEGER)",
            "CREATE TABLE role_permissions (role_id INTEGER, permission_id INTEGER)",
        ]
        for statement in statements:
            db.session.execute(text(statement))
        db.session.execute(text("INSERT INTO permissions VALUES (1,'audit_project_read','查看审计项目','审计业务','read',1)"))
        db.session.execute(text("INSERT INTO roles VALUES (1,'auditor','审计人员','负责审计项目',1)"))
        db.session.execute(text("INSERT INTO role_permissions VALUES (1,1)"))
        db.session.execute(text("INSERT INTO users VALUES (1,'legacy01','legacy@example.com',:password,'旧用户','13800000000','审计监察部',1,0,1,0,NULL)"),
                           {"password": generate_password_hash("Legacy123!")})
        db.session.execute(text("INSERT INTO user_roles VALUES (1,1)"))
        db.session.commit()


def test_identity_preview_is_read_only(app):
    _create_legacy_identity_sample(app)
    with app.app_context():
        report = LegacyIdentityMigration().preview()
        assert report.mode == "dry-run"
        assert report.legacy_users == 1
        assert report.candidate_users == 1
        assert db.session.scalar(db.select(SysUser).where(SysUser.username == "legacy01")) is None


def test_identity_apply_only_populates_v2_tables(app):
    _create_legacy_identity_sample(app)
    with app.app_context():
        report = LegacyIdentityMigration().apply()
        user = db.session.scalar(db.select(SysUser).where(SysUser.username == "legacy01"))
        assert report.created_users == 1
        assert user is not None and user.check_password("Legacy123!")
        assert user.employee_no == "legacy01"
        assert user.source_system == "legacy" and user.source_id == "1"
        assert user.department_id == "审计监察部"
        assert {role.code for role in user.roles} == {"legacy_auditor", "legacy_clue_library_view_permission"}
        assert user.data_scopes[0].scope_type == "department"
        legacy_name = db.session.execute(text("SELECT real_name FROM users WHERE id = 1")).scalar_one()
        assert legacy_name == "旧用户"

        rollback = LegacyIdentityMigration().rollback_users()
        assert rollback.deleted_users == 1
        assert db.session.scalar(db.select(SysUser).where(SysUser.username == "legacy01")) is None
        assert db.session.execute(text("SELECT COUNT(*) FROM users")).scalar_one() == 1


def test_identity_cli_requires_explicit_confirmation(app):
    _create_legacy_identity_sample(app)
    runner = app.test_cli_runner()
    preview = runner.invoke(args=["migrate-legacy-identities"])
    assert preview.exit_code == 0 and "DRY-RUN" in preview.output
    rejected = runner.invoke(args=["migrate-legacy-identities", "--apply"])
    assert rejected.exit_code != 0
    with app.app_context():
        assert db.session.scalar(db.select(SysUser).where(SysUser.username == "legacy01")) is None
