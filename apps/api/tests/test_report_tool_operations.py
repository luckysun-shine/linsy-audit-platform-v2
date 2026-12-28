from app.extensions import db
from app.models import OpsSubscription, SysUser


def test_report_workspace_contains_batches_reconciliation_and_history(client, auth_headers):
    response = client.get('/api/v2/operations/reports', headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is False and data['migrationPending'] is True
    assert data['subscriptionPersisted'] is True
    assert len(data['batches']) >= 3 and data['catalog'][0]['reconciliation']['filters'] == 'passed'
    assert data['runs'][0]['retentionUntil'] and data['subscriptions']


def test_report_subscription_persists_and_reads_back(client, auth_headers):
    response = client.put(
        '/api/v2/operations/reports/dealer-lead/subscription',
        headers=auth_headers,
        json={'enabled': True},
    )
    assert response.status_code == 200
    body = response.get_json()['data']
    assert body['persisted'] is True and body['enabled'] is True
    assert body['report']['subscribed'] is True

    again = client.put(
        '/api/v2/operations/reports/dealer-lead/subscription',
        headers=auth_headers,
        json={'enabled': False},
    )
    assert again.status_code == 200 and again.get_json()['data']['enabled'] is False

    workspace = client.get('/api/v2/operations/reports', headers=auth_headers).get_json()['data']
    item = next(row for row in workspace['catalog'] if row['id'] == 'dealer-lead')
    assert item['subscribed'] is False
    assert 'dealer-lead' not in workspace['subscriptions']

    invalid = client.put(
        '/api/v2/operations/reports/product-margin/subscription',
        headers=auth_headers,
        json={'enabled': 'yes'},
    )
    assert invalid.status_code == 422
    missing = client.put(
        '/api/v2/operations/reports/missing/subscription',
        headers=auth_headers,
        json={'enabled': True},
    )
    assert missing.status_code == 404


def test_report_preview_returns_reconciliation_contract(client, auth_headers):
    response = client.post('/api/v2/operations/reports/purchase-bom-change/run', headers=auth_headers, json={'filters': {'month': '2026-10'}})
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['rowCount'] == 286 and data['reconciliation']['countVariance'] == 0
    invalid = client.post('/api/v2/operations/reports/purchase-bom-change/run', headers=auth_headers, json={'filters': []})
    assert invalid.status_code == 422


def test_async_report_export_persists_and_reads_back(client, auth_headers):
    response = client.post(
        '/api/v2/operations/reports/employee-attendance/exports',
        headers=auth_headers,
        json={'format': 'xlsx', 'filters': {'month': '2026-10'}},
    )
    assert response.status_code == 202
    payload = response.get_json()['data']
    task = payload['task']
    assert payload['persisted'] is True
    assert task['status'] == 'queued' and task['retentionUntil'] and task['reportId'] == 'employee-attendance'

    workspace = client.get('/api/v2/operations/reports', headers=auth_headers).get_json()['data']
    assert workspace['taskPersisted'] is True
    assert any(item['code'] == task['code'] for item in workspace['runs'])

    invalid = client.post(
        '/api/v2/operations/reports/employee-attendance/exports',
        headers=auth_headers,
        json={'format': 'exe'},
    )
    assert invalid.status_code == 422


def test_report_task_cancel_and_retry_follow_state_machine(client, auth_headers):
    cancelled = client.post('/api/v2/operations/report-tasks/RPT-20261110-006/cancel', headers=auth_headers, json={})
    assert cancelled.status_code == 200 and cancelled.get_json()['data']['task']['status'] == 'cancelled'
    invalid_cancel = client.post('/api/v2/operations/report-tasks/RPT-20261110-005/cancel', headers=auth_headers, json={})
    assert invalid_cancel.status_code == 409
    retried = client.post('/api/v2/operations/report-tasks/RPT-20261102-011/retry', headers=auth_headers, json={})
    assert retried.status_code == 200 and retried.get_json()['data']['task']['status'] == 'queued'


def test_tool_workspace_contains_quota_tasks_and_retention(client, auth_headers):
    response = client.get('/api/v2/operations/tools', headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is False and data['subscriptionPersisted'] is True
    assert data['taskPersisted'] is True
    assert len(data['catalog']) >= 4
    ip = next(item for item in data['catalog'] if item['id'] == 'ip')
    assert ip['quota']['daily'] == 5000 and ip['quota']['remaining'] == 5000
    assert all(task['retentionUntil'] for task in data['tasks'])


def test_tool_subscription_persists_and_is_user_scoped(app, client, auth_headers):
    response = client.put('/api/v2/operations/tools/competitor/subscription', headers=auth_headers, json={'enabled': True})
    assert response.status_code == 200
    assert response.get_json()['data']['persisted'] is True
    assert response.get_json()['data']['enabled'] is True

    workspace = client.get('/api/v2/operations/tools', headers=auth_headers).get_json()['data']
    item = next(row for row in workspace['catalog'] if row['id'] == 'competitor')
    assert item['subscribed'] is True
    assert 'competitor' in workspace['subscriptions']

    with app.app_context():
        admin = db.session.scalar(db.select(SysUser).where(SysUser.username == 'admin'))
        rows = db.session.scalars(
            db.select(OpsSubscription).where(
                OpsSubscription.user_id == admin.id,
                OpsSubscription.resource_type == 'tool',
                OpsSubscription.resource_id == 'competitor',
            )
        ).all()
        assert len(rows) == 1 and rows[0].enabled is True

    invalid = client.put('/api/v2/operations/tools/ip/subscription', headers=auth_headers, json={})
    assert invalid.status_code == 422


def test_tool_task_creation_persists_and_enforces_quota(client, auth_headers):
    response = client.post('/api/v2/operations/tools/ps/tasks', headers=auth_headers, json={'total': 30})
    assert response.status_code == 202
    payload = response.get_json()['data']
    task = payload['task']
    assert payload['persisted'] is True
    assert task['status'] == 'queued' and task['retentionUntil'] and task['toolId'] == 'ps'
    assert payload['quota']['used'] == 30 and payload['quota']['remaining'] == 170

    workspace = client.get('/api/v2/operations/tools', headers=auth_headers).get_json()['data']
    assert any(item['code'] == task['code'] for item in workspace['tasks'])

    exceeded = client.post('/api/v2/operations/tools/ps/tasks', headers=auth_headers, json={'total': 999})
    assert exceeded.status_code == 409 and exceeded.get_json()['code'] == 'QUOTA_EXCEEDED'
    invalid = client.post('/api/v2/operations/tools/ps/tasks', headers=auth_headers, json={'total': 0})
    assert invalid.status_code == 422


def test_persisted_tool_task_retry_and_cancel_rules(app, client, auth_headers):
    created = client.post('/api/v2/operations/tools/invoice/tasks', headers=auth_headers, json={'total': 5})
    code = created.get_json()['data']['task']['code']
    cancelled = client.post(f'/api/v2/operations/tool-tasks/{code}/cancel', headers=auth_headers, json={})
    assert cancelled.status_code == 200
    assert cancelled.get_json()['data']['task']['status'] == 'cancelled'

    created2 = client.post('/api/v2/operations/tools/invoice/tasks', headers=auth_headers, json={'total': 3})
    code2 = created2.get_json()['data']['task']['code']
    from app.extensions import db
    from app.models import OpsOperationTask
    with app.app_context():
        row = db.session.scalar(db.select(OpsOperationTask).where(OpsOperationTask.code == code2))
        row.status = 'failed'
        row.progress = 40
        row.error = '模拟失败'
        db.session.commit()
    retried = client.post(f'/api/v2/operations/tool-tasks/{code2}/retry', headers=auth_headers, json={})
    assert retried.status_code == 200
    assert retried.get_json()['data']['persisted'] is True
    assert retried.get_json()['data']['task']['status'] == 'queued'
    assert retried.get_json()['data']['task']['progress'] == 0


def test_ops_executor_completes_export_and_allows_download(app, client, auth_headers):
    from app.services.ops_operation_executor import dispatch_ops_operation_tasks

    created = client.post(
        '/api/v2/operations/reports/employee-attendance/exports',
        headers=auth_headers,
        json={'format': 'xlsx', 'filters': {'month': '2026-10'}},
    )
    code = created.get_json()['data']['task']['code']
    with app.app_context():
        result = dispatch_ops_operation_tasks(limit=20, rounds=4)
        assert result['count'] >= 1
    workspace = client.get('/api/v2/operations/reports', headers=auth_headers).get_json()['data']
    task = next(item for item in workspace['runs'] if item['code'] == code)
    assert task['status'] == 'completed'
    assert task['progress'] == 100
    assert task['resultReady'] is True
    download = client.get(f'/api/v2/operations/report-tasks/{code}/result', headers=auth_headers)
    assert download.status_code == 200
    assert download.data
    assert 'attachment' in download.headers.get('Content-Disposition', '')


def test_ops_executor_completes_tool_task(app, client, auth_headers):
    from app.services.ops_operation_executor import dispatch_ops_operation_tasks

    created = client.post('/api/v2/operations/tools/ps/tasks', headers=auth_headers, json={'total': 9})
    code = created.get_json()['data']['task']['code']
    with app.app_context():
        dispatch_ops_operation_tasks(limit=20, rounds=5)
    workspace = client.get('/api/v2/operations/tools', headers=auth_headers).get_json()['data']
    task = next(item for item in workspace['tasks'] if item['code'] == code)
    assert task['status'] == 'completed'
    assert task['completed'] == 9
    assert task['resultReady'] is True
    download = client.get(f'/api/v2/operations/tool-tasks/{code}/result', headers=auth_headers)
    assert download.status_code == 200


def test_excel_unified_task_executes_merge(app, client, auth_headers):
    import io

    from app.services.ops_operation_executor import dispatch_ops_operation_tasks
    from openpyxl import Workbook

    def _xlsx_bytes(rows):
        book = Workbook()
        sheet = book.active
        for row in rows:
            sheet.append(row)
        buf = io.BytesIO()
        book.save(buf)
        return buf.getvalue()

    created = client.post(
        "/api/v2/operations/tools/excel/tasks",
        headers=auth_headers,
        data={
            "payload": '{"total":1,"filters":{"operation":"merge","headerRow":0,"addSourceColumn":true,"columnMode":"union"}}',
            "files": [
                (io.BytesIO(_xlsx_bytes([["姓名", "部门"], ["甲", "审计"], ["乙", "监察"]])), "a.xlsx"),
                (io.BytesIO(_xlsx_bytes([["姓名", "部门"], ["丙", "数字化"]])), "b.xlsx"),
            ],
        },
        content_type="multipart/form-data",
    )
    assert created.status_code == 202
    body = created.get_json()["data"]
    assert body["stagedInputs"] == 2
    code = body["task"]["code"]
    with app.app_context():
        dispatch_ops_operation_tasks(limit=20, rounds=5)
    workspace = client.get("/api/v2/operations/tools", headers=auth_headers).get_json()["data"]
    task = next(item for item in workspace["tasks"] if item["code"] == code)
    assert task["status"] == "completed"
    assert task["resultReady"] is True
    assert str(task.get("resultFileName") or "").endswith(".xlsx")
    download = client.get(f"/api/v2/operations/tool-tasks/{code}/result", headers=auth_headers)
    assert download.status_code == 200
    assert download.data[:2] == b"PK"


def test_tool_task_actions_follow_state_machine(client, auth_headers):
    cancelled = client.post('/api/v2/operations/tool-tasks/TL-20261110-018/cancel', headers=auth_headers, json={})
    assert cancelled.status_code == 200 and cancelled.get_json()['data']['task']['status'] == 'cancelled'
    retried = client.post('/api/v2/operations/tool-tasks/TL-20261109-031/retry', headers=auth_headers, json={})
    assert retried.status_code == 200 and retried.get_json()['data']['task']['progress'] == 0
    invalid = client.post('/api/v2/operations/tool-tasks/TL-20261110-016/retry', headers=auth_headers, json={})
    assert invalid.status_code == 409


def test_unknown_operation_action_is_rejected(client, auth_headers):
    response = client.post('/api/v2/operations/tool-tasks/TL-20261110-018/delete', headers=auth_headers, json={})
    assert response.status_code == 422
