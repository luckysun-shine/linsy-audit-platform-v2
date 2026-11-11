import json
from io import BytesIO

from openpyxl import Workbook

from app.extensions import db
from app.models import ManagementMonthlyPlan, ManagementPlanProgress


def _plan(period="2026-10", status="active", title="上月未完成事项"):
    return {"month": period, "module": "审计", "primaryProject": "渠道项目", "secondaryPlan": title,
            "deliverable": "输出管控规则", "owner": "行歌", "collaborators": "数字化",
            "startDate": f"{period}-01", "endDate": f"{period}-28", "status": status, "progress": 40}


def test_monthly_plan_crud_reviews_and_summary(client, auth_headers, app):
    created = client.post("/api/v2/management/monthly-plans", headers=auth_headers, json={
        **_plan("2026-11"), "review1Status": "normal", "review1": "按计划推进",
    })
    assert created.status_code == 201
    item = created.get_json()["data"]
    assert item["code"].startswith("JH202611-") and item["review1"] == "按计划推进"
    updated = client.put(f"/api/v2/management/monthly-plans/{item['id']}", headers=auth_headers, json={
        "version": item["version"], "progress": 80, "status": "risk", "supportNeeded": "需要管理者协调",
        "review2Status": "risk", "review2": "节点存在风险",
    })
    assert updated.status_code == 200
    data = updated.get_json()["data"]
    assert data["version"] == 2 and data["review2Status"] == "risk"
    progress = client.post(f"/api/v2/management/monthly-plans/{item['id']}/progress", headers=auth_headers, json={
        "version": data["version"], "progress": 100, "status": "completed", "content": "已交付",
    })
    assert progress.get_json()["data"]["progress"] == 100
    summary = client.get("/api/v2/management/monthly-plans/summary?period=2026-11", headers=auth_headers).get_json()["data"]
    assert summary["total"] == summary["completed"] == 1
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ManagementPlanProgress)) == 3


def test_copy_previous_only_copies_unfinished_and_is_idempotent(client, auth_headers):
    client.post("/api/v2/management/monthly-plans", headers=auth_headers, json=_plan(status="active"))
    client.post("/api/v2/management/monthly-plans", headers=auth_headers, json=_plan(status="completed", title="已完成事项"))
    first = client.post("/api/v2/management/monthly-plans/copy-previous", headers=auth_headers, json={"targetPeriod": "2026-11"})
    second = client.post("/api/v2/management/monthly-plans/copy-previous", headers=auth_headers, json={"targetPeriod": "2026-11"})
    assert first.get_json()["data"]["createdCount"] == 1
    assert second.get_json()["data"]["createdCount"] == 0
    rows = client.get("/api/v2/management/monthly-plans?period=2026-11", headers=auth_headers).get_json()["data"]
    assert len(rows) == 1 and rows[0]["sourcePlanId"]


def test_monthly_plan_import_month_binding_commit_and_rollback(client, auth_headers, app):
    workbook = Workbook(); sheet = workbook.active
    sheet.append(["归属月份", "模块", "一级项目", "二级计划", "交付标准", "担责人", "协助人", "开始时间", "结束时间", "状态", "完成比例", "备注", "支持需求"])
    sheet.append(["2026-11", "监察", "案件调查", "材料商案件调查", "监察报告", "生豪", "嘲风", "2026-11-01", "2026-11-30", "进行中", 30, "", ""])
    output = BytesIO(); workbook.save(output)
    response = client.post("/api/v2/imports/preflight", headers=auth_headers, data={
        "file": (BytesIO(output.getvalue()), "月度计划.xlsx"), "templateCode": "monthly-priority-plan",
        "context": json.dumps({"period": "2026-11"}),
    })
    batch = response.get_json()["data"]
    assert batch["status"] == "ready"
    client.post(f"/api/v2/imports/batches/{batch['id']}/commit", headers=auth_headers)
    with app.app_context():
        item = db.session.scalar(db.select(ManagementMonthlyPlan))
        assert item.period == "2026-11" and item.status == "active"
    client.post(f"/api/v2/imports/batches/{batch['id']}/rollback", headers=auth_headers)
    with app.app_context():
        assert db.session.scalar(db.select(ManagementMonthlyPlan)).deleted_at is not None


def test_monthly_plan_import_rejects_wrong_page_month(client, auth_headers):
    workbook = Workbook(); sheet = workbook.active
    sheet.append(["归属月份", "模块", "一级项目", "二级计划", "交付标准", "担责人"])
    sheet.append(["2026-10", "审计", "项目", "计划", "报告", "行歌"])
    output = BytesIO(); workbook.save(output)
    response = client.post("/api/v2/imports/preflight", headers=auth_headers, data={
        "file": (BytesIO(output.getvalue()), "错误月份.xlsx"), "templateCode": "monthly-priority-plan",
        "context": json.dumps({"period": "2026-11"}),
    })
    data = response.get_json()["data"]
    assert data["status"] == "preflight_failed"
    assert "当前页面月份" in data["summary"]["errorSamples"][0]["message"]
