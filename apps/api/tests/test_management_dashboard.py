from datetime import date, datetime

from app.extensions import db
from app.models import (
    AuditIssue, AuditProject, AuditRecovery, AuditRectification,
    DataRequirement, ManagementConsultation, ManagementMonthlyPlan,
    ModelProject, ModelRunRecord, SysPermission, SysRole, SysUser,
)


def test_digital_dashboard_aggregates_live_business_data(app, client, auth_headers):
    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        project = ModelProject(
            code="MX2026-001", name="发票风险监测", owner="测试管理员", status="active",
            created_by=actor.id, updated_by=actor.id,
        )
        requirement = DataRequirement(
            code="DR2026-001", title="返利异常数据", data_scope="2026年数据", requested_on=date(2026, 11, 2),
            requester="何静", department="审计监察部", assignee="测试管理员", status="processing",
            expected_date=date(2026, 11, 8), priority="urgent", progress=60,
            created_by=actor.id, updated_by=actor.id,
        )
        db.session.add_all([project, requirement])
        db.session.flush()
        db.session.add(ModelRunRecord(
            project_id=project.id, run_code="RUN-001", started_at=datetime(2026, 11, 5, 9),
            status="failed", operator_name="测试管理员", message="数据源超时",
        ))
        db.session.commit()

    response = client.get(
        "/api/v2/management/dashboard?period=2026-11&role=digitalLead", headers=auth_headers
    )
    assert response.status_code == 200
    payload = response.get_json()["data"]
    assert payload["roleKey"] == "digitalLead"
    assert payload["canSwitchRole"] is True
    assert payload["metrics"][0]["value"] == "1"
    assert payload["metrics"][2]["value"] == "1"
    assert payload["metrics"][3]["value"] == "2"
    assert payload["trend"]["a"][-1] == 1
    assert any(item["status"] == "需处理" for item in payload["focus"])


def test_person_role_cannot_override_dashboard_role(app, client):
    with app.app_context():
        permission = SysPermission(code="management:dashboard:read", name="查看管理看板", module="管理驾驶舱")
        role = SysRole(code="auditor", name="审计人员", permissions=[permission])
        user = SysUser(username="auditor01", name="陈凯", password_hash="", status="active", roles=[role])
        user.set_password("Audit123!")
        db.session.add(user)
        db.session.flush()
        db.session.add_all([
            ManagementMonthlyPlan(
                business_code="MP-001", period="2026-11", sequence_no=1, module="审计组",
                primary_project="采购审计", secondary_plan="完成现场检查", deliverable="底稿",
                owner="陈凯", status="active", progress=50, created_by=user.id, updated_by=user.id,
            ),
            ManagementMonthlyPlan(
                business_code="MP-002", period="2026-11", sequence_no=2, module="审计组",
                primary_project="返利审计", secondary_plan="形成报告", deliverable="报告",
                owner="其他人员", status="active", progress=30, created_by=user.id, updated_by=user.id,
            ),
            ManagementConsultation(
                registration_code="ZX-001", period="2026-11", module="审计组", department="采购中心",
                requester="李明", content="咨询采购制度", category="制度咨询", status="processing",
                handler="陈凯", created_by=user.id, updated_by=user.id,
            ),
        ])
        db.session.commit()

    login = client.post("/api/v2/auth/login", json={"username": "auditor01", "password": "Audit123!"})
    headers = {"Authorization": f"Bearer {login.get_json()['data']['accessToken']}"}
    response = client.get("/api/v2/management/dashboard?period=2026-11&role=chief", headers=headers)
    assert response.status_code == 200
    payload = response.get_json()["data"]
    assert payload["roleKey"] == "auditor"
    assert payload["canSwitchRole"] is False
    assert payload["scope"].startswith("仅本人负责或参与事项")
    assert payload["metrics"][0]["value"] == "1"


def test_audit_lead_dashboard_prefers_audit_ledger_metrics(app, client, auth_headers):
    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == "admin"))
        project = AuditProject(
            code="SJ2026-MGMT", name="管理看板审计项目", status="进行中", owner="测试管理员",
            raw_json={}, created_by=actor.id,
        )
        db.session.add(project)
        db.session.flush()
        db.session.add(AuditIssue(
            code="SJ2026-MGMT01", project_id=project.id, project_code=project.code, project_name=project.name,
            auditor="测试管理员", summary="高风险", risk_level="H", found_at=date(2026, 11, 3),
            raw_json={}, created_by=actor.id,
        ))
        db.session.add(AuditRectification(
            code="SJ2026-MGMTZG01", project_id=project.id, project_code=project.code, project_name=project.name,
            title="逾期任务", owner="测试部", auditor="测试管理员", due_date=date(2026, 11, 1),
            status="已逾期", raw_json={}, created_by=actor.id,
        ))
        db.session.add(AuditRecovery(
            code="WS2026-MGMT01", project_id=project.id, project_code=project.code, project_name=project.name,
            period="2026-11", recovery_type="direct", amount=250000, basis="确认单",
            confirmer="财经中心", auditor="测试管理员", status="confirmed", confirmed_at=date(2026, 11, 5),
            created_by=actor.id,
        ))
        db.session.commit()

    response = client.get(
        "/api/v2/management/dashboard?period=2026-11&role=auditLead", headers=auth_headers
    )
    assert response.status_code == 200
    payload = response.get_json()["data"]
    assert payload["roleKey"] == "auditLead"
    assert payload["metrics"][0]["label"] == "在审项目"
    assert payload["metrics"][0]["value"] == "1"
    assert payload["metrics"][1]["label"] == "高风险问题"
    assert payload["metrics"][1]["value"] == "1"
    assert payload["metrics"][3]["label"] == "确认挽损"
    assert "25.0万" in payload["metrics"][3]["value"]
