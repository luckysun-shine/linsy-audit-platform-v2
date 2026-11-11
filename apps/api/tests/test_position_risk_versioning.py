def _create_version(client, headers, code="V2026.11", name="2026 年 11 月岗位风险配置"):
    return client.post("/api/v2/risk/position/versions", headers=headers, json={
        "versionCode": code, "name": name, "description": "承接旧项目 21 项指标与 8 类风险逻辑",
    })


def test_default_draft_preserves_legacy_baseline(client, auth_headers):
    created = _create_version(client, auth_headers)
    assert created.status_code == 201
    version = created.get_json()["data"]
    assert version["status"] == "draft"
    assert version["dimensionCount"] == 21
    assert version["ruleCount"] == 8
    assert version["dimensions"][0]["name"] == "长期外派"
    assert version["rules"][0]["name"] == "行受贿风险"
    validation = client.post(
        f"/api/v2/risk/position/versions/{version['id']}/validate", headers=auth_headers
    ).get_json()["data"]
    assert validation == {
        "valid": True, "errors": [], "dimensionCount": 21,
        "ruleCount": 8, "legacyBaseline": True,
    }


def test_trial_uses_legacy_risk_algorithm_without_writing_result(client, auth_headers):
    version = _create_version(client, auth_headers).get_json()["data"]
    trial = client.post(
        f"/api/v2/risk/position/versions/{version['id']}/trial", headers=auth_headers,
        json={"records": [{
            "id": "P001", "positionName": "采购经理", "department": "供应链中心",
            "dimensions": {"价格商定": "高风险", "合作商管理": "高风险"},
        }]},
    )
    assert trial.status_code == 200
    data = trial.get_json()["data"]
    assert data["summary"] == {"total": 1, "high": 0, "medium": 1, "low": 0}
    result = data["results"][0]
    assert result["riskLevel"] == "中风险"
    assert result["ruleResults"][0]["level"] == "高风险"
    assert result["ruleResults"][0]["highCount"] == 2

    from app.extensions import db
    from app.models import PositionRiskVersion
    with client.application.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(PositionRiskVersion)) == 1


def test_publish_makes_version_immutable_and_clone_creates_draft(client, auth_headers):
    version = _create_version(client, auth_headers).get_json()["data"]
    published = client.post(
        f"/api/v2/risk/position/versions/{version['id']}/publish", headers=auth_headers,
        json={"publishNote": "完成业务负责人审核，作为当前生效版本"},
    )
    assert published.status_code == 200
    assert published.get_json()["data"]["status"] == "published"
    rejected = client.put(
        f"/api/v2/risk/position/versions/{version['id']}/config", headers=auth_headers,
        json={"dimensions": version["dimensions"], "rules": version["rules"]},
    )
    assert rejected.status_code == 409

    cloned = client.post(
        f"/api/v2/risk/position/versions/{version['id']}/clone", headers=auth_headers,
        json={"versionCode": "V2026.12", "name": "2026 年 12 月草稿"},
    )
    assert cloned.status_code == 201
    copy = cloned.get_json()["data"]
    assert copy["status"] == "draft"
    assert copy["sourceVersionId"] == version["id"]
    assert copy["dimensionCount"] == 21 and copy["ruleCount"] == 8
    current = client.get("/api/v2/risk/position/versions/current", headers=auth_headers)
    assert current.get_json()["data"]["versionCode"] == "V2026.11"


def test_new_publish_archives_previous_version(client, auth_headers):
    first = _create_version(client, auth_headers).get_json()["data"]
    client.post(f"/api/v2/risk/position/versions/{first['id']}/publish", headers=auth_headers,
                json={"publishNote": "首次发布"})
    second = _create_version(client, auth_headers, "V2026.12", "12 月版本").get_json()["data"]
    published = client.post(
        f"/api/v2/risk/position/versions/{second['id']}/publish", headers=auth_headers,
        json={"publishNote": "月度更新发布"},
    )
    assert published.status_code == 200
    versions = client.get("/api/v2/risk/position/versions", headers=auth_headers).get_json()["data"]
    statuses = {item["versionCode"]: item["status"] for item in versions}
    assert statuses == {"V2026.11": "archived", "V2026.12": "published"}


def test_invalid_draft_cannot_be_published(client, auth_headers):
    version = _create_version(client, auth_headers).get_json()["data"]
    rules = version["rules"]
    rules[0]["dimensionCodes"] = ["D999"]
    replaced = client.put(
        f"/api/v2/risk/position/versions/{version['id']}/config", headers=auth_headers,
        json={"dimensions": version["dimensions"], "rules": rules},
    )
    assert replaced.status_code == 200
    assert replaced.get_json()["data"]["validation"]["valid"] is False
    published = client.post(
        f"/api/v2/risk/position/versions/{version['id']}/publish", headers=auth_headers,
        json={"publishNote": "不应发布"},
    )
    assert published.status_code == 422
    assert published.get_json()["code"] == "POSITION_CONFIG_INVALID"


def test_version_code_must_be_unique_and_safe(client, auth_headers):
    assert _create_version(client, auth_headers).status_code == 201
    assert _create_version(client, auth_headers).status_code == 409
    unsafe = _create_version(client, auth_headers, "../../bad", "非法版本")
    assert unsafe.status_code == 422
