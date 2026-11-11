def test_report_workspace_contains_batches_reconciliation_and_history(client, auth_headers):
    response = client.get('/api/v2/operations/reports', headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is False and data['migrationPending'] is True
    assert len(data['batches']) == 3 and data['catalog'][0]['reconciliation']['filters'] == 'passed'
    assert data['runs'][0]['retentionUntil'] and data['subscriptions']


def test_report_subscription_is_preview_only_and_validated(client, auth_headers):
    response = client.put('/api/v2/operations/reports/product-margin/subscription', headers=auth_headers, json={'enabled': True})
    assert response.status_code == 200 and response.get_json()['data']['persisted'] is False
    invalid = client.put('/api/v2/operations/reports/product-margin/subscription', headers=auth_headers, json={'enabled': 'yes'})
    assert invalid.status_code == 422
    missing = client.put('/api/v2/operations/reports/missing/subscription', headers=auth_headers, json={'enabled': True})
    assert missing.status_code == 404


def test_report_preview_returns_reconciliation_contract(client, auth_headers):
    response = client.post('/api/v2/operations/reports/purchase-bom-change/run', headers=auth_headers, json={'filters': {'month': '2026-10'}})
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['rowCount'] == 286 and data['reconciliation']['countVariance'] == 0
    invalid = client.post('/api/v2/operations/reports/purchase-bom-change/run', headers=auth_headers, json={'filters': []})
    assert invalid.status_code == 422


def test_async_report_export_has_retention_and_format_rules(client, auth_headers):
    response = client.post('/api/v2/operations/reports/employee-attendance/exports', headers=auth_headers, json={'format': 'xlsx', 'filters': {'month': '2026-10'}})
    assert response.status_code == 200
    task = response.get_json()['data']['task']
    assert task['status'] == 'queued' and task['retentionUntil'] and response.get_json()['data']['persisted'] is False
    invalid = client.post('/api/v2/operations/reports/employee-attendance/exports', headers=auth_headers, json={'format': 'exe'})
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
    assert data['persisted'] is False and len(data['catalog']) == 4
    assert data['catalog'][0]['quota']['remaining'] == 3720
    assert all(task['retentionUntil'] for task in data['tasks'])


def test_tool_subscription_validation(client, auth_headers):
    response = client.put('/api/v2/operations/tools/ip/subscription', headers=auth_headers, json={'enabled': False})
    assert response.status_code == 200 and response.get_json()['data']['enabled'] is False
    invalid = client.put('/api/v2/operations/tools/ip/subscription', headers=auth_headers, json={})
    assert invalid.status_code == 422


def test_tool_task_creation_enforces_quota(client, auth_headers):
    response = client.post('/api/v2/operations/tools/ps/tasks', headers=auth_headers, json={'total': 30})
    assert response.status_code == 200
    task = response.get_json()['data']['task']
    assert task['status'] == 'queued' and task['retentionUntil']
    exceeded = client.post('/api/v2/operations/tools/ps/tasks', headers=auth_headers, json={'total': 999})
    assert exceeded.status_code == 409 and exceeded.get_json()['code'] == 'QUOTA_EXCEEDED'
    invalid = client.post('/api/v2/operations/tools/ps/tasks', headers=auth_headers, json={'total': 0})
    assert invalid.status_code == 422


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
