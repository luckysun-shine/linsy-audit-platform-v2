import pytest

from app import create_app


@pytest.fixture()
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DEBUG": False,
            "ENV_NAME": "testing",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SECRET_KEY": "testing-secret-not-for-production",
            "CORS_ORIGINS": ["http://localhost:8082"],
            "UPLOAD_ROOT": str(tmp_path / "uploads"),
            "JWT_COOKIE_CSRF_PROTECT": False,
        }
    )
    from app.extensions import db
    from app.models import SysPermission, SysRole, SysUser
    with app.app_context():
        db.create_all()
        permission = SysPermission(code="*", name="全部权限", module="测试")
        role = SysRole(code="test_admin", name="测试管理员", permissions=[permission])
        user = SysUser(username="admin", name="测试管理员", password_hash="", status="active", roles=[role])
        user.set_password("Admin123!")
        db.session.add(user)
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def access(client):
    response = client.post("/api/v2/auth/login", json={"username": "admin", "password": "Admin123!"})
    return response.get_json()["data"]["accessToken"]


@pytest.fixture()
def auth_headers(access):
    return {"Authorization": f"Bearer {access}"}
