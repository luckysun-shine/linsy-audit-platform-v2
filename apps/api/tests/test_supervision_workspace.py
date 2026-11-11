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


from io import BytesIO
from datetime import date

from app.extensions import db
from app.models import (
    BizAttachment, SupervisionCase, SupervisionCaseDocument, SupervisionCaseObject, SupervisionCasePenalty,
    SupervisionCaseRisk, SupervisionCaseTimeline, SupervisionClue, SupervisionVisit,
    SysPermission, SysRole, SysUser,
)
from app.services.supervision_detail_migration import SupervisionDetailMigration


def test_case_detail_ledgers_and_master_update_are_persisted(app, client, auth_headers):
    created = client.post("/api/v2/supervision/contracts/cases/validate", headers=auth_headers, json={
        "name":"线上案件明细测试", "source":"举报", "category":"员工违规", "line":"运营线", "lead":"何静",
        "acceptDate":"2026-11-11", "department":"运营中心", "description":"验证案件明细在线闭环", "classification":"internal",
    }).get_json()["data"]["record"]
    code = created["code"]
    updated = client.put(f"/api/v2/supervision/contracts/cases/{code}", headers=auth_headers, json={
        **created, "lead":"何静", "acceptDate":"2026-11-11", "department":"运营与服务中心", "description":"更新后的案件描述",
    })
    assert updated.status_code == 200 and updated.get_json()["data"]["record"]["department"] == "运营与服务中心"
    obj = client.post(f"/api/v2/supervision/contracts/cases/{code}/objects", headers=auth_headers,
                      json={"type":"员工", "name":"测试员工", "detail":"运营岗位", "risk":True})
    assert obj.status_code == 200 and obj.get_json()["data"]["record"]["risk"] is True
    risk = client.post(f"/api/v2/supervision/contracts/cases/{code}/risks", headers=auth_headers, json={
        "type":"流程执行风险", "urgent":True, "description":"审批流程未完整执行", "action":"补齐审批并复核",
        "department":"运营与服务中心", "dueDate":"2026-12-20",
    }).get_json()["data"]["record"]
    completed = client.post(f"/api/v2/supervision/contracts/cases/{code}/risks/{risk['code']}/transition", headers=auth_headers,
                            json={"action":"complete", "note":"整改证据已复核"})
    assert completed.status_code == 200 and completed.get_json()["data"]["record"]["status"] == "已完成"
    penalty = client.post(f"/api/v2/supervision/contracts/cases/{code}/penalties", headers=auth_headers, json={
        "name":"测试员工", "type":"员工", "suggestion":"书面警告", "actual":"书面警告", "amount":500,
        "status":"已执行", "directPeople":1, "accountabilityPeople":1,
    })
    assert penalty.status_code == 200 and penalty.get_json()["data"]["case"]["penaltyAmount"] == 500
    document = client.post(f"/api/v2/supervision/contracts/cases/{code}/documents", headers=auth_headers, json={
        "type":"案件报告", "name":"线上案件调查报告.pdf", "category":"案件报告", "status":"已归档",
    })
    assert document.status_code == 200 and document.get_json()["data"]["record"]["version"] == 1
    workspace = client.get("/api/v2/supervision/workspace", headers=auth_headers).get_json()["data"]
    record = next(item for item in workspace["cases"] if item["code"] == code)
    assert record["objects"][-1]["name"] == "测试员工" and record["risks"][-1]["status"] == "已完成"
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(SupervisionCaseObject.id))) == 1
        assert db.session.scalar(db.select(db.func.count(SupervisionCaseRisk.id))) == 1
        assert db.session.scalar(db.select(db.func.count(SupervisionCasePenalty.id))) == 1
        assert db.session.scalar(db.select(db.func.count(SupervisionCaseDocument.id))) == 1


def test_case_file_upload_version_and_download(app, client, auth_headers):
    created = client.post("/api/v2/supervision/contracts/cases/validate", headers=auth_headers, json={
        "name":"文件中心测试", "source":"交办", "category":"员工违规", "line":"运营线", "lead":"测试管理员",
        "acceptDate":"2026-11-11", "department":"运营中心", "description":"验证案件文件中心", "classification":"secret",
    }).get_json()["data"]["record"]
    path = f"/api/v2/supervision/contracts/cases/{created['code']}/documents/upload"
    first = client.post(path, headers=auth_headers, data={
        "type":"案件报告", "category":"案件报告", "status":"已归档",
        "file":(BytesIO(b"first report"), "case-report.pdf"),
    }, content_type="multipart/form-data")
    assert first.status_code == 201
    first_doc = first.get_json()["data"]["record"]
    assert first_doc["version"] == 1 and first_doc["attachmentId"] and first_doc["size"] == 12
    second = client.post(path, headers=auth_headers, data={
        "type":"案件报告", "category":"案件报告", "status":"已归档",
        "file":(BytesIO(b"second report"), "case-report.pdf"),
    }, content_type="multipart/form-data")
    second_doc = second.get_json()["data"]["record"]
    assert second_doc["version"] == 2
    downloaded = client.get(f"/api/v2/attachments/{second_doc['attachmentId']}/download", headers=auth_headers)
    assert downloaded.status_code == 200 and downloaded.data == b"second report"
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(BizAttachment.id)).where(BizAttachment.business_type == "supervision_case")) == 2


def test_case_approval_requires_lead_permission(app, client, auth_headers):
    created = client.post("/api/v2/supervision/contracts/cases/validate", headers=auth_headers, json={
        "name":"审批权限测试", "source":"交办", "category":"员工违规", "line":"运营线", "lead":"监察测试员",
        "acceptDate":"2026-11-11", "department":"运营中心", "description":"验证案件审批权限", "classification":"internal",
    }).get_json()["data"]["record"]
    with app.app_context():
        permissions = []
        for code in ("supervision:workspace:read", "supervision:workspace:write", "supervision:attachment:write"):
            permission = SysPermission(code=code, name=code, module="测试")
            db.session.add(permission); permissions.append(permission)
        role = SysRole(code="case_operator", name="监察测试角色", permissions=permissions)
        user = SysUser(username="case_operator", name="监察测试员", password_hash="", status="active", roles=[role])
        user.set_password("Operator123!"); db.session.add(user); db.session.commit()
    token = client.post("/api/v2/auth/login", json={"username":"case_operator", "password":"Operator123!"}).get_json()["data"]["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}
    submitted = client.post(f"/api/v2/supervision/contracts/cases/{created['code']}/transition", headers=headers,
                            json={"action":"submit_filing", "currentStatus":"registered"})
    assert submitted.status_code == 200
    denied = client.post(f"/api/v2/supervision/contracts/cases/{created['code']}/transition", headers=headers,
                         json={"action":"approve_filing", "currentStatus":"pending_filing"})
    assert denied.status_code == 403


def test_legacy_case_json_details_can_be_normalized_once(app):
    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        case = SupervisionCase(
            code="JC2026999", name="历史明细迁移测试", source="历史导入", case_type="员工违规", investigation_line="运营线",
            lead=actor.name, accepted_at=date(2026, 1, 1), description="历史案件", department="运营中心", status="调查中",
            objects_json=[{"type":"员工", "name":"员工甲", "detail":"业务岗位", "risk":True}],
            risks_json=[{"type":"流程风险", "description":"流程缺失", "action":"补齐流程", "department":"运营中心", "dueDate":"2026-12-31"}],
            penalties_json=[{"name":"员工甲", "type":"员工", "suggestion":"书面警告", "actual":"书面警告", "amount":100}],
            documents_json=[{"type":"证据", "name":"历史证据.pdf", "category":"调查证据", "version":1}],
            activities_json=[], raw_header_json={"origin":"legacy"}, created_by=actor.id,
        )
        db.session.add(case); db.session.commit()
        service = SupervisionDetailMigration(actor.id)
        preview = service.preview()
        assert preview["affectedCases"] == 1 and preview["detailCounts"] == {"objects":1, "risks":1, "penalties":1, "documents":1}
        applied = service.apply()
        assert applied["affectedCases"] == 1
        assert service.preview()["affectedCases"] == 0
        db.session.refresh(case)
        assert case.objects_json[0]["name"] == "员工甲"
        assert set(case.raw_header_json["detailsNormalizedSections"]) == {"objects", "risks", "penalties", "documents"}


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
