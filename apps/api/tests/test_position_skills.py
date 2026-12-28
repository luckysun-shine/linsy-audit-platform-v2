def test_position_skill_catalog_is_readonly_and_searchable(client, auth_headers):
    response = client.get("/api/v2/position-skills", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["summary"]["total"] >= 13
    policy = next(item for item in data["items"] if item["skillKey"] == "policy-search")
    assert policy["displayName"] == "制度检索"
    assert policy["category"] == "shared"
    assert "search_policies" in policy["mcpTools"]
    filtered = client.get("/api/v2/position-skills?query=制度检索", headers=auth_headers)
    assert filtered.status_code == 200
    assert any(item["skillKey"] == "policy-search" for item in filtered.get_json()["data"]["items"])
    detail = client.get("/api/v2/position-skills/policy-search", headers=auth_headers)
    assert detail.status_code == 200
    assert "不得把失效制度" in detail.get_json()["data"]["safetyNotes"]
    missing = client.get("/api/v2/position-skills/not-a-skill", headers=auth_headers)
    assert missing.status_code == 404


def test_position_skill_apply_and_requirement_flow(client, auth_headers):
    applied = client.post(
        "/api/v2/position-skills/applications",
        headers=auth_headers,
        json={"skillKey": "policy-search", "reason": "审计项目需要核对制度依据"},
    )
    assert applied.status_code == 200
    application = applied.get_json()["data"]
    assert application["status"] == "pending"
    duplicate = client.post(
        "/api/v2/position-skills/applications",
        headers=auth_headers,
        json={"skillKey": "policy-search", "reason": "再次申请同一技能"},
    )
    assert duplicate.status_code == 409
    approved = client.post(
        f"/api/v2/position-skills/applications/{application['id']}/review",
        headers=auth_headers,
        json={"action": "approve", "note": "岗位需要"},
    )
    assert approved.status_code == 200
    assert approved.get_json()["data"]["status"] == "approved"
    catalog = client.get("/api/v2/position-skills", headers=auth_headers).get_json()["data"]
    policy = next(item for item in catalog["items"] if item["skillKey"] == "policy-search")
    assert policy["grantStatus"] == "approved"

    created = client.post(
        "/api/v2/position-skills/requirements",
        headers=auth_headers,
        json={
            "title": "供应商穿透核查技能",
            "category": "supervision",
            "description": "需要按合作商股权穿透结果形成核查底稿。",
            "reason": "现有目录没有对应技能",
        },
    )
    assert created.status_code == 200
    requirement = created.get_json()["data"]
    assert requirement["status"] == "pending"
    accepted = client.post(
        f"/api/v2/position-skills/requirements/{requirement['id']}/review",
        headers=auth_headers,
        json={"action": "accept"},
    )
    assert accepted.status_code == 200
    assert accepted.get_json()["data"]["status"] == "accepted"


def test_position_skill_module_has_no_create_or_adjust_api(client, auth_headers):
    created = client.post("/api/v2/position-skills", headers=auth_headers, json={"displayName": "新技能"})
    assert created.status_code in {404, 405}
    patched = client.patch("/api/v2/position-skills/policy-search", headers=auth_headers, json={"enabled": False})
    assert patched.status_code in {404, 405}
