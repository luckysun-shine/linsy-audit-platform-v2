def _workspace(client, headers):
    return client.get('/api/v2/risk-governance/workspace', headers=headers)


def _config(client, headers, subject='partner'):
    return _workspace(client, headers).get_json()['data']['configs'][subject]


def test_workspace_contains_complete_sprint8_contract(client, auth_headers):
    response = _workspace(client, auth_headers)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['source'] == 'migration-preview'
    assert data['migrationPending'] is True and data['persisted'] is False
    assert len(data['taxonomy']) == 8
    assert set(data['configs']) == {'partner', 'employee', 'position'}
    assert data['assessmentTasks'] and data['coverage']['departmentCards']


def test_taxonomy_create_and_duplicate_validation(client, auth_headers):
    payload = {'level1': '经营管理风险', 'level2': '合同管理', 'level3': '合同倒签',
               'remark': '识别合同签订时间异常', 'example': '', 'modifyDescription': '新增分类'}
    created = client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json=payload)
    assert created.status_code == 200
    assert created.get_json()['data']['record']['version'] == 1
    duplicate = client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json={
        'level1': '廉洁风险', 'level2': '利益冲突', 'level3': '员工与供应商存在未申报关联关系',
        'modifyDescription': '重复测试'})
    assert duplicate.status_code == 409


def test_referenced_taxonomy_can_disable_but_cannot_delete(client, auth_headers):
    deleted = client.post('/api/v2/risk-governance/taxonomy/1/disable', headers=auth_headers,
                          json={'reason': '清理分类', 'action': 'delete'})
    assert deleted.status_code == 409
    disabled = client.post('/api/v2/risk-governance/taxonomy/1/disable', headers=auth_headers,
                           json={'reason': '合并到新口径', 'action': 'disable'})
    assert disabled.status_code == 200
    data = disabled.get_json()['data']
    assert data['persisted'] is False and data['record']['status'] == 'disabled'


def test_taxonomy_rollback_generates_new_preview_version(client, auth_headers):
    response = client.post('/api/v2/risk-governance/taxonomy/1/rollback', headers=auth_headers,
                           json={'targetVersion': 2})
    assert response.status_code == 200
    record = response.get_json()['data']['record']
    assert record['version'] == 4 and '回滚至 V2' in record['modifyDescription']


def test_config_validates_weights_thresholds_and_indicators(client, auth_headers):
    config = _config(client, auth_headers)
    ok = client.post('/api/v2/risk-governance/configs/partner/validate', headers=auth_headers, json=config)
    assert ok.status_code == 200 and ok.get_json()['data']['valid'] is True
    bad_weights = {**config, 'weights': {'基础信息': 20, '交易行为': 20}}
    assert client.post('/api/v2/risk-governance/configs/partner/validate', headers=auth_headers, json=bad_weights).status_code == 422
    bad_thresholds = {**config, 'thresholds': {'medium': 80, 'high': 60}}
    assert client.post('/api/v2/risk-governance/configs/partner/validate', headers=auth_headers, json=bad_thresholds).status_code == 422


def test_config_simulation_returns_distribution_without_persistence(client, auth_headers):
    config = _config(client, auth_headers, 'employee')
    config['samples'] = [{'code': 'A', 'score': 90}, {'code': 'B', 'score': 55}, {'code': 'C', 'score': 10}]
    response = client.post('/api/v2/risk-governance/configs/employee/simulate', headers=auth_headers, json=config)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is False
    assert data['distribution'] == {'high': 1, 'medium': 1, 'low': 1}


def test_config_publish_requires_note_and_remains_preview(client, auth_headers):
    config = _config(client, auth_headers)
    missing = client.post('/api/v2/risk-governance/configs/partner/publish', headers=auth_headers, json=config)
    assert missing.status_code == 422
    response = client.post('/api/v2/risk-governance/configs/partner/publish', headers=auth_headers,
                           json={**config, 'versionCode': 'PARTNER-3.2', 'publishNote': '完成试算校验'})
    assert response.status_code == 200
    assert response.get_json()['data']['persisted'] is False


def test_assessment_supports_full_incremental_and_rejects_invalid_mode(client, auth_headers):
    for mode in ('full', 'incremental'):
        response = client.post('/api/v2/risk-governance/assessments/schedule', headers=auth_headers,
                               json={'mode': mode, 'scheduledAt': '2026-11-11T02:00:00+08:00'})
        assert response.status_code == 200
        assert response.get_json()['data']['record']['mode'] == mode
    invalid = client.post('/api/v2/risk-governance/assessments/schedule', headers=auth_headers,
                          json={'mode': 'partial', 'scheduledAt': '2026-11-11T02:00:00+08:00'})
    assert invalid.status_code == 422


def test_assessment_retry_only_accepts_failed_task(client, auth_headers):
    retried = client.post('/api/v2/risk-governance/assessments/RISK-TASK-2026110901/retry', headers=auth_headers)
    assert retried.status_code == 200
    record = retried.get_json()['data']['record']
    assert record['mode'] == 'retry_failed' and record['total'] == 17
    completed = client.post('/api/v2/risk-governance/assessments/RISK-TASK-2026111001/retry', headers=auth_headers)
    assert completed.status_code == 409


def test_coverage_exposes_formula_cards_and_snapshot(client, auth_headers):
    response = client.get('/api/v2/risk-governance/coverage', headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['scope'] == 'all' and data['summary']['caseCount'] == 5
    assert data['formula']['riskCoverage'] and data['departmentCards'] and data['riskStructure']
    snapshot = client.post('/api/v2/risk-governance/coverage/snapshots', headers=auth_headers,
                           json={'period': '2026-06~2026-11', 'formulaVersion': 'COV-2.1'})
    assert snapshot.status_code == 200
    assert snapshot.get_json()['data']['persisted'] is False


def test_coverage_drilldown_validates_dimension(client, auth_headers):
    result = client.get('/api/v2/risk-governance/coverage/drilldown?dimension=risk&value=廉洁风险', headers=auth_headers)
    assert result.status_code == 200
    assert result.get_json()['data']['count'] == 1
    invalid = client.get('/api/v2/risk-governance/coverage/drilldown?dimension=unknown&value=x', headers=auth_headers)
    assert invalid.status_code == 422
