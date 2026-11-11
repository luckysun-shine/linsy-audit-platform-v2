from io import BytesIO


def test_login_me_refresh_and_logout(client):
    login = client.post("/api/v2/auth/login", json={"username": "admin", "password": "Admin123!"})
    assert login.status_code == 200
    access = login.get_json()["data"]["accessToken"]
    me = client.get("/api/v2/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.get_json()["data"]["permissions"] == ["*"]
    refreshed = client.post("/api/v2/auth/refresh")
    assert refreshed.status_code == 200
    assert refreshed.get_json()["data"]["accessToken"]
    assert client.post("/api/v2/auth/logout").status_code == 200


def test_wrong_password_is_rejected(client):
    response = client.post("/api/v2/auth/login", json={"username": "admin", "password": "wrong"})
    assert response.status_code == 401
    assert response.get_json()["code"] == "INVALID_CREDENTIALS"


def test_user_role_and_scope_management(client, auth_headers):
    role = client.post("/api/v2/system/roles", headers=auth_headers,
                       json={"code": "auditor", "name": "审计人员", "permissions": []})
    assert role.status_code == 201
    user = client.post("/api/v2/system/users", headers=auth_headers,
                       json={"username": "auditor01", "name": "审计甲", "password": "Audit123!",
                             "roleIds": [role.get_json()["data"]["id"]]})
    assert user.status_code == 201
    user_id = user.get_json()["data"]["id"]
    scopes = client.put(f"/api/v2/system/users/{user_id}/data-scopes", headers=auth_headers,
                        json=[{"type": "department", "value": "audit"}])
    assert scopes.status_code == 200
    listing = client.get("/api/v2/system/users?keyword=auditor", headers=auth_headers)
    assert listing.get_json()["data"]["total"] == 1
    filtered = client.get("/api/v2/system/users?status=active&departmentId=missing", headers=auth_headers)
    assert filtered.get_json()["data"]["total"] == 0
    updated_role = client.patch(
        f"/api/v2/system/roles/{role.get_json()['data']['id']}", headers=auth_headers,
        json={"name": "高级审计人员", "description": "负责审计项目和问题跟踪"},
    )
    assert updated_role.status_code == 200
    assert updated_role.get_json()["data"]["name"] == "高级审计人员"


def test_invalid_status_and_scope_are_rejected(client, auth_headers):
    from app.extensions import db
    from app.models import SysUser

    with client.application.app_context():
        user_id = db.session.scalar(db.select(SysUser.id).where(SysUser.username == "admin"))
    invalid_status = client.patch(f"/api/v2/system/users/{user_id}", headers=auth_headers, json={"status": "deleted"})
    assert invalid_status.status_code == 422
    invalid_scope = client.put(f"/api/v2/system/users/{user_id}/data-scopes", headers=auth_headers,
                               json=[{"type": "unknown", "value": "x"}])
    assert invalid_scope.status_code == 422


def test_attachment_lifecycle_and_operation_log(client, auth_headers):
    uploaded = client.post("/api/v2/attachments", headers=auth_headers,
                           data={"businessType": "audit_project", "businessId": "P001",
                                 "file": (BytesIO(b"test report"), "report.pdf")},
                           content_type="multipart/form-data")
    assert uploaded.status_code == 201
    item = uploaded.get_json()["data"]
    download = client.get(f"/api/v2/attachments/{item['id']}/download", headers=auth_headers)
    assert download.data == b"test report"
    assert client.delete(f"/api/v2/attachments/{item['id']}", headers=auth_headers).status_code == 200
    logs = client.get("/api/v2/system/operation-logs", headers=auth_headers).get_json()["data"]
    assert logs["total"] >= 2


def test_async_task_can_be_cancelled(client, auth_headers):
    created = client.post("/api/v2/tasks", headers=auth_headers,
                          json={"type": "weekly_report_analysis", "payload": {"month": "2026-11"}})
    assert created.status_code == 202
    task_id = created.get_json()["data"]["id"]
    cancelled = client.post(f"/api/v2/tasks/{task_id}/cancel", headers=auth_headers)
    assert cancelled.get_json()["data"]["status"] == "cancelled"
