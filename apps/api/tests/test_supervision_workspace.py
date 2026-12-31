def test_workspace_contains_sprint7_domains(client, auth_headers):
    response = client.get("/api/v2/supervision/workspace", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["migrationPending"] is True
    assert data["persisted"] is False
    assert data["cases"] and data["clues"] and data["visits"]
    assert data["security"]["classifications"][1]["code"] == "confidential"


def _assert_case_display_only(response):
    body = response.get_json()
    assert response.status_code == 409
    assert body["code"] == "CASE_DISPLAY_ONLY"
    assert "OA" in body["message"]


def test_case_creation_contract(client, auth_headers):
    response = client.post("/api/v2/supervision/contracts/cases/validate", headers=auth_headers, json={
        "name": "供应商招标专项调查", "source": "举报", "category": "合作商违规", "line": "采购线",
        "lead": "何静", "acceptDate": "2026-11-10", "department": "采购中心", "description": "核查招标评分异常",
        "classification": "confidential", "members": "何静、生豪", "accessList": "何静、周敏",
    })
    _assert_case_display_only(response)


def test_case_status_machine_and_invalid_transition(client, auth_headers):
    for action in ("submit_conclusion", "archive", "approve_filing"):
        response = client.post("/api/v2/supervision/contracts/cases/JC2026067/transition", headers=auth_headers,
                               json={"action": action, "currentStatus": "investigating", "note": "调查完成"})
        _assert_case_display_only(response)
    execute = client.post("/api/v2/supervision/contracts/cases/JC2026067/penalties/CF2026-0001/execute",
                          headers=auth_headers, json={"action": "write_off", "amount": 100, "note": "核销"})
    _assert_case_display_only(execute)


def test_case_timeline_contract(client, auth_headers):
    response = client.post("/api/v2/supervision/contracts/cases/JC2026065/timeline", headers=auth_headers,
                           json={"title": "调查进展", "content": "补充两份访谈记录", "attachmentCount": 2})
    _assert_case_display_only(response)


from io import BytesIO
from datetime import date

from app.extensions import db
from app.models import (
    AuditIssue, AuditProject, AuditRectification, BizAttachment,
    SupervisionCase, SupervisionCaseDocument, SupervisionCaseObject, SupervisionCasePenalty,
    SupervisionCaseRisk, SupervisionCaseTimeline, SupervisionClue, SupervisionVisit,
    SysPermission, SysRole, SysUser,
)
from app.services.supervision_detail_migration import SupervisionDetailMigration


def test_case_detail_ledgers_and_master_update_are_persisted(app, client, auth_headers):
    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        case = SupervisionCase(
            code="JC2026888", name="已导入案件", source="OA", case_type="员工违规", investigation_line="运营线",
            lead="何静", accepted_at=date(2026, 11, 11), description="展示 OA 结果", department="运营中心", status="调查中",
            objects_json=[], risks_json=[], penalties_json=[], documents_json=[], activities_json=[],
            raw_header_json={"classification": "internal"}, created_by=actor.id,
        )
        db.session.add(case); db.session.flush()
        db.session.add(SupervisionCaseObject(case_id=case.id, case_code=case.code, object_type="员工", name="测试员工", detail="运营岗位", risk_flag=True, created_by=actor.id))
        db.session.add(SupervisionCaseRisk(code="FX2026-8888", case_id=case.id, case_code=case.code, risk_type="流程执行风险", description="审批流程未完整执行", action="补齐审批并复核", department="运营中心", due_date=date(2026, 12, 20), status="已完成", progress_json=[], created_by=actor.id))
        db.session.add(SupervisionCasePenalty(code="CF2026-8888", case_id=case.id, case_code=case.code, subject_name="测试员工", subject_type="员工", suggestion="书面警告", actual="书面警告", amount=500, status="已执行", direct_people=1, accountability_people=1, created_by=actor.id))
        db.session.commit()
    workspace = client.get("/api/v2/supervision/workspace", headers=auth_headers).get_json()["data"]
    record = next(item for item in workspace["cases"] if item["code"] == "JC2026888")
    assert record["status"] == "调查中" and record["objects"][-1]["name"] == "测试员工"
    assert record["risks"][-1]["status"] == "已完成" and record["penaltyAmount"] == 500
    for path, body in (
        (f"/api/v2/supervision/contracts/cases/JC2026888", {"lead": "何静", "acceptDate": "2026-11-11", "department": "运营与服务中心", "description": "尝试修改"}),
        (f"/api/v2/supervision/contracts/cases/JC2026888/objects", {"type": "员工", "name": "另一人", "detail": "岗位"}),
        (f"/api/v2/supervision/contracts/cases/JC2026888/risks", {"type": "新风险", "description": "描述", "action": "整改", "department": "运营中心", "dueDate": "2026-12-31"}),
        (f"/api/v2/supervision/contracts/cases/JC2026888/risks/FX2026-8888/transition", {"action": "reopen", "note": "重开"}),
        (f"/api/v2/supervision/contracts/cases/JC2026888/penalties", {"name": "测试员工", "type": "员工", "suggestion": "警告"}),
        (f"/api/v2/supervision/contracts/cases/JC2026888/documents", {"type": "案件报告", "name": "报告.pdf", "category": "案件报告"}),
    ):
        method = client.put if path.endswith("JC2026888") else client.post
        _assert_case_display_only(method(path, headers=auth_headers, json=body))
    again = client.get("/api/v2/supervision/workspace", headers=auth_headers).get_json()["data"]
    unchanged = next(item for item in again["cases"] if item["code"] == "JC2026888")
    assert unchanged["department"] == "运营中心" and unchanged["status"] == "调查中"


def test_case_file_upload_version_and_download(app, client, auth_headers):
    from pathlib import Path
    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        case = SupervisionCase(
            code="JC2026777", name="文件展示案件", source="OA", case_type="员工违规", investigation_line="运营线",
            lead="测试管理员", accepted_at=date(2026, 11, 11), description="已归档文件", department="运营中心", status="已结案",
            objects_json=[], risks_json=[], penalties_json=[], documents_json=[], activities_json=[],
            raw_header_json={"classification": "secret", "accessList": ["测试管理员"]}, created_by=actor.id,
        )
        storage_key = "supervision_case/case-report.pdf"
        root = Path(app.config["UPLOAD_ROOT"]); target = root / storage_key
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(b"second report")
        attachment = BizAttachment(
            business_type="supervision_case", business_id=case.code, original_name="case-report.pdf",
            storage_key=storage_key, mime_type="application/pdf", size=13, sha256="abc", category="案件报告",
            version=1, metadata_json={}, uploader_id=actor.id,
        )
        db.session.add(case); db.session.flush()
        db.session.add(attachment); db.session.flush()
        db.session.add(SupervisionCaseDocument(
            code="WD2026-0777", case_id=case.id, case_code=case.code, document_type="案件报告", name="case-report.pdf",
            status="已归档", category="案件报告", version=1, attachment_id=attachment.id, created_by=actor.id,
        ))
        permissions = []
        for code in ("supervision:workspace:read", "supervision:workspace:write", "supervision:attachment:write"):
            permission = SysPermission(code=code, name=code, module="测试")
            db.session.add(permission); permissions.append(permission)
        role = SysRole(code="case_reader", name="案件只读测试", permissions=permissions)
        outsider = SysUser(username="case_reader", name="无关监察员", password_hash="", status="active", roles=[role])
        outsider.set_password("Reader123!"); db.session.add(outsider); db.session.commit()
        attachment_id = attachment.id
    downloaded = client.get(f"/api/v2/attachments/{attachment_id}/download", headers=auth_headers)
    assert downloaded.status_code == 200 and downloaded.data == b"second report"
    upload = client.post("/api/v2/supervision/contracts/cases/JC2026777/documents/upload", headers=auth_headers, data={
        "type": "案件报告", "category": "案件报告", "file": (BytesIO(b"new report"), "case-report.pdf"),
    }, content_type="multipart/form-data")
    _assert_case_display_only(upload)
    generic = client.post("/api/v2/attachments", headers=auth_headers, data={
        "businessType": "supervision_case", "businessId": "JC2026777",
        "file": (BytesIO(b"bypass"), "evidence.pdf"),
    }, content_type="multipart/form-data")
    _assert_case_display_only(generic)
    token = client.post("/api/v2/auth/login", json={"username": "case_reader", "password": "Reader123!"}).get_json()["data"]["accessToken"]
    denied = client.get(f"/api/v2/attachments/{attachment_id}/download", headers={"Authorization": f"Bearer {token}"})
    assert denied.status_code == 403


def test_case_approval_requires_lead_permission(app, client, auth_headers):
    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        case = SupervisionCase(
            code="JC2026666", name="审批展示案件", source="OA", case_type="员工违规", investigation_line="运营线",
            lead="监察测试员", accepted_at=date(2026, 11, 11), description="状态保持不变", department="运营中心", status="调查中",
            objects_json=[], risks_json=[], penalties_json=[], documents_json=[], activities_json=[],
            raw_header_json={"classification": "internal"}, created_by=actor.id,
        )
        permissions = []
        for code in ("supervision:workspace:read", "supervision:workspace:write", "supervision:attachment:write", "supervision:case:approve"):
            permission = SysPermission(code=code, name=code, module="测试")
            db.session.add(permission); permissions.append(permission)
        role = SysRole(code="case_operator", name="监察测试角色", permissions=permissions)
        user = SysUser(username="case_operator", name="监察测试员", password_hash="", status="active", roles=[role])
        user.set_password("Operator123!"); db.session.add_all([case, user]); db.session.commit()
    token = client.post("/api/v2/auth/login", json={"username": "case_operator", "password": "Operator123!"}).get_json()["data"]["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}
    submitted = client.post("/api/v2/supervision/contracts/cases/JC2026666/transition", headers=headers,
                            json={"action": "submit_filing", "currentStatus": "registered"})
    _assert_case_display_only(submitted)
    denied = client.post("/api/v2/supervision/contracts/cases/JC2026666/transition", headers=headers,
                         json={"action": "approve_filing", "currentStatus": "pending_filing"})
    _assert_case_display_only(denied)
    record = next(item for item in client.get("/api/v2/supervision/workspace", headers=auth_headers).get_json()["data"]["cases"] if item["code"] == "JC2026666")
    assert record["status"] == "调查中"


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
    assert data["sources"] and data["categories"]
    assert len(data["trend"]["months"]) == 6
    assert len(data["trend"]["accepted"]) == len(data["trend"]["closed"]) == 6
    assert "待审批" not in str(data["funnel"])
    assert data["metrics"]["caseCount"] >= 1
    assert data["drilldowns"]["cases"] == "/inspection/cases"
    assert data["drilldowns"]["clues"] == "/supervision/clues"
    assert "overdueActiveCases" in data["metrics"]
    assert data["subjects"] and data["owners"]


def test_inspection_dashboard_filters_by_period_and_scope(client, auth_headers):
    unfiltered = client.get("/api/v2/supervision/dashboard/inspection", headers=auth_headers).get_json()["data"]
    monthly = client.get("/api/v2/supervision/dashboard/inspection", headers=auth_headers, query_string={"period": "本月"}).get_json()["data"]
    focused = client.get("/api/v2/supervision/dashboard/inspection", headers=auth_headers, query_string={"scope": "仅看需关注"}).get_json()["data"]
    assert monthly["metrics"]["caseCount"] <= unfiltered["metrics"]["caseCount"]
    assert focused["metrics"]["caseCount"] <= unfiltered["metrics"]["caseCount"]
    assert focused["metrics"]["activeCases"] == focused["metrics"]["caseCount"]
    assert monthly["metrics"]["overdueActiveCases"] <= monthly["metrics"]["activeCases"]


def test_audit_dashboard_aggregates_workspace_metrics(client, auth_headers):
    workspace = client.get("/api/v2/audit/workspace", headers=auth_headers).get_json()["data"]
    response = client.get("/api/v2/supervision/dashboard/audit", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["persisted"] is False
    assert data["source"] == "contract_preview"
    assert data["metrics"]["projectCount"] == workspace["summary"]["projectCount"]
    assert data["metrics"]["highRiskIssues"] == workspace["summary"]["highRiskIssueCount"]
    assert data["metrics"]["overdueTasks"] == workspace["summary"]["overdueTaskCount"]
    assert data["funnel"][0]["label"] == "在审项目"
    assert {item["label"] for item in data["ageBuckets"]} == {"30天内", "31-60天", "60天以上"}


def test_audit_dashboard_uses_persisted_audit_ledger(app, client, auth_headers):
    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        project = AuditProject(
            code="SJ2026-DASH", name="看板聚合项目", status="进行中", owner="测试管理员", members="",
            project_type="专项审计", level="A", source="测试", departments="测试部",
            start_date=date(2026, 11, 1), planned_end_date=date(2026, 12, 31), summary="看板测试",
            direct_recovery=0, cost_recovery=0, raw_json={}, created_by=actor.id,
        )
        db.session.add(project)
        db.session.flush()
        db.session.add(AuditIssue(
            code="SJ2026-DASH01", project_id=project.id, project_code="SJ2026-DASH", project_name="看板聚合项目",
            auditor="测试管理员", summary="高风险问题", risk_level="H", found_at=date(2026, 11, 2),
            loss_amount=0, recoverable_amount=0, created_by=actor.id, raw_json={"status": "confirmed"},
        ))
        db.session.add(AuditRectification(
            code="SJ2026-DASHZG01", project_id=project.id, project_code="SJ2026-DASH", project_name="看板聚合项目",
            title="逾期整改", owner="测试部", auditor="测试管理员", due_date=date(2026, 11, 1),
            status="已逾期", risk_level="H", issue_codes_json=["SJ2026-DASH01"], raw_json={}, created_by=actor.id,
        ))
        db.session.commit()
    response = client.get("/api/v2/supervision/dashboard/audit", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["persisted"] is True
    assert data["source"] == "database"
    assert data["metrics"]["projectCount"] >= 1
    assert data["metrics"]["highRiskIssues"] >= 1
    assert data["metrics"]["overdueTasks"] >= 1


def test_import_and_security_contracts(client, auth_headers):
    schema = client.get("/api/v2/supervision/contracts/import-schema", headers=auth_headers)
    security = client.get("/api/v2/supervision/contracts/security", headers=auth_headers)
    assert schema.status_code == 200 and security.status_code == 200
    assert len(schema.get_json()["data"]["sheets"]) == 4
    assert "秘密材料禁止批量导出" in security.get_json()["data"]["attachmentRules"]


def test_supervision_group_manager_and_admin_see_all_cases(app, client):
    from pathlib import Path

    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        read_permission = SysPermission(code="supervision:workspace:read", name="查看案件", module="测试")
        db.session.add(read_permission)
        db.session.add(SupervisionCase(
            code="JC2026101", name="监察组可见案件", source="OA", case_type="员工违规", investigation_line="运营线",
            lead="主办人甲", accepted_at=date(2026, 11, 1), description="全组可见", department="监察组", status="调查中",
            objects_json=[], risks_json=[], penalties_json=[], documents_json=[], activities_json=[],
            raw_header_json={"classification": "secret", "accessList": ["主办人甲"]}, created_by=actor.id,
        ))
        db.session.add(SupervisionCase(
            code="JC2026102", name="另一监察案件", source="OA", case_type="合作商违规", investigation_line="采购线",
            lead="主办人乙", accepted_at=date(2026, 11, 2), description="同样全组可见", department="采购中心", status="已结案",
            objects_json=[], risks_json=[], penalties_json=[], documents_json=[], activities_json=[],
            raw_header_json={"classification": "internal"}, created_by=actor.id,
        ))
        db.session.add(SupervisionClue(
            code="XL2026-901", title="他人线索", source="热线", received_at=date(2026, 11, 1), reporter_type="实名",
            sensitivity="normal", summary="不属于监察人员本人的线索", deadline=date(2026, 11, 20), owner="主办人甲",
            related_objects_json=[], activity_json=[], created_by=actor.id,
        ))
        storage_key = "supervision_case/all-view.pdf"
        root = Path(app.config["UPLOAD_ROOT"])
        target = root / storage_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"case file")
        attachment = BizAttachment(
            business_type="supervision_case", business_id="JC2026101", original_name="all-view.pdf",
            storage_key=storage_key, mime_type="application/pdf", size=9, sha256="abc", category="案件报告",
            version=1, metadata_json={}, uploader_id=actor.id,
        )
        accounts = (
            ("group_user", "监察组员", "inspector", "监察人员"),
            ("manager_user", "部门管理者", "manager", "管理者"),
            ("admin_user", "系统管理员", "platform_admin", "平台管理员"),
            ("auditor_user", "审计同事", "auditor", "审计人员"),
        )
        for username, name, code, role_name in accounts:
            role = SysRole(code=code, name=role_name, permissions=[read_permission])
            user = SysUser(username=username, name=name, password_hash="", status="active", roles=[role])
            user.set_password("Viewer123!")
            db.session.add(user)
        db.session.add(attachment)
        db.session.commit()
        attachment_id = attachment.id

    def login(username: str) -> dict:
        token = client.post("/api/v2/auth/login", json={"username": username, "password": "Viewer123!"}).get_json()["data"]["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    for username in ("group_user", "manager_user", "admin_user"):
        workspace = client.get("/api/v2/supervision/workspace", headers=login(username)).get_json()["data"]
        assert workspace["scope"] == "all"
        assert {item["code"] for item in workspace["cases"]} >= {"JC2026101", "JC2026102"}
        secret = next(item for item in workspace["cases"] if item["code"] == "JC2026101")
        assert secret["description"] == "全组可见"
        downloaded = client.get(f"/api/v2/attachments/{attachment_id}/download", headers=login(username))
        assert downloaded.status_code == 200 and downloaded.data == b"case file"
    group_workspace = client.get("/api/v2/supervision/workspace", headers=login("group_user")).get_json()["data"]
    assert all(item["owner"] == "监察组员" for item in group_workspace["clues"])
    limited = client.get("/api/v2/supervision/workspace", headers=login("auditor_user")).get_json()["data"]
    assert limited["scope"] == "self" and limited["cases"] == []
    denied = client.get(f"/api/v2/attachments/{attachment_id}/download", headers=login("auditor_user"))
    assert denied.status_code == 403
