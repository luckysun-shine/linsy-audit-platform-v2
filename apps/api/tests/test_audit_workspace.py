import io
from datetime import date, timedelta

from openpyxl import Workbook

from app.extensions import db
from app.models import AuditIssue, AuditProject, AuditRecovery, AuditRectification, AuditRectificationProgress, BizAttachment, SysPermission, SysRole, SysUser


def _future(days: int = 30) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def test_admin_can_read_audit_contract_preview(client, auth_headers):
    response = client.get("/api/v2/audit/workspace", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["source"] == "contract_preview"
    assert data["migrationPending"] is True
    assert data["summary"]["projectCount"] == len(data["projects"])
    assert data["summary"]["highRiskIssueCount"] == 2
    assert data["workflow"]["issue"][0] == "pending_detail"


def test_auditor_is_limited_to_participating_projects(app, client):
    with app.app_context():
        permission = SysPermission(code="audit:workspace:read", name="查看审计业务工作台", module="审计业务台账")
        role = SysRole(code="auditor", name="审计人员", permissions=[permission])
        user = SysUser(username="audit_user", name="鲁大师", password_hash="", status="active", roles=[role])
        user.set_password("Audit123!")
        db.session.add(user)
        db.session.commit()
    login = client.post("/api/v2/auth/login", json={"username": "audit_user", "password": "Audit123!"})
    headers = {"Authorization": f"Bearer {login.get_json()['data']['accessToken']}"}
    data = client.get("/api/v2/audit/workspace", headers=headers).get_json()["data"]
    assert data["scope"] == "self"
    assert {item["code"] for item in data["projects"]} == {"SJ2026-14"}
    assert all(item["projectCode"] == "SJ2026-14" for item in data["issues"])


def test_contract_actions_validate_and_persist(client, auth_headers):
    project = client.post("/api/v2/audit/contracts/projects/validate", headers=auth_headers, json={
        "name": "供应链专项审计", "type": "专项审计", "level": "A", "source": "年度计划",
        "departments": "供应链中心", "owner": "测试管理员", "startDate": "2026-11-10",
        "endDate": "2026-12-20", "summary": "核查供应链结算及价格管理。",
    })
    assert project.status_code == 200
    assert project.get_json()["data"]["persisted"] is True
    assert project.get_json()["data"]["record"]["statusCode"] == "draft"

    issue = client.post("/api/v2/audit/contracts/issues/quick", headers=auth_headers, json={
        "projectCode": "SJ2026-15", "summary": "结算口径存在差异", "risk": "M", "foundAt": "2026-11-09",
    })
    assert issue.status_code == 200
    assert issue.get_json()["data"]["record"]["status"] == "pending_detail"

    progress = client.post("/api/v2/audit/contracts/rectifications/progress", headers=auth_headers, json={
        "taskCode": "SJ2026-15ZG01", "content": "业务已补充第一批结算底表。",
    })
    assert progress.status_code == 200
    assert progress.get_json()["data"]["record"]["operator"] == "测试管理员"

    closure = client.post("/api/v2/audit/contracts/projects/SJ2026-15/closure-check", headers=auth_headers)
    assert closure.status_code == 200
    assert closure.get_json()["data"]["canClose"] is False
    assert closure.get_json()["data"]["blockerCount"] >= 2


def test_online_audit_chain_is_persisted(app, client, auth_headers):
    project_response = client.post("/api/v2/audit/contracts/projects/validate", headers=auth_headers, json={
        "name": "线上审计闭环测试", "type": "专项审计", "level": "B", "source": "临时安排",
        "departments": "测试部门", "owner": "测试管理员", "startDate": "2026-11-11",
        "endDate": "2026-12-31", "summary": "验证线上项目、问题、整改和进度完整落库。",
    })
    project_code = project_response.get_json()["data"]["record"]["code"]
    issue_response = client.post("/api/v2/audit/contracts/issues/quick", headers=auth_headers, json={
        "projectCode": project_code, "summary": "测试问题", "risk": "H", "foundAt": "2026-11-11",
    })
    issue_code = issue_response.get_json()["data"]["record"]["code"]
    assert issue_response.get_json()["data"]["persisted"] is True
    client.post(f"/api/v2/audit/contracts/issues/{issue_code}/confirm", headers=auth_headers, json={
        "auditor": "测试管理员", "riskL1": "运营管理", "riskL2": "流程执行", "department": "测试部门", "detail": "测试详情",
    })
    task_response = client.post(f"/api/v2/audit/contracts/issues/{issue_code}/rectification", headers=auth_headers, json={
        "title": "完成测试整改", "owner": "测试部门", "auditor": "测试管理员", "dueDate": _future(), "rectificationType": "流程整改",
    })
    task_code = task_response.get_json()["data"]["record"]["code"]
    progress_response = client.post("/api/v2/audit/contracts/rectifications/progress", headers=auth_headers, json={
        "taskCode": task_code, "content": "整改已启动。",
    })
    assert progress_response.get_json()["data"]["persisted"] is True
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(AuditProject.id)).where(AuditProject.code == project_code)) == 1
        assert db.session.scalar(db.select(db.func.count(AuditIssue.id)).where(AuditIssue.code == issue_code)) == 1
        assert db.session.scalar(db.select(db.func.count(AuditRectification.id)).where(AuditRectification.code == task_code)) == 1
        assert db.session.scalar(db.select(db.func.count(AuditRectificationProgress.id)).where(AuditRectificationProgress.task_code == task_code)) == 1


def test_project_and_issue_status_workflows(client, auth_headers):
    project = client.post("/api/v2/audit/contracts/projects/validate", headers=auth_headers, json={
        "name":"状态流转测试项目", "type":"专项审计", "level":"C", "source":"临时安排", "departments":"测试部门",
        "owner":"测试管理员", "startDate":"2026-11-11", "endDate":"2026-12-31", "summary":"验证项目和问题状态流转。",
    }).get_json()["data"]["record"]
    code = project["code"]
    active = client.post(f"/api/v2/audit/contracts/projects/{code}/transition", headers=auth_headers,
                         json={"action":"activate", "currentStatus":"draft"})
    assert active.status_code == 200 and active.get_json()["data"]["record"]["statusCode"] == "active"
    closing = client.post(f"/api/v2/audit/contracts/projects/{code}/transition", headers=auth_headers,
                          json={"action":"submit_close", "note":"项目工作已完成"})
    assert closing.get_json()["data"]["record"]["statusCode"] == "closing"
    closed = client.post(f"/api/v2/audit/contracts/projects/{code}/transition", headers=auth_headers,
                         json={"action":"approve_close", "note":"同意结项"})
    assert closed.status_code == 200 and closed.get_json()["data"]["record"]["statusCode"] == "closed"

    issue_project = client.post("/api/v2/audit/contracts/projects/validate", headers=auth_headers, json={
        "name":"问题关闭测试项目", "type":"专项审计", "level":"C", "source":"临时安排", "departments":"测试部门",
        "owner":"测试管理员", "startDate":"2026-11-11", "endDate":"2026-12-31", "summary":"验证问题关闭和重新打开。",
    }).get_json()["data"]["record"]
    issue = client.post("/api/v2/audit/contracts/issues/quick", headers=auth_headers, json={
        "projectCode":issue_project["code"], "summary":"可直接关闭的测试问题", "risk":"L", "foundAt":"2026-11-11",
    }).get_json()["data"]["record"]
    client.post(f"/api/v2/audit/contracts/issues/{issue['code']}/confirm", headers=auth_headers, json={
        "auditor":"测试管理员", "riskL1":"测试风险", "riskL2":"测试子类", "department":"测试部门", "detail":"已完成核查",
    })
    closed_issue = client.post(f"/api/v2/audit/contracts/issues/{issue['code']}/transition", headers=auth_headers,
                               json={"action":"close", "note":"无需整改，直接关闭"})
    assert closed_issue.status_code == 200 and closed_issue.get_json()["data"]["record"]["status"] == "closed"
    reopened = client.post(f"/api/v2/audit/contracts/issues/{issue['code']}/transition", headers=auth_headers,
                           json={"action":"reopen", "note":"补充核查"})
    assert reopened.status_code == 200 and reopened.get_json()["data"]["record"]["status"] == "confirmed"


def test_contract_rejects_invalid_dates_and_risk(client, auth_headers):
    response = client.post("/api/v2/audit/contracts/issues/quick", headers=auth_headers, json={
        "projectCode": "SJ2026-15", "summary": "测试问题", "risk": "X", "foundAt": "2026/11/09",
    })
    assert response.status_code == 422
    assert response.get_json()["code"] == "VALIDATION_ERROR"


def test_issue_confirmation_rectification_and_transition_contracts(client, auth_headers):
    confirmed = client.post("/api/v2/audit/contracts/issues/SJ2026-1501/confirm", headers=auth_headers, json={
        "auditor": "测试管理员", "riskL1": "财务管理", "riskL2": "结算管理", "department": "财经中心",
        "detail": "结算底表与业务系统存在字段口径差异。", "loss": 12000, "recoverable": 8000,
    })
    assert confirmed.status_code == 200
    assert confirmed.get_json()["data"]["record"]["status"] == "confirmed"

    generated = client.post("/api/v2/audit/contracts/issues/SJ2026-1501/rectification", headers=auth_headers, json={
        "title": "统一结算字段口径", "owner": "财经中心", "auditor": "测试管理员",
        "dueDate": _future(), "rectificationType": "流程整改",
    })
    assert generated.status_code == 200
    assert generated.get_json()["data"]["record"]["issueCodes"] == ["SJ2026-1501"]

    completed = client.post("/api/v2/audit/contracts/rectifications/SJ2026-14ZG01/transition", headers=auth_headers, json={
        "action": "request_complete", "currentStatus": "in_progress", "note": "整改材料已提交。",
    })
    assert completed.status_code == 200
    assert completed.get_json()["data"]["record"]["statusCode"] == "reviewing"

    rejected = client.post("/api/v2/audit/contracts/rectifications/SJ2026-14ZG01/transition", headers=auth_headers, json={
        "action": "approve", "currentStatus": "in_progress",
    })
    assert rejected.status_code == 409


def test_rectification_can_be_updated(client, auth_headers):
    project = client.post("/api/v2/audit/contracts/projects/validate", headers=auth_headers, json={
        "name": "整改编辑测试项目", "type": "专项审计", "level": "B", "source": "临时安排",
        "departments": "财经中心", "owner": "测试管理员", "startDate": "2026-11-11",
        "endDate": "2026-12-31", "summary": "验证整改任务可再次编辑。",
    }).get_json()["data"]["record"]
    task = client.post("/api/v2/audit/contracts/rectifications/validate", headers=auth_headers, json={
        "projectCode": project["code"], "title": "初版整改任务", "owner": "财经中心", "auditor": "测试管理员",
        "dueDate": _future(), "rectificationType": "流程整改", "expectedDirectRecovery": 1000,
    }).get_json()["data"]["record"]
    updated = client.post(f"/api/v2/audit/contracts/rectifications/{task['code']}/update", headers=auth_headers, json={
        "title": "调整后的整改任务", "owner": "结算组", "auditor": "测试管理员", "dueDate": _future(40),
        "rectificationType": "制度完善", "departmentL1": "财经中心", "urgency": "紧急", "risk": "H",
        "expectedDirectRecovery": 8000, "expectedCostRecovery": 2000,
        "actualDirectRecovery": 5000, "actualCostRecovery": 1000, "recoveryPeriod": "2026-11",
        "notes": "补充实际挽损口径",
    })
    assert updated.status_code == 200
    record = updated.get_json()["data"]["record"]
    assert record["title"] == "调整后的整改任务"
    assert record["owner"] == "结算组"
    assert record["expectedDirectRecovery"] == 8000
    assert record["actualDirectRecovery"] == 5000
    assert record["actualCostRecovery"] == 1000
    assert record["urgency"] == "紧急"
    assert record["risk"] == "H"


def test_complete_issue_and_standalone_rectification(client, auth_headers):
    project = client.post("/api/v2/audit/contracts/projects/validate", headers=auth_headers, json={
        "name": "完整登记测试项目", "type": "专项审计", "level": "B", "source": "临时安排",
        "departments": "财经中心", "owner": "测试管理员", "startDate": "2026-11-11",
        "endDate": "2026-12-31", "summary": "验证完整问题登记与独立整改创建。",
    }).get_json()["data"]["record"]
    issue = client.post("/api/v2/audit/contracts/issues/quick", headers=auth_headers, json={
        "projectCode": project["code"], "summary": "完整字段问题", "risk": "H", "foundAt": "2026-11-11",
        "auditor": "测试管理员", "riskL1": "财务管理", "riskL2": "结算管理", "riskL3": "口径差异",
        "departmentL1": "财经中心", "departmentL2": "结算组", "detail": "完整登记详情",
        "loss": 15000, "recoverable": 9000, "complete": True,
    }).get_json()["data"]
    assert issue["persisted"] is True
    assert issue["record"]["status"] == "confirmed"
    assert issue["record"]["departmentL1"] == "财经中心"

    task = client.post("/api/v2/audit/contracts/rectifications/validate", headers=auth_headers, json={
        "projectCode": project["code"], "title": "独立整改任务", "owner": "财经中心", "auditor": "测试管理员",
        "dueDate": _future(), "rectificationType": "流程整改", "departmentL1": "财经中心",
        "urgency": "重要", "expectedDirectRecovery": 5000, "issueCodes": issue["record"]["code"],
    })
    assert task.status_code == 200
    payload = task.get_json()["data"]
    assert payload["persisted"] is True
    assert payload["record"]["issueCodes"] == [issue["record"]["code"]]
    assert payload["record"]["urgency"] == "重要"
    assert payload["record"]["expectedDirectRecovery"] == 5000


def test_audit_import_schema_describes_three_related_sheets(client, auth_headers):
    response = client.get("/api/v2/audit/contracts/import-schema", headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert [sheet["code"] for sheet in data["sheets"]] == ["projects", "issues", "rectifications"]
    assert data["persisted"] is True
    assert data["downloadPath"] == "/api/v2/audit/imports/template"


def _audit_workbook(invalid_relation: bool = False) -> io.BytesIO:
    workbook = Workbook()
    project = workbook.active
    project.title = "🚩项目"
    project.append(["项目编码", "项目名称", "项目负责人", "项目类型", "项目等级", "项目来源", "覆盖部门", "立项时间", "计划结项时间"])
    project.append(["SJ2026-99", "测试审计项目", "测试管理员", "专项审计", "A", "年度计划", "财经中心", "2026-11-01", "2026-12-31"])
    issue = workbook.create_sheet("问题发现")
    issue.append(["问题编码", "归属项目", "问题概要", "风险等级", "发现时间", "问题详情"])
    issue.append(["SJ2026-9901", "SJ2026-98" if invalid_relation else "SJ2026-99", "测试问题", "高风险", "2026-11-09", "测试问题详情"])
    task = workbook.create_sheet("⏩️整改任务")
    task.append(["任务编码", "归属项目", "归属问题", "任务项", "业务整改负责人", "审计跟进人", "预计完成时间", "整改状态"])
    task.append(["SJ2026-99ZG01", "SJ2026-99", "SJ2026-9901", "完成测试整改", "财经中心", "测试管理员", "2026-12-15", "进行中"])
    content = io.BytesIO()
    workbook.save(content)
    content.seek(0)
    return content


def test_audit_workbook_preflight_reads_three_related_sheets_without_persisting(client, auth_headers):
    response = client.post("/api/v2/audit/contracts/import-preflight", headers=auth_headers,
                           data={"file": (_audit_workbook(), "审计项目管理系统.xlsx")},
                           content_type="multipart/form-data")
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["status"] == "ready"
    assert data["persisted"] is False
    assert data["sheetCount"] == 3
    assert data["totalCount"] == 3
    assert data["errorCount"] == 0
    assert [sheet["sourceSheet"] for sheet in data["sheets"]] == ["🚩项目", "问题发现", "⏩️整改任务"]


def test_audit_workbook_preflight_locates_cross_sheet_error(client, auth_headers):
    response = client.post("/api/v2/audit/contracts/import-preflight", headers=auth_headers,
                           data={"file": (_audit_workbook(True), "审计项目管理系统.xlsx")},
                           content_type="multipart/form-data")
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["status"] == "preflight_failed"
    assert any(item["sheet"] == "issues" and item["row"] == 2 and "不存在" in item["message"] for item in data["errors"])


def test_recovery_registration_and_confirmation_contract(client, auth_headers):
    created = client.post("/api/v2/audit/contracts/recoveries/validate", headers=auth_headers, json={
        "projectCode": "SJ2026-14", "period": "2026-11", "type": "cost", "amount": 86000,
        "basis": "供应商议价确认单", "confirmer": "成本管理部", "auditor": "测试管理员",
    })
    assert created.status_code == 200
    assert created.get_json()["data"]["record"]["statusCode"] == "pending_business"
    approved = client.post("/api/v2/audit/contracts/recoveries/WS2026-002/transition", headers=auth_headers, json={
        "action": "audit_approve", "currentStatus": "pending_audit",
    })
    assert approved.status_code == 200
    assert approved.get_json()["data"]["record"]["statusCode"] == "confirmed"


def test_recovery_is_persisted_for_database_project(app, client, auth_headers):
    with app.app_context():
        admin = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        db.session.add(AuditProject(
            code="SJ-DB-001", name="数据库审计项目", status="进行中", raw_json={},
            source_import_batch_id="batch-placeholder", source_import_row_id="row-placeholder", created_by=admin.id,
        ))
        db.session.commit()
    created = client.post("/api/v2/audit/contracts/recoveries/validate", headers=auth_headers, json={
        "projectCode": "SJ-DB-001", "period": "2026-11", "type": "direct", "amount": 125000,
        "basis": "追回到账确认单", "confirmer": "财经中心", "auditor": "测试管理员",
    })
    assert created.status_code == 200
    result = created.get_json()["data"]
    assert result["persisted"] is True
    code = result["record"]["code"]
    confirmed = client.post(f"/api/v2/audit/contracts/recoveries/{code}/transition", headers=auth_headers, json={
        "action": "business_confirm", "currentStatus": "pending_business", "note": "业务确认无误",
    })
    assert confirmed.status_code == 200
    assert confirmed.get_json()["data"]["record"]["statusCode"] == "pending_audit"
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(AuditRecovery.id))) == 1


def test_batch_rectification_returns_per_item_result(client, auth_headers):
    response = client.post("/api/v2/audit/contracts/rectifications/batch-transition", headers=auth_headers, json={
        "action": "request_complete", "note": "本批整改材料已提交。", "items": [
            {"code": "SJ2026-14ZG01", "currentStatus": "in_progress"},
            {"code": "SJ2026-15ZG01", "currentStatus": "pending"},
        ],
    })
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["successCount"] == 1
    assert data["errorCount"] == 1
    assert data["results"][1]["errorCode"] == "INVALID_STATUS_TRANSITION"


def test_attachment_versions_are_saved(client, auth_headers):
    response = client.post("/api/v2/audit/contracts/attachments/preview", headers=auth_headers, data={
        "file": (io.BytesIO(b"%PDF-1.4 preview evidence"), "整改确认单.pdf"),
        "objectType": "recovery", "objectCode": "WS2026-002", "category": "成果依据", "currentVersion": "2",
    }, content_type="multipart/form-data")
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["persisted"] is True
    assert data["record"]["version"] == 1
    assert data["record"]["parentVersion"] is None
    second = client.post("/api/v2/audit/contracts/attachments/preview", headers=auth_headers, data={
        "file": (io.BytesIO(b"%PDF-1.4 second version"), "整改确认单.pdf"),
        "objectType": "recovery", "objectCode": "WS2026-002", "category": "成果依据", "currentVersion": "1",
    }, content_type="multipart/form-data").get_json()["data"]["record"]
    assert second["version"] == 2 and second["parentVersion"] == 1


def test_attachment_preview_and_download_are_authorized(app, client, auth_headers):
    with app.app_context():
        admin = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        db.session.add(AuditProject(
            code="SJ-ATT-001", name="附件鉴权项目", status="进行中", owner="鲁大师", members="行歌",
            raw_json={}, source_import_batch_id="batch-att", source_import_row_id="row-att", created_by=admin.id,
        ))
        db.session.commit()
    uploaded = client.post("/api/v2/audit/contracts/attachments/preview", headers=auth_headers, data={
        "file": (io.BytesIO(b"%PDF-1.4 authorized draft"), "审计底稿.pdf"),
        "objectType": "project", "objectCode": "SJ-ATT-001", "category": "审计底稿", "currentVersion": "0",
    }, content_type="multipart/form-data")
    assert uploaded.status_code == 200
    attachment_id = uploaded.get_json()["data"]["record"]["id"]
    preview = client.get(f"/api/v2/attachments/{attachment_id}/preview", headers=auth_headers)
    assert preview.status_code == 200
    assert preview.headers.get("Content-Disposition", "").startswith("inline")
    assert preview.data.startswith(b"%PDF-1.4")
    download = client.get(f"/api/v2/attachments/{attachment_id}/download", headers=auth_headers)
    assert download.status_code == 200
    assert "attachment" in download.headers.get("Content-Disposition", "")


def test_attachment_download_requires_object_membership(app, client, auth_headers):
    with app.app_context():
        admin = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        db.session.add(AuditProject(
            code="SJ-ATT-002", name="受限附件项目", status="进行中", owner="鲁大师", members="行歌",
            raw_json={}, source_import_batch_id="batch-att-2", source_import_row_id="row-att-2", created_by=admin.id,
        ))
        read = SysPermission(code="audit:workspace:read", name="查看审计", module="审计")
        write = SysPermission(code="audit:workspace:write", name="维护审计", module="审计")
        role = SysRole(code="limited_auditor", name="受限审计员", permissions=[read, write])
        outsider = SysUser(username="outsider", name="局外人", password_hash="", status="active", roles=[role])
        outsider.set_password("Outsider123!")
        db.session.add_all([outsider])
        db.session.commit()
    uploaded = client.post("/api/v2/audit/contracts/attachments/preview", headers=auth_headers, data={
        "file": (io.BytesIO(b"%PDF-1.4 secret"), "受限报告.pdf"),
        "objectType": "project", "objectCode": "SJ-ATT-002", "category": "审计报告", "currentVersion": "0",
    }, content_type="multipart/form-data")
    attachment_id = uploaded.get_json()["data"]["record"]["id"]
    login = client.post("/api/v2/auth/login", json={"username": "outsider", "password": "Outsider123!"})
    headers = {"Authorization": f"Bearer {login.get_json()['data']['accessToken']}"}
    denied = client.get(f"/api/v2/attachments/{attachment_id}/download", headers=headers)
    assert denied.status_code == 403
    assert denied.get_json()["code"] == "PERMISSION_DENIED"
    upload_denied = client.post("/api/v2/audit/contracts/attachments/preview", headers=headers, data={
        "file": (io.BytesIO(b"%PDF-1.4 hack"), "越权上传.pdf"),
        "objectType": "project", "objectCode": "SJ-ATT-002", "category": "审计报告", "currentVersion": "1",
    }, content_type="multipart/form-data")
    assert upload_denied.status_code == 403


def test_import_confirmation_only_generates_migration_ticket(client, auth_headers):
    response = client.post("/api/v2/audit/contracts/import-confirm", headers=auth_headers, json={
        "originalName": "审计项目管理系统.xlsx", "totalCount": 128, "sheetCount": 3, "errorCount": 0,
    })
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["persisted"] is False
    assert data["ticket"]["status"] == "awaiting_migration"
    rejected = client.post("/api/v2/audit/contracts/import-confirm", headers=auth_headers, json={
        "originalName": "审计项目管理系统.xlsx", "totalCount": 128, "sheetCount": 3, "errorCount": 2,
    })
    assert rejected.status_code == 409


def test_project_and_issue_can_be_updated(client, auth_headers):
    project = client.post("/api/v2/audit/contracts/projects/validate", headers=auth_headers, json={
        "name": "主档保存测试", "type": "专项审计", "level": "C", "source": "临时安排",
        "departments": "测试部门", "owner": "测试管理员", "startDate": "2026-11-11",
        "endDate": "2026-12-31", "summary": "验证项目主档和问题内容保存。",
    }).get_json()["data"]["record"]
    updated = client.post(f"/api/v2/audit/contracts/projects/{project['code']}/update", headers=auth_headers, json={
        "owner": "测试管理员", "members": "测试管理员、协作人", "departments": "测试部门", "endDate": "2026-12-20",
    })
    assert updated.status_code == 200
    record = updated.get_json()["data"]["record"]
    assert record["members"] == "测试管理员、协作人"
    assert record["endDate"] == "2026-12-20"

    issue = client.post("/api/v2/audit/contracts/issues/quick", headers=auth_headers, json={
        "projectCode": project["code"], "summary": "待保存问题", "risk": "M", "foundAt": "2026-11-12",
    }).get_json()["data"]["record"]
    saved = client.post(f"/api/v2/audit/contracts/issues/{issue['code']}/update", headers=auth_headers, json={
        "detail": "已补充问题详情", "loss": 1200, "recoverable": 800,
    })
    assert saved.status_code == 200
    issue_record = saved.get_json()["data"]["record"]
    assert issue_record["detail"] == "已补充问题详情"
    assert float(issue_record["loss"]) == 1200
    assert float(issue_record["recoverable"]) == 800
