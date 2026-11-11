import json
from io import BytesIO

from openpyxl import Workbook

from app.extensions import db
from app.models import ManagementConsultation, ManagementMetric, ManagementMetricMonthValue


def _xlsx(headers, rows):
    workbook = Workbook(); sheet = workbook.active; sheet.title = "明细"
    sheet.append(headers)
    for row in rows: sheet.append(row)
    output = BytesIO(); workbook.save(output); return output.getvalue()


def _preflight(client, headers, template, content, context=None):
    data = {"file": (BytesIO(content), "台账.xlsx"), "templateCode": template}
    if context: data["context"] = json.dumps(context)
    return client.post("/api/v2/imports/preflight", data=data, headers=headers)


def test_management_metric_online_edit_and_version_conflict(client, auth_headers):
    created = client.post("/api/v2/management/metrics", headers=auth_headers, json={
        "year": 2026, "module": "监察", "name": "案件调查完成数", "annualTarget": 80,
        "unit": "起", "aggregation": "sum",
    })
    assert created.status_code == 201
    metric = created.get_json()["data"]
    saved = client.put(f"/api/v2/management/metrics/{metric['id']}/months/2026-11", headers=auth_headers,
        json={"planValue": 8, "actualValue": 6, "note": "本月在办", "source": "监察工作明细"})
    assert saved.status_code == 200
    value = saved.get_json()["data"]
    assert value["actualValue"] == 6
    conflict = client.put(f"/api/v2/management/metrics/{metric['id']}/months/2026-11", headers=auth_headers,
        json={"version": 999, "actualValue": 7})
    assert conflict.status_code == 409


def test_consultation_month_binding_crud_and_summary(client, auth_headers):
    response = client.post("/api/v2/management/consultations", headers=auth_headers, json={
        "consultMonth": "2026-11", "module": "数字化", "department": "财经中心",
        "requester": "小林", "content": "咨询数据口径", "category": "专业指导型",
        "status": "completed", "handler": "阿元", "result": "已答复",
    })
    assert response.status_code == 201
    item = response.get_json()["data"]
    assert item["code"].startswith("ZX202611-")
    november = client.get("/api/v2/management/consultations?period=2026-11", headers=auth_headers).get_json()["data"]
    october = client.get("/api/v2/management/consultations?period=2026-10", headers=auth_headers).get_json()["data"]
    assert november["total"] == 1 and october["total"] == 0
    summary = client.get("/api/v2/management/consultations/summary?period=2026-11", headers=auth_headers).get_json()["data"]
    assert summary["total"] == summary["completed"] == 1
    updated = client.put(f"/api/v2/management/consultations/{item['id']}", headers=auth_headers,
        json={"version": item["version"], "status": "processing"})
    assert updated.status_code == 200 and updated.get_json()["data"]["version"] == 2


def test_department_ledger_import_commit_and_scoped_rollback(client, auth_headers, app):
    headers = ["年度", "模块", "指标名称", "年度目标", "单位", "统计方式", "月份", "计划值", "实际值", "工作说明", "数据依据"]
    rows = [[2026, "监察", "案件调查完成数", 80, "起", "累计", "2026-11", 8, 6, "本月完成", "监察明细"]]
    batch = _preflight(client, auth_headers, "department-management-ledger", _xlsx(headers, rows)).get_json()["data"]
    assert batch["status"] == "ready"
    committed = client.post(f"/api/v2/imports/batches/{batch['id']}/commit", headers=auth_headers)
    assert committed.status_code == 200
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ManagementMetric)) == 1
        assert db.session.scalar(db.select(db.func.count()).select_from(ManagementMetricMonthValue)) == 1
    client.post(f"/api/v2/imports/batches/{batch['id']}/rollback", headers=auth_headers)
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ManagementMetricMonthValue)) == 0


def test_consultation_import_normalizes_status_and_rolls_back(client, auth_headers, app):
    headers = ["登记编号", "归属月份", "模块", "咨询一级部门", "咨询人", "咨询内容", "咨询类型", "处理状态", "经办人", "答复结论", "备注"]
    rows = [["ZX202611-009", "2026年11月", "监察", "产品中心", "小朱", "合作商走访咨询", "需求介入型", "完成", "监察组", "已反馈", ""]]
    batch = _preflight(client, auth_headers, "consultation-work-ledger", _xlsx(headers, rows)).get_json()["data"]
    assert batch["status"] == "ready"
    client.post(f"/api/v2/imports/batches/{batch['id']}/commit", headers=auth_headers)
    with app.app_context():
        item = db.session.scalar(db.select(ManagementConsultation))
        assert item.period == "2026-11" and item.status == "completed"
    client.post(f"/api/v2/imports/batches/{batch['id']}/rollback", headers=auth_headers)
    with app.app_context():
        assert db.session.scalar(db.select(ManagementConsultation)).deleted_at is not None
