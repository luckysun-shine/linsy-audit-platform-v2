def test_dictionary_lifecycle_uses_disable_instead_of_delete(client, auth_headers):
    created = client.post("/api/v2/system/dictionaries", headers=auth_headers, json={
        "type": "risk_level", "code": "high", "label": "高风险", "value": "H",
        "sortOrder": 10, "extra": {"color": "#d85f64"},
    })
    assert created.status_code == 201
    item = created.get_json()["data"]
    duplicate = client.post("/api/v2/system/dictionaries", headers=auth_headers, json={
        "type": "risk_level", "code": "high", "label": "重复项",
    })
    assert duplicate.status_code == 409
    disabled = client.patch(
        f"/api/v2/system/dictionaries/{item['id']}", headers=auth_headers,
        json={"status": "disabled"},
    )
    assert disabled.status_code == 200
    listing = client.get(
        "/api/v2/system/dictionaries?type=risk_level&status=disabled", headers=auth_headers
    ).get_json()["data"]
    assert len(listing) == 1
    assert listing[0]["extra"]["color"] == "#d85f64"
    assert client.delete(f"/api/v2/system/dictionaries/{item['id']}", headers=auth_headers).status_code == 405


def test_parameter_batch_save_masks_and_encrypts_secret(client, auth_headers):
    response = client.put("/api/v2/system/parameters", headers=auth_headers, json={"items": [
        {"key": "platform.system_name", "group": "platform", "label": "系统名称",
         "value": "林氏智鉴", "valueType": "string"},
        {"key": "integration.ai_api_key", "group": "integration", "label": "AI 密钥",
         "value": "sk-private-value", "valueType": "string", "encrypted": True},
        {"key": "security.log_days", "group": "security", "label": "日志保留天数",
         "value": 365, "valueType": "integer"},
    ]})
    assert response.status_code == 200
    payload = {item["key"]: item for item in response.get_json()["data"]}
    assert payload["platform.system_name"]["value"] == "林氏智鉴"
    assert payload["integration.ai_api_key"]["value"] == "********"
    assert payload["integration.ai_api_key"]["hasValue"] is True

    from app.extensions import db
    from app.models import SysParameter
    with client.application.app_context():
        secret = db.session.scalar(db.select(SysParameter).where(
            SysParameter.key == "integration.ai_api_key"
        ))
        assert "sk-private-value" not in secret.value_payload
        assert secret.encrypted is True


def test_masked_secret_is_preserved_and_parameter_can_rollback(client, auth_headers):
    url = "/api/v2/system/parameters"
    first = {"key": "integration.mail_password", "group": "integration", "label": "邮箱密码",
             "value": "first-secret", "valueType": "string", "encrypted": True,
             "changeNote": "初始配置"}
    assert client.put(url, headers=auth_headers, json={"items": [first]}).status_code == 200
    preserved = dict(first, value="********", label="邮箱授权码", changeNote="仅修改名称")
    second = client.put(url, headers=auth_headers, json={"items": [preserved]})
    assert second.get_json()["data"][0]["version"] == 2
    changed = dict(first, value="second-secret", label="邮箱授权码", changeNote="更新授权码")
    third = client.put(url, headers=auth_headers, json={"items": [changed]})
    assert third.get_json()["data"][0]["version"] == 3

    history = client.get(
        "/api/v2/system/parameters/integration.mail_password/history", headers=auth_headers
    ).get_json()["data"]
    assert [item["version"] for item in history] == [3, 2, 1]
    assert all(item["value"] == "********" for item in history)
    rolled = client.post(
        "/api/v2/system/parameters/integration.mail_password/rollback", headers=auth_headers,
        json={"version": 1, "changeNote": "回退验证"},
    )
    assert rolled.status_code == 200
    assert rolled.get_json()["data"]["version"] == 4

    from app.extensions import db
    from app.models import SysParameter
    from app.services.parameter_store import decode_value
    with client.application.app_context():
        item = db.session.scalar(db.select(SysParameter).where(
            SysParameter.key == "integration.mail_password"
        ))
        assert decode_value(item.value_payload, True) == "first-secret"


def test_parameter_batch_validation_is_atomic(client, auth_headers):
    response = client.put("/api/v2/system/parameters", headers=auth_headers, json={"items": [
        {"key": "valid.item", "group": "platform", "label": "有效参数",
         "value": True, "valueType": "boolean"},
        {"key": "invalid.item", "group": "platform", "label": "无效参数",
         "value": "not-a-number", "valueType": "integer"},
    ]})
    assert response.status_code == 422
    listing = client.get("/api/v2/system/parameters", headers=auth_headers).get_json()["data"]
    assert listing == []
