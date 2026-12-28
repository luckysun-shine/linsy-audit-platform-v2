def test_cutover_workspace_exposes_complete_release_controls(client, auth_headers):
    response = client.get('/api/v2/release/cutover', headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is True and data['decision'] == 'NO_GO'
    assert data['uat']['total'] == 10 and len(data['rollout']) == 4
    assert data['legacyEntries']['rollbackWindowHours'] == 24
    assert data['migration']['baseline'] == 'completed'
    assert data['casePolicy']['mode'] == 'oa_archive_readonly'
    assert data['uat']['cases'][3]['code'] == 'UAT-04'
    assert '只读' in data['uat']['cases'][3]['scenario']


def test_uat_result_requires_valid_status_and_evidence(client, auth_headers):
    missing = client.post('/api/v2/release/uat/UAT-02/result', headers=auth_headers, json={'status': 'passed'})
    assert missing.status_code == 422
    invalid = client.post('/api/v2/release/uat/UAT-02/result', headers=auth_headers, json={'status': 'done', 'evidence': 'x'})
    assert invalid.status_code == 422
    response = client.post('/api/v2/release/uat/UAT-02/result', headers=auth_headers, json={'status': 'passed', 'evidence': 'UAT-02-screen.png', 'tester': '业务负责人'})
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is True and data['case']['tester'] == '业务负责人'
    assert client.post('/api/v2/release/uat/UAT-99/result', headers=auth_headers, json={'status': 'passed', 'evidence': 'x'}).status_code == 404


def test_production_preflight_reports_pending_items(client, auth_headers):
    response = client.post('/api/v2/release/production-preflight', headers=auth_headers, json={'checks': {}})
    assert response.status_code == 200
    assert response.get_json()['data']['status'] == 'blocked'
    checks = {key: 'passed' for key in ('secrets', 'cookies', 'cors', 'database', 'storage', 'alerts')}
    passed = client.post('/api/v2/release/production-preflight', headers=auth_headers, json={'checks': checks})
    assert passed.get_json()['data']['status'] == 'passed'
    invalid = client.post('/api/v2/release/production-preflight', headers=auth_headers, json={'checks': {'database': 'maybe'}})
    assert invalid.status_code == 422


def test_initialization_is_preview_only_and_tracks_unmatched(client, auth_headers):
    payload = {'users': 128, 'roles': 8, 'organizations': 36, 'dataScopes': 164, 'unmatched': 4}
    response = client.post('/api/v2/release/initialization-preview', headers=auth_headers, json=payload)
    data = response.get_json()['data']
    assert response.status_code == 200 and data['writeOperations'] == 0
    assert data['status'] == 'needs_confirmation' and data['persisted'] is False
    payload['unmatched'] = 0
    assert client.post('/api/v2/release/initialization-preview', headers=auth_headers, json=payload).get_json()['data']['status'] == 'passed'


def test_initialization_rejects_invalid_counts(client, auth_headers):
    response = client.post('/api/v2/release/initialization-preview', headers=auth_headers, json={'users': -1, 'roles': 1, 'organizations': 1, 'dataScopes': 1})
    assert response.status_code == 422


def test_rollout_requires_strictly_increasing_traffic_to_full(client, auth_headers):
    valid = [{'stage': 'internal', 'traffic': 5}, {'stage': 'leaders', 'traffic': 20}, {'stage': 'business', 'traffic': 50}, {'stage': 'full', 'traffic': 100}]
    response = client.post('/api/v2/release/rollout-preview', headers=auth_headers, json={'stages': valid})
    assert response.status_code == 200 and response.get_json()['data']['status'] == 'validated'
    assert response.get_json()['data']['automaticRollback'] is False
    duplicate = client.post('/api/v2/release/rollout-preview', headers=auth_headers, json={'stages': [{'traffic': 20}, {'traffic': 20}, {'traffic': 100}]})
    assert duplicate.status_code == 422
    incomplete = client.post('/api/v2/release/rollout-preview', headers=auth_headers, json={'stages': [{'traffic': 5}, {'traffic': 50}]})
    assert incomplete.status_code == 422


def test_legacy_entry_switch_is_dry_run_only(client, auth_headers):
    unsafe = client.post('/api/v2/release/legacy-mode-preview', headers=auth_headers, json={'mode': 'readonly', 'dryRun': False})
    assert unsafe.status_code == 409
    invalid = client.post('/api/v2/release/legacy-mode-preview', headers=auth_headers, json={'mode': 'disabled', 'dryRun': True})
    assert invalid.status_code == 422
    response = client.post('/api/v2/release/legacy-mode-preview', headers=auth_headers, json={'mode': 'redirect', 'dryRun': True})
    data = response.get_json()['data']
    assert response.status_code == 200 and data['applied'] is False and data['rollbackWindowHours'] == 24


def test_joint_signoff_is_preview_only(client, auth_headers):
    missing = client.post('/api/v2/release/sign-offs/business', headers=auth_headers, json={'decision': 'approved'})
    assert missing.status_code == 422
    response = client.post('/api/v2/release/sign-offs/business', headers=auth_headers, json={'decision': 'approved', 'note': '业务验收通过'})
    assert response.status_code == 200 and response.get_json()['data']['signOff']['status'] == 'approved'
    assert response.get_json()['data']['persisted'] is True
    assert client.post('/api/v2/release/sign-offs/unknown', headers=auth_headers, json={'decision': 'approved', 'note': 'x'}).status_code == 404


def test_cutover_evaluation_remains_no_go_until_every_check_passes(client, auth_headers):
    keys = ('zeroBlockers', 'productionReady', 'migrationPassed', 'uatPassed', 'parallelRunPassed', 'allSigned')
    no_go = client.post('/api/v2/release/cutover-evaluation', headers=auth_headers, json={key: key != 'migrationPassed' for key in keys})
    assert no_go.status_code == 200 and no_go.get_json()['data']['decision'] == 'NO_GO'
    go = client.post('/api/v2/release/cutover-evaluation', headers=auth_headers, json={key: True for key in keys})
    data = go.get_json()['data']
    assert data['decision'] == 'GO' and data['productionMutationAuthorized'] is False
