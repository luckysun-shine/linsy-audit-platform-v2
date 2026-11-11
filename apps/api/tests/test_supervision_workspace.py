def test_workspace_contains_sprint7_domains(client, auth_headers):
    response = client.get("/api/v2/supervision/workspace", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["migrationPending"] is True
    assert data["persisted"] is False
    assert data["cases"] and data["clues"] and data["visits"]
    assert data["security"]["classifications"][1]["code"] == "confidential"


def test_case_creation_contract(client, auth_headers):
    response = client.post("/api/v2/supervision/contracts/cases/validate", headers=auth_headers, json={
        "name": "供应商招标专项调查", "source": "举报", "category": "合作商违规", "line": "采购线",
        "lead": "何静", "acceptDate": "2026-11-10", "department": "采购中心", "description": "核查招标评分异常",
        "classification": "confidential", "members": "何静、生豪", "accessList": "何静、周敏",
    })
    assert response.status_code == 200
    record = response.get_json()["data"]["record"]
    assert record["statusCode"] == "registered"
    assert record["classificationLabel"] == "机密"
    assert record["members"] == ["何静", "生豪"]


def test_case_status_machine_and_invalid_transition(client, auth_headers):
    ok = client.post("/api/v2/supervision/contracts/cases/JC2026067/transition", headers=auth_headers,
                     json={"action": "submit_conclusion", "currentStatus": "investigating", "note": "调查完成"})
    assert ok.status_code == 200
    assert ok.get_json()["data"]["record"]["statusCode"] == "conclusion_review"
    invalid = client.post("/api/v2/supervision/contracts/cases/JC2026067/transition", headers=auth_headers,
                          json={"action": "archive", "currentStatus": "investigating", "note": "结案"})
    assert invalid.status_code == 409


def test_case_timeline_contract(client, auth_headers):
    response = client.post("/api/v2/supervision/contracts/cases/JC2026065/timeline", headers=auth_headers,
                           json={"title": "调查进展", "content": "补充两份访谈记录", "attachmentCount": 2})
    assert response.status_code == 200
    assert response.get_json()["data"]["record"]["attachmentCount"] == 2


from app.extensions import db
from app.models import SupervisionCase, SupervisionCaseTimeline, SupervisionClue, SupervisionVisit


def test_clue_creation_and_assignment(app, client, auth_headers):
    created = client.post("/api/v2/supervision/contracts/clues/validate", headers=auth_headers, json={
        "title": "门店费用举报", "source": "热线", "receivedAt": "2026-11-10", "reporterType": "实名",
        "sensitivity": "high", "summary": "举报费用凭证异常", "deadline": "2026-11-15", "relatedObjects": "门店A、员工B",
    })
    assert created.status_code == 200
    created_data = created.get_json()["data"]
    assert created_data["persisted"] is True
    assert created_data["record"]["statusCode"] == "pending_assessment"
    code = created_data["record"]["code"]
    assessed = client.post(f"/api/v2/supervision/contracts/clues/{code}/transition", headers=auth_headers,
                           json={"action": "assess_valid", "currentStatus": "pending_assessment", "note": "线索有效"})
    assert assessed.status_code == 200
    assigned = client.post(f"/api/v2/supervision/contracts/clues/{code}/transition", headers=auth_headers,
                           json={"action": "assign", "currentStatus": "pending_assignment", "owner": "何静"})
    assert assigned.status_code == 200
    assert assigned.get_json()["data"]["record"]["owner"] == "何静"
    converted = client.post(f"/api/v2/supervision/contracts/clues/{code}/transition", headers=auth_headers,
                            json={"action": "convert_case", "currentStatus": "investigating", "caseName": "门店费用调查案件", "note": "具备立案条件"})
    case_code = converted.get_json()["data"]["record"]["caseCode"]
    assert case_code.startswith("JC2026")
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(SupervisionClue.id))) == 1
        assert db.session.scalar(db.select(db.func.count(SupervisionCase.id)).where(SupervisionCase.code == case_code)) == 1
        assert db.session.scalar(db.select(db.func.count(SupervisionCaseTimeline.id)).where(SupervisionCaseTimeline.case_code == case_code)) == 1


def test_clue_convert_case_requires_investigation(client, auth_headers):
    response = client.post("/api/v2/supervision/contracts/clues/XL2026-039/transition", headers=auth_headers,
                           json={"action": "convert_case", "currentStatus": "investigating", "caseName": "门店虚假承诺案件", "note": "具备立案条件"})
    assert response.status_code == 200
    record = response.get_json()["data"]["record"]
    assert record["statusCode"] == "converted"
    assert record["caseCode"].startswith("PREVIEW-")


def test_visit_contract(app, client, auth_headers):
    response = client.post("/api/v2/supervision/contracts/visits/validate", headers=auth_headers, json={
        "date": "2026-11-10", "type": "案件调查", "object": "供应商A", "region": "广东佛山",
        "purpose": "核查生产现场", "participants": "何静、生豪", "owner": "何静",
        "summary": "完成生产及仓储现场核查", "conclusion": "需要补充原始台账", "followUps": "补充台账、完成复核",
    })
    assert response.status_code == 200
    record = response.get_json()["data"]["record"]
    assert response.get_json()["data"]["persisted"] is True
    assert record["participants"] == ["何静", "生豪"]
    assert record["followUps"] == ["补充台账", "完成复核"]
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(SupervisionVisit.id))) == 1


def test_inspection_dashboard_has_management_drilldowns(client, auth_headers):
    response = client.get("/api/v2/supervision/dashboard/inspection", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["funnel"] and data["clueFunnel"] and data["ageBuckets"] and data["workload"]
    assert data["drilldowns"]["clues"] == "/supervision/clues"


def test_audit_dashboard_contract_is_available(client, auth_headers):
    response = client.get("/api/v2/supervision/dashboard/audit", headers=auth_headers)
    assert response.status_code == 200
    assert response.get_json()["data"]["metrics"]["projectCount"] == 8


def test_import_and_security_contracts(client, auth_headers):
    schema = client.get("/api/v2/supervision/contracts/import-schema", headers=auth_headers)
    security = client.get("/api/v2/supervision/contracts/security", headers=auth_headers)
    assert schema.status_code == 200 and security.status_code == 200
    assert len(schema.get_json()["data"]["sheets"]) == 4
    assert "秘密材料禁止批量导出" in security.get_json()["data"]["attachmentRules"]
