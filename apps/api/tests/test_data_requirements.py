from app.extensions import db
from app.models import DataRequirementDelivery, DataRequirementRevision


def _payload():
    return {
        "title": "经销商返利异常数据提取", "description": "核对政策阈值与实际返利",
        "dataScope": "2026年经销商返利及政策数据", "requestedOn": "2026-11-01",
        "requester": "何静", "department": "审计监察部", "priority": "high",
        "assignee": "阿元", "expectedDate": "2026-11-15",
        "sql": "SELECT * FROM fact_dealer_rebate", "changeNote": "创建首版逻辑",
    }


def test_requirement_crud_sql_versions_and_summary(client, auth_headers, app):
    created = client.post("/api/v2/data-requirements", headers=auth_headers, json=_payload())
    assert created.status_code == 201
    item = created.get_json()["data"]
    assert item["code"].startswith("DR") and item["status"] == "pending"
    assert item["deliveries"][0]["sqlVersion"] == 1

    processing = client.put(f"/api/v2/data-requirements/{item['id']}", headers=auth_headers, json={
        "version": item["version"], "status": "processing", "progress": 40,
        "sql": "SELECT dealer_id, rebate FROM fact_dealer_rebate", "changeNote": "进入开发并更新字段",
    })
    assert processing.status_code == 200
    saved = processing.get_json()["data"]
    assert saved["status"] == "processing" and saved["progress"] == 40
    assert [row["sqlVersion"] for row in saved["deliveries"] if row["type"] == "sql"] == [1, 2]
    summary = client.get("/api/v2/data-requirements/summary", headers=auth_headers).get_json()["data"]
    assert summary["total"] == summary["active"] == summary["processing"] == 1
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(DataRequirementRevision)) == 2


def test_requirement_status_rules_and_completion_acceptance(client, auth_headers):
    item = client.post("/api/v2/data-requirements", headers=auth_headers, json=_payload()).get_json()["data"]
    invalid = client.put(f"/api/v2/data-requirements/{item['id']}", headers=auth_headers,
                         json={"version": item["version"], "status": "completed"})
    assert invalid.status_code == 422 and invalid.get_json()["code"] == "INVALID_STATUS_TRANSITION"
    processing = client.put(f"/api/v2/data-requirements/{item['id']}", headers=auth_headers,
                            json={"version": item["version"], "status": "processing"}).get_json()["data"]
    acceptance = client.put(f"/api/v2/data-requirements/{item['id']}", headers=auth_headers,
                            json={"version": processing["version"], "status": "acceptance"}).get_json()["data"]
    missing = client.put(f"/api/v2/data-requirements/{item['id']}", headers=auth_headers,
                         json={"version": acceptance["version"], "status": "completed"})
    assert missing.status_code == 422 and "交付结果和验收说明" in missing.get_json()["message"]
    completed = client.put(f"/api/v2/data-requirements/{item['id']}", headers=auth_headers, json={
        "version": acceptance["version"], "status": "completed",
        "deliveryResult": "已交付数据文件和口径说明", "acceptanceNote": "业务确认通过",
    }).get_json()["data"]
    assert completed["progress"] == 100 and completed["completedDate"]


def test_requirement_delivery_node_and_version_conflict(client, auth_headers, app):
    item = client.post("/api/v2/data-requirements", headers=auth_headers, json=_payload()).get_json()["data"]
    conflict = client.put(f"/api/v2/data-requirements/{item['id']}", headers=auth_headers,
                          json={"version": 99, "title": "覆盖"})
    assert conflict.status_code == 409
    added = client.post(f"/api/v2/data-requirements/{item['id']}/deliveries", headers=auth_headers, json={
        "title": "业务口径确认", "type": "analysis", "plannedAt": "2026-11-05", "status": "in_progress",
    })
    assert added.status_code == 201
    requirement = added.get_json()["data"]
    node = next(row for row in requirement["deliveries"] if row["title"] == "业务口径确认")
    updated = client.put(f"/api/v2/data-requirements/{item['id']}/deliveries/{node['id']}", headers=auth_headers,
                         json={"status": "completed", "resultNote": "口径已确认"})
    assert next(row for row in updated.get_json()["data"]["deliveries"] if row["id"] == node["id"])["status"] == "completed"
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(DataRequirementDelivery)) == 2


def test_requirement_list_omits_sql_and_empty_save_keeps_it(client, auth_headers):
    created = client.post("/api/v2/data-requirements", headers=auth_headers, json=_payload()).get_json()["data"]
    listed = client.get("/api/v2/data-requirements", headers=auth_headers).get_json()["data"][0]
    assert listed["sql"] == "" and listed["deliveries"] == []
    saved = client.put(f"/api/v2/data-requirements/{created['id']}", headers=auth_headers, json={
        **listed, "version": created["version"], "title": "标题已改",
    }).get_json()["data"]
    assert saved["title"] == "标题已改" and saved["sql"] == "SELECT * FROM fact_dealer_rebate"


def test_requirement_sql_record_can_be_named_edited_and_removed(client, auth_headers):
    item = client.post("/api/v2/data-requirements", headers=auth_headers, json=_payload()).get_json()["data"]
    created = client.post(f"/api/v2/data-requirements/{item['id']}/deliveries", headers=auth_headers, json={
        "title": "返利明细", "type": "sql", "sqlCode": "SELECT 1", "status": "completed",
    }).get_json()["data"]
    script = next(row for row in created["deliveries"] if row["title"] == "返利明细")
    assert script["sqlCode"] == "SELECT 1" and created["sql"] == "SELECT 1"
    updated = client.put(f"/api/v2/data-requirements/{item['id']}/deliveries/{script['id']}", headers=auth_headers, json={
        "title": "返利明细核对", "sqlCode": "SELECT 2",
    }).get_json()["data"]
    saved = next(row for row in updated["deliveries"] if row["id"] == script["id"])
    assert saved["title"] == "返利明细核对" and saved["sqlCode"] == "SELECT 2" and updated["sql"] == "SELECT 2"
    removed = client.delete(f"/api/v2/data-requirements/{item['id']}/deliveries/{script['id']}", headers=auth_headers)
    assert removed.status_code == 200
    body = removed.get_json()["data"]
    assert all(row["id"] != script["id"] for row in body["deliveries"])
    assert body["sql"] == "SELECT * FROM fact_dealer_rebate"
