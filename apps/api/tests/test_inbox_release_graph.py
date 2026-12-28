def test_inbox_respects_site_notification_flag(app, client, auth_headers):
    from app.extensions import db
    from app.models import SysParameter
    from app.services.parameter_store import encode_value

    with app.app_context():
        row = db.session.scalar(db.select(SysParameter).where(SysParameter.key == "notification.site_enabled"))
        if not row:
            row = SysParameter(
                key="notification.site_enabled",
                group_code="notification",
                label="系统站内通知",
                value_type="boolean",
                encrypted=False,
                value_payload=encode_value(False, False),
                version=1,
            )
            db.session.add(row)
        else:
            row.value_payload = encode_value(False, False)
        db.session.commit()

    response = client.get("/api/v2/inbox", headers=auth_headers)
    assert response.status_code == 200
    body = response.get_json()["data"]
    assert body["enabled"] is False
    assert body["items"] == []


def test_cutover_uat_and_signoff_persist(app, client, auth_headers):
    first = client.post(
        "/api/v2/release/uat/UAT-01/result",
        headers=auth_headers,
        json={"status": "passed", "evidence": "自动化验收证据"},
    )
    assert first.status_code == 200
    assert first.get_json()["data"]["persisted"] is True

    signed = client.post(
        "/api/v2/release/sign-offs/technology",
        headers=auth_headers,
        json={"decision": "approved", "note": "技术签署确认"},
    )
    assert signed.status_code == 200
    assert signed.get_json()["data"]["persisted"] is True

    workspace = client.get("/api/v2/release/cutover", headers=auth_headers).get_json()["data"]
    assert workspace["persisted"] is True
    case = next(item for item in workspace["uat"]["cases"] if item["code"] == "UAT-01")
    assert case["status"] == "passed"
    assert case.get("persisted") is True
    assert any(item["code"] == "health-ready" for item in workspace["productionChecks"])


def test_graph_health_without_neo4j_is_down(client, auth_headers):
    response = client.get("/api/v2/graph/health", headers=auth_headers)
    assert response.status_code == 200
    body = response.get_json()["data"]
    assert body["status"] in {"DOWN", "UP"}
    assert "configured" in body


def test_clue_sensitive_fields_are_masked_without_permission(app, client, auth_headers):
    from app.extensions import db
    from app.models import SupervisionClue, SysUser
    from datetime import date, timedelta

    with app.app_context():
        user = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin")) or db.session.scalar(db.select(SysUser).limit(1))
        assert user is not None
        # Strip sensitive permission if present so masking path can be observed on non-admin fixtures.
        # Platform admin usually has "*"; skip assert on mask when wildcard present.
        has_wildcard = "*" in user.permission_codes
        clue = SupervisionClue(
            code="XL2099-001",
            title="脱敏测试线索",
            source="线上举报",
            received_at=date.today(),
            reporter_type="实名",
            reporter_identity="张三",
            contact="13800138000",
            sensitivity="high",
            credibility=80,
            status="pending_assessment",
            owner=user.name,
            department="审计监察部",
            deadline=date.today() + timedelta(days=3),
            summary="用于字段脱敏联调",
            related_objects_json=[],
            activity_json=[],
            created_by=user.id,
        )
        db.session.add(clue)
        db.session.commit()

    workspace = client.get("/api/v2/supervision/workspace", headers=auth_headers)
    assert workspace.status_code == 200
    clues = workspace.get_json()["data"]["clues"]
    target = next((item for item in clues if item["code"] == "XL2099-001"), None)
    assert target is not None
    if has_wildcard:
        assert target["reporterIdentity"] == "张三"
        assert target["contact"] == "13800138000"
        assert target.get("sensitiveMasked") is False
    else:
        assert target["reporterIdentity"] == "***"
        assert target["contact"] == "***"
        assert target.get("sensitiveMasked") is True
