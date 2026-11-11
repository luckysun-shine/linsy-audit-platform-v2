from app.extensions import db
from app.models import ModelProjectRevision, ModelRunRecord, ModelSqlVersion


def _payload():
    return {
        "name": "经销商导单监测", "projectType": "风险监测模型", "businessDomain": "经销商管理",
        "owner": "阿元", "status": "developing", "runCycle": "每日", "description": "识别异常导单",
        "modelLogic": "订单区域与授权区域交叉比对", "sourceTables": "ODS_ORDER\nDIM_DEALER",
        "procedure": "PROC_REFRESH_DEALER\nPROC_MONITOR", "sqlCode": "SELECT * FROM ODS_ORDER",
        "updateOrder": "1. 刷新底表\n2. 执行模型", "validationRule": "订单数差异不超过0.1%",
    }


def test_model_project_crud_versions_and_dependencies(client, auth_headers, app):
    created = client.post("/api/v2/model-projects", headers=auth_headers, json=_payload())
    assert created.status_code == 201
    item = created.get_json()["data"]
    assert item["code"].startswith("MX") and item["sqlVersion"] == 1
    assert item["sourceTables"].splitlines() == ["ODS_ORDER", "DIM_DEALER"]
    assert len(item["dependencies"]) == 4

    updated = client.put(f"/api/v2/model-projects/{item['id']}", headers=auth_headers, json={
        "lockVersion": item["lockVersion"], "modelLogic": "更新后的规则逻辑",
        "sqlCode": "SELECT id FROM ODS_ORDER", "changeNote": "增加字段筛选",
        "sourceTables": "ODS_ORDER\nDIM_STORE", "procedure": "PROC_MONITOR_V2",
    })
    assert updated.status_code == 200
    saved = updated.get_json()["data"]
    assert saved["lockVersion"] == 2 and saved["sqlVersion"] == 2
    assert saved["sourceTables"].splitlines() == ["ODS_ORDER", "DIM_STORE"]

    versions = client.get(f"/api/v2/model-projects/{item['id']}/sql-versions", headers=auth_headers).get_json()["data"]
    revisions = client.get(f"/api/v2/model-projects/{item['id']}/revisions", headers=auth_headers).get_json()["data"]
    assert [row["versionNo"] for row in versions] == [2, 1]
    assert len(revisions) == 2 and revisions[0]["snapshot"]["modelLogic"] == "更新后的规则逻辑"
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ModelSqlVersion)) == 2
        assert db.session.scalar(db.select(db.func.count()).select_from(ModelProjectRevision)) == 2


def test_model_project_optimistic_lock_and_soft_delete(client, auth_headers):
    item = client.post("/api/v2/model-projects", headers=auth_headers, json=_payload()).get_json()["data"]
    conflict = client.put(f"/api/v2/model-projects/{item['id']}", headers=auth_headers,
                          json={"lockVersion": 99, "name": "错误覆盖"})
    assert conflict.status_code == 409 and conflict.get_json()["code"] == "VERSION_CONFLICT"
    deleted = client.delete(f"/api/v2/model-projects/{item['id']}", headers=auth_headers)
    assert deleted.status_code == 200
    rows = client.get("/api/v2/model-projects", headers=auth_headers).get_json()["data"]
    assert rows == []


def test_model_run_is_queued_until_executor_updates_it(client, auth_headers, app):
    project = client.post("/api/v2/model-projects", headers=auth_headers, json=_payload()).get_json()["data"]
    queued = client.post(f"/api/v2/model-projects/{project['id']}/runs", headers=auth_headers, json={}).get_json()["data"]
    assert queued["status"] == "queued" and "等待任务执行器" in queued["message"]
    completed = client.put(f"/api/v2/model-projects/{project['id']}/runs/{queued['id']}", headers=auth_headers, json={
        "status": "success", "durationSeconds": 62, "rows": 1200, "message": "校验通过",
    }).get_json()["data"]
    assert completed["status"] == "success" and completed["duration"] == "1分2秒"
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ModelRunRecord)) == 1
