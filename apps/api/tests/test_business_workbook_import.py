from io import BytesIO

from openpyxl import Workbook

from app.extensions import db
from app.models import AuditIssue, AuditProject, AuditRectification, SupervisionCase


def _xlsx(sheets):
    workbook = Workbook()
    workbook.remove(workbook.active)
    for name, rows in sheets:
        sheet = workbook.create_sheet(name)
        for row in rows:
            sheet.append(row)
    content = BytesIO()
    workbook.save(content)
    content.seek(0)
    return content


def test_audit_workbook_preflight_commit_and_rollback(app, client, auth_headers):
    content = _xlsx([
        ("🚩项目", [["项目编码", "项目名称", "项目状态"], ["SJ-001", "采购专项审计", "进行中"]]),
        ("☑️问题发现", [["问题编码", "归属项目", "问题概要"], ["WT-001", "SJ-001", "采购价格校验缺失"]]),
        ("⏩️整改任务", [["任务编码", "归属项目", "任务项", "整改状态"], ["ZG-001", "SJ-001", "补充价格校验", "进行中"], [None, "SJ-001", None, None]]),
    ])
    response = client.post("/api/v2/audit/imports/preflight", headers=auth_headers, data={"file": (content, "审计项目管理系统.xlsx")})
    assert response.status_code == 201
    batch = response.get_json()["data"]
    assert batch["status"] == "ready"
    assert batch["summary"]["entityCounts"] == {"projects": 1, "issues": 1, "rectifications": 1}

    response = client.post(f"/api/v2/audit/imports/{batch['id']}/commit", headers=auth_headers)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(AuditProject)) == 1
        assert db.session.scalar(db.select(db.func.count()).select_from(AuditIssue)) == 1
        assert db.session.scalar(db.select(db.func.count()).select_from(AuditRectification)) == 1

    response = client.post(f"/api/v2/audit/imports/{batch['id']}/rollback", headers=auth_headers)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(AuditProject)) == 0


def test_case_workbook_aggregates_duplicate_headers(app, client, auth_headers):
    content = _xlsx([("数据", [
        ["案件编码", "案件名称", "案件状态", "员工姓名", "员工姓名", "处罚金额（元）", "单号"],
        ["JC-001", "供应商质量案件", "调查中", "张三", "李四", "1,200.50元", "DOC-1"],
        ["JC-001", "供应商质量案件", "调查中", "张三", "王五", 300, "DOC-2"],
    ])])
    response = client.post("/api/v2/supervision/imports/preflight", headers=auth_headers, data={"file": (content, "案件档案表.xlsx")})
    assert response.status_code == 201
    batch = response.get_json()["data"]
    assert batch["status"] == "ready"
    assert batch["summary"]["physicalRowCount"] == 2
    assert batch["summary"]["caseCount"] == 1
    assert batch["summary"]["sheets"][0]["duplicateHeaders"] == ["员工姓名"]

    response = client.post(f"/api/v2/supervision/imports/{batch['id']}/commit", headers=auth_headers)
    assert response.status_code == 200
    with app.app_context():
        case = db.session.scalar(db.select(SupervisionCase))
        assert case.code == "JC-001"
        assert float(case.penalty_amount) == 1500.5

    response = client.post(f"/api/v2/supervision/imports/{batch['id']}/rollback", headers=auth_headers)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(SupervisionCase)) == 0
