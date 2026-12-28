import pytest


def test_api_security_headers_are_present(client):
    response = client.get('/api/v2/health/live')
    assert response.status_code == 200
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['X-Frame-Options'] == 'DENY'
    assert response.headers['Cache-Control'] == 'no-store'
    assert "default-src 'none'" in response.headers['Content-Security-Policy']


def test_release_workspace_exposes_no_go_gates_and_role_matrix(client, auth_headers):
    response = client.get('/api/v2/release/readiness', headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is True and data['decision'] == 'NO_GO'
    assert data['summary']['blocked'] == 0 and data['summary']['pending'] == 2
    assert data['summary']['passed'] == 4 and len(data['roleMatrix']) == 6
    assert data['targets']['rtoMinutes'] == 60
    assert data['casePolicy'] == 'oa_archive_readonly'


def test_migration_rehearsal_passes_only_zero_variance(client, auth_headers):
    payload = {'batch': 'D3-01', 'source': {'records': 10, 'amountCents': 5000, 'attachments': 3, 'relations': 8}, 'target': {'records': 10, 'amountCents': 5000, 'attachments': 3, 'relations': 8}}
    passed = client.post('/api/v2/release/migration-rehearsal', headers=auth_headers, json=payload)
    assert passed.status_code == 200 and passed.get_json()['data']['status'] == 'passed'
    payload['target']['amountCents'] = 4900
    failed = client.post('/api/v2/release/migration-rehearsal', headers=auth_headers, json=payload)
    assert failed.status_code == 200
    assert failed.get_json()['data']['status'] == 'failed' and failed.get_json()['data']['blockers']


def test_migration_rehearsal_rejects_invalid_counts(client, auth_headers):
    invalid = client.post('/api/v2/release/migration-rehearsal', headers=auth_headers, json={'source': {}, 'target': {}})
    assert invalid.status_code == 422


def test_rollback_rehearsal_is_dry_run_only(client, auth_headers):
    missing = client.post('/api/v2/release/rollback-rehearsal', headers=auth_headers, json={'dryRun': True})
    assert missing.status_code == 422
    unsafe = client.post('/api/v2/release/rollback-rehearsal', headers=auth_headers, json={'snapshotId': 'SNAP-01', 'dryRun': False})
    assert unsafe.status_code == 409 and unsafe.get_json()['code'] == 'SAFETY_GUARD'
    valid = client.post('/api/v2/release/rollback-rehearsal', headers=auth_headers, json={'snapshotId': 'SNAP-01', 'dryRun': True})
    assert valid.status_code == 200 and valid.get_json()['data']['status'] == 'validated'


def test_release_gate_requires_every_check_to_pass(client, auth_headers):
    no_go = client.post('/api/v2/release/gate-evaluation', headers=auth_headers, json={})
    assert no_go.status_code == 200 and no_go.get_json()['data']['decision'] == 'NO_GO'
    checks = {code: 'passed' for code in ('automated-tests', 'security-baseline', 'bundle-budget', 'database-migration', 'business-uat', 'production-window')}
    go = client.post('/api/v2/release/gate-evaluation', headers=auth_headers, json={'checks': checks})
    assert go.status_code == 200 and go.get_json()['data']['decision'] == 'GO'
    invalid = client.post('/api/v2/release/gate-evaluation', headers=auth_headers, json={'checks': {'business-uat': 'maybe'}})
    assert invalid.status_code == 422


def test_release_endpoint_rejects_user_without_permission(client, app):
    from app.extensions import db
    from app.models import SysRole, SysUser
    with app.app_context():
        role = SysRole(code='limited', name='受限用户', permissions=[])
        user = SysUser(username='limited', name='受限用户', password_hash='', status='active', roles=[role])
        user.set_password('Limited123!')
        db.session.add(user)
        db.session.commit()
    token = client.post('/api/v2/auth/login', json={'username': 'limited', 'password': 'Limited123!'}).get_json()['data']['accessToken']
    response = client.get('/api/v2/release/readiness', headers={'Authorization': f'Bearer {token}'})
    assert response.status_code == 403 and response.get_json()['code'] == 'PERMISSION_DENIED'


def test_production_rejects_insecure_cookie_and_wildcard_cors():
    from app import create_app
    base = {'ENV_NAME': 'production', 'SECRET_KEY': 's' * 40, 'JWT_SECRET_KEY': 'j' * 40, 'PARAMETER_ENCRYPTION_KEY': 'p' * 40}
    with pytest.raises(RuntimeError, match='JWT_COOKIE_SECURE'):
        create_app({**base, 'JWT_COOKIE_SECURE': False, 'CORS_ORIGINS': ['https://audit.example.com']})
    with pytest.raises(RuntimeError, match='CORS_ORIGINS'):
        create_app({**base, 'JWT_COOKIE_SECURE': True, 'CORS_ORIGINS': ['*']})
