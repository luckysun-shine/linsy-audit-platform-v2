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


def test_ledger_category_steps_and_attention(client, auth_headers):
    created = client.post("/api/v2/model-projects", headers=auth_headers, json={
        **_payload(), "status": "running", "ledgerCategory": "经销商监管类", "monitorCycle": "周", "planDetail": "按周核对导单",
    }).get_json()["data"]
    assert created["ledgerCategory"] == "经销商监管类" and created["needsAttention"] is False
    step = client.post(f"/api/v2/model-projects/{created['id']}/steps", headers=auth_headers,
                       json={"title": "核对授权区域", "detail": "先找业务确认"}).get_json()["data"]
    assert step["pendingSteps"] == 1 and step["needsAttention"] is True
    assert step["steps"][0]["detail"] == "先找业务确认"
    edited = client.put(
        f"/api/v2/model-projects/{created['id']}/steps/{step['steps'][0]['id']}",
        headers=auth_headers,
        json={"title": "核对授权区域并留痕", "detail": "已电话确认口径"},
    ).get_json()["data"]
    assert edited["steps"][0]["title"] == "核对授权区域并留痕"
    assert edited["steps"][0]["detail"] == "已电话确认口径"
    listed = client.get("/api/v2/model-projects?category=经销商监管类", headers=auth_headers).get_json()["data"]
    assert [row["id"] for row in listed] == [created["id"]]
    done = client.put(f"/api/v2/model-projects/{created['id']}/steps/{step['steps'][0]['id']}", headers=auth_headers,
                      json={"status": "done"}).get_json()["data"]
    assert done["pendingSteps"] == 0 and done["needsAttention"] is False
    removed = client.delete(
        f"/api/v2/model-projects/{created['id']}/steps/{step['steps'][0]['id']}",
        headers=auth_headers,
    ).get_json()["data"]
    assert removed["steps"] == []


def test_model_run_can_trigger_linked_sync_pipeline(client, auth_headers, monkeypatch):
    created = client.post("/api/v2/model-projects", headers=auth_headers, json=_payload()).get_json()["data"]
    linked = client.put(f"/api/v2/model-projects/{created['id']}", headers=auth_headers, json={
        "lockVersion": created["lockVersion"], "syncPipelineId": 18, "runCycle": "每日", "cycleNote": "T+1 手动触发",
    }).get_json()["data"]
    assert linked["syncPipelineId"] == 18 and linked["cycleNote"] == "T+1 手动触发"

    monkeypatch.setattr("app.api.v2.model_projects.sync_bridge.list_pipelines", lambda: [
        {"id": 18, "name": "经销商监测链", "enabled": 1, "schedule_label": "手动", "step_count": 2, "last_status": ""},
    ])
    monkeypatch.setattr("app.api.v2.model_projects.sync_bridge.get_pipeline", lambda pipeline_id: {
        "id": pipeline_id, "name": "经销商监测链", "steps": [],
    })
    monkeypatch.setattr("app.api.v2.model_projects.sync_bridge.run_pipeline", lambda pipeline_id, biz_date: 88)
    monkeypatch.setattr("app.api.v2.model_projects.sync_bridge.get_run", lambda run_id: {
        "id": run_id, "name_snapshot": "经销商监测链", "status": "执行中", "trigger_mode": "手动",
        "biz_date": "2026-05-01", "duration": "", "error": None, "steps": [
            {"seq": 1, "step_type": "procedure", "name_snapshot": "sp_monitor", "status": "执行中",
             "detail": {"db": "audit", "procedure": "sp_monitor", "args": ["2026-05-01"]}, "error": None},
        ],
    })

    pipelines = client.get("/api/v2/model-projects/sync-pipelines", headers=auth_headers).get_json()["data"]
    assert pipelines[0]["id"] == 18
    run = client.post(f"/api/v2/model-projects/{linked['id']}/runs", headers=auth_headers, json={
        "bizDate": "2026-05-01", "trigger": "手动触发流水线",
    }).get_json()["data"]
    assert run["status"] == "running" and run["syncRunId"] == 88
    assert "经销商监测链" in run["message"]
    synced = client.get(f"/api/v2/model-projects/{linked['id']}/runs/{run['id']}/sync", headers=auth_headers).get_json()["data"]
    assert synced["syncRun"]["status"] == "执行中"
    assert synced["syncRun"]["steps"][0]["detail"]["procedure"] == "sp_monitor"


def test_personal_ledger_imports_into_mysql_tables(app, tmp_path):
    import sqlite3

    from app.models import DataRequirement, ModelProject, SysUser
    from app.services.personal_ledger_import import import_personal_ledger

    source = tmp_path / "workbench.db"
    connection = sqlite3.connect(source)
    connection.executescript("""
        CREATE TABLE projects (
            id TEXT, name TEXT, type TEXT, goal TEXT, status TEXT, progress INTEGER,
            due_date TEXT, next_action TEXT, category TEXT, sort_order INTEGER,
            monitor_cycle TEXT, cycle_note TEXT, plan_detail TEXT, monitor_logic TEXT,
            code_backup TEXT, code_note TEXT, created_at TEXT, updated_at TEXT
        );
        CREATE TABLE project_update_steps (
            id TEXT, project_id TEXT, title TEXT, detail TEXT, status TEXT, sort_order INTEGER, done_at TEXT
        );
        CREATE TABLE project_executions (
            id TEXT, project_id TEXT, executed_at TEXT, result TEXT, summary TEXT, evidence_note TEXT
        );
        CREATE TABLE data_requests (
            id TEXT, title TEXT, purpose TEXT, scope TEXT, caliber_notes TEXT, due_at TEXT,
            status TEXT, next_action TEXT, related_project_id TEXT, requester TEXT, department TEXT,
            sql_text TEXT, created_at TEXT, updated_at TEXT
        );
        CREATE TABLE data_request_sql_versions (
            id TEXT, request_id TEXT, version TEXT, sql_text TEXT, change_summary TEXT, created_at TEXT
        );
        INSERT INTO projects VALUES (
            'p1','经销商导单及私设网点监管','监测','识别导单','active',40,'',
            '补齐口径','经销商监管类',1,'周','每周一','规划说明','区域交叉比对',
            'SELECT 1','口径说明','2026-11-01 09:00:00','2026-11-02 09:00:00'
        );
        INSERT INTO project_update_steps VALUES ('s1','p1','核对授权区域','待业务确认','pending',1,NULL);
        INSERT INTO project_executions VALUES ('e1','p1','2026-11-02 10:00:00','success','已跑通','截图已归档');
        INSERT INTO data_requests VALUES (
            'r1','导单明细','提取异常导单','2026年订单','按授权区域','2026-11-10',
            'done','','p1','何静','审计监察部','SELECT id FROM orders',
            '2026-11-01 08:00:00','2026-11-03 08:00:00'
        );
        INSERT INTO data_request_sql_versions VALUES ('v1','r1','v1','SELECT id FROM orders','首版','2026-11-01 08:00:00');
    """)
    connection.commit()
    connection.close()
    with app.app_context():
        actor = db.session.scalar(db.select(SysUser))
        first = import_personal_ledger(str(source), actor.id)
        project = db.session.scalar(db.select(ModelProject).where(ModelProject.legacy_id == "p1"))
        requirement = db.session.scalar(db.select(DataRequirement).where(DataRequirement.legacy_id == "r1"))
        assert project.ledger_category == "经销商监管类" and project.needs_attention is True
        assert requirement.project_id == project.id and requirement.status == "completed"
        assert requirement.current_sql == "SELECT id FROM orders"
        second = import_personal_ledger(str(source), actor.id)
    assert first == {"projectsInserted": 1, "projectsSkipped": 0, "steps": 1, "executions": 1,
                     "requestsInserted": 1, "requestsSkipped": 0, "sqlVersions": 1}
    assert second["projectsInserted"] == 0 and second["projectsSkipped"] == 1
    assert second["requestsSkipped"] == 1 and second["sqlVersions"] == 0


def test_named_sql_scripts_can_be_added_renamed_and_removed(client, auth_headers):
    item = client.post("/api/v2/model-projects", headers=auth_headers, json=_payload()).get_json()["data"]
    missing = client.post(f"/api/v2/model-projects/{item['id']}/sql-scripts", headers=auth_headers, json={"title": "  "})
    assert missing.status_code == 422
    created = client.post(f"/api/v2/model-projects/{item['id']}/sql-scripts", headers=auth_headers, json={
        "title": "导单核对", "sqlCode": "SELECT 1",
    }).get_json()["data"]
    script = created["sqlScripts"][-1]
    assert script["title"] == "导单核对" and script["sqlCode"] == "SELECT 1"
    updated = client.put(f"/api/v2/model-projects/{item['id']}/sql-scripts/{script['id']}", headers=auth_headers, json={
        "title": "授权区域核对", "sqlCode": "SELECT 2",
    }).get_json()["data"]
    saved = next(row for row in updated["sqlScripts"] if row["id"] == script["id"])
    assert saved["title"] == "授权区域核对" and saved["sqlCode"] == "SELECT 2"
    removed = client.delete(f"/api/v2/model-projects/{item['id']}/sql-scripts/{script['id']}", headers=auth_headers)
    assert removed.status_code == 200
    assert all(row["id"] != script["id"] for row in removed.get_json()["data"]["sqlScripts"])


def _build_monitor_ledger_bytes():
    from io import BytesIO

    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "项目总台账"
    sheet["A1"] = "审监监测项目总台账"
    headers = [
        "项目编号", "监管类别", "项目名称", "项目状态", "负责人", "协助人",
        "建议监管周期", "实际监管周期", "数据来源", "项目规划详情", "监管逻辑",
        "计划上线日期", "实际上线日期", "最近执行日期", "规划优先级", "备注",
    ]
    sheet.append(headers)
    sheet.append([
        "YG-01", "员工监管类", "员工异常外出", "已上线", "阿元", "老凯",
        "建议：季度", None, "车辆外出、门禁", "核对上班时段是否离岗",
        "班次内外出超过30分钟记1次", "2026-09-01", "2026-09-01", None, "A0", "优化报表",
    ])
    sheet.append([
        "JX-01", "经销商监管类", "经销商导单监测", "规划中", "阿元", "嫣嫣",
        "建议：月度", None, "订单、授权区域", "识别异常导单", "跨区导单预警",
        "2026-12-01", None, None, "A1", None,
    ])
    sheet.append(["状态分类", None, None, None, None, None, None, None, None, None, None, None, None, None, None, None])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_monitor_project_ledger_excel_initializes_projects(client, auth_headers, app):
    from io import BytesIO

    from app.models import ModelProject

    payload = _build_monitor_ledger_bytes()
    preview = client.post(
        "/api/v2/model-projects/import",
        headers=auth_headers,
        data={"file": (BytesIO(payload), "审监监测台账.xlsx"), "preview": "true"},
        content_type="multipart/form-data",
    )
    assert preview.status_code == 200
    assert preview.get_json()["data"]["total"] == 2

    imported = client.post(
        "/api/v2/model-projects/import",
        headers=auth_headers,
        data={"file": (BytesIO(payload), "审监监测台账.xlsx"), "refresh": "true"},
        content_type="multipart/form-data",
    )
    assert imported.status_code == 200
    report = imported.get_json()["data"]
    assert report["inserted"] == 2 and report["updated"] == 0

    rows = client.get("/api/v2/model-projects", headers=auth_headers).get_json()["data"]
    assert {row["code"] for row in rows} == {"YG-01", "JX-01"}
    online = next(row for row in rows if row["code"] == "YG-01")
    assert online["status"] == "running"
    assert online["ledgerCategory"] == "员工监管类"
    assert online["assistant"] == "老凯"
    assert online["planPriority"] == "A0"
    assert online["plannedOnlineDate"] == "2026-09-01"
    assert online["actualOnlineDate"] == "2026-09-01"
    assert "外出超过30分钟" in online["modelLogic"]

    again = client.post(
        "/api/v2/model-projects/import",
        headers=auth_headers,
        data={"file": (BytesIO(payload), "审监监测台账.xlsx")},
        content_type="multipart/form-data",
    ).get_json()["data"]
    assert again["skipped"] == 2 and again["inserted"] == 0

    with app.app_context():
        assert db.session.scalar(
            db.select(db.func.count()).select_from(ModelProject).where(ModelProject.deleted_at.is_(None))
        ) == 2
