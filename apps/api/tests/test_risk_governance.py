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
    assert data['taxonomyPersisted'] is True and data['taxonomy'] == []
    assert set(data['configs']) == {'partner', 'employee', 'position'}
    assert data['assessmentTasks'] and data['coverage']['departmentCards']


def test_taxonomy_create_update_history_and_duplicate(client, auth_headers):
    payload = {'level1': '经营管理风险', 'level2': '合同管理', 'level3': '合同倒签',
               'remark': '识别合同签订时间异常', 'example': '先履行后补签', 'modifyDescription': '新增分类'}
    created = client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json=payload)
    assert created.status_code == 200
    record = created.get_json()['data']['record']
    assert created.get_json()['data']['persisted'] is True and record['version'] == 1
    history = client.get(f"/api/v2/risk-governance/taxonomy/{record['id']}/history", headers=auth_headers)
    assert history.status_code == 200 and history.get_json()['data']['items'] == []
    updated = client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json={
        **payload, 'id': record['id'], 'level3': '合同倒签未审批', 'modifyDescription': '补充审批口径'})
    assert updated.status_code == 200
    assert updated.get_json()['data']['record']['version'] == 2
    archived = client.get(f"/api/v2/risk-governance/taxonomy/{record['id']}/history", headers=auth_headers)
    assert archived.get_json()['data']['items'][0]['version'] == 1
    assert archived.get_json()['data']['items'][0]['level3'] == '合同倒签'
    duplicate = client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json={
        **payload, 'level3': '合同倒签未审批', 'modifyDescription': '重复测试'})
    assert duplicate.status_code == 409


def test_referenced_taxonomy_can_disable_but_cannot_delete(client, auth_headers, app):
    created = client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json={
        'level1': '廉洁风险', 'level2': '利益冲突', 'level3': '员工与供应商存在未申报关联关系', 'modifyDescription': '新增分类',
    })
    record = created.get_json()['data']['record']
    from app.extensions import db
    from app.models import AuditIssue, AuditProject, SysUser
    with app.app_context():
        user = db.session.scalar(db.select(SysUser).where(SysUser.username == 'admin'))
        project = AuditProject(code='P-RISK', name='风险引用项目', raw_json={}, created_by=user.id)
        db.session.add(project)
        db.session.flush()
        db.session.add(AuditIssue(
            code='I-RISK', project_id=project.id, project_code=project.code, summary='引用风险类型',
            risk_l1=record['level1'], risk_l2=record['level2'], risk_l3=record['level3'],
            raw_json={}, created_by=user.id,
        ))
        db.session.commit()
    deleted = client.post(f"/api/v2/risk-governance/taxonomy/{record['id']}/disable", headers=auth_headers,
                          json={'reason': '清理分类', 'action': 'delete'})
    assert deleted.status_code == 409
    disabled = client.post(f"/api/v2/risk-governance/taxonomy/{record['id']}/disable", headers=auth_headers,
                           json={'reason': '合并到新口径', 'action': 'disable'})
    assert disabled.status_code == 200
    data = disabled.get_json()['data']
    assert data['persisted'] is True and data['record']['status'] == 'disabled'
    listed = _workspace(client, auth_headers).get_json()['data']['taxonomy']
    assert next(item for item in listed if item['id'] == record['id'])['status'] == 'disabled'


def test_taxonomy_rollback_generates_new_version(client, auth_headers):
    created = client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json={
        'level1': '财务合规风险', 'level2': '费用真实性', 'level3': '虚构报销', 'remark': '初版口径', 'modifyDescription': '创建',
    }).get_json()['data']['record']
    client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json={
        'id': created['id'], 'level1': created['level1'], 'level2': created['level2'], 'level3': '虚构业务事项报销费用',
        'remark': '新口径', 'modifyDescription': '调整名称',
    })
    response = client.post(f"/api/v2/risk-governance/taxonomy/{created['id']}/rollback", headers=auth_headers,
                           json={'targetVersion': 1})
    assert response.status_code == 200
    record = response.get_json()['data']['record']
    assert record['version'] == 3 and record['level3'] == '虚构报销' and '回滚至 V1' in record['modifyDescription']


def test_taxonomy_excel_import_creates_and_versions_existing_rows(client, auth_headers):
    from io import BytesIO
    from openpyxl import Workbook

    client.post('/api/v2/risk-governance/taxonomy/validate', headers=auth_headers, json={
        'level1': '信息安全风险', 'level2': '数据安全', 'level3': '敏感数据外传', 'remark': '旧备注', 'modifyDescription': '创建',
    })
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(['一级风险', '二级风险', '三级风险', '备注', '例子'])
    sheet.append(['信息安全风险', '数据安全', '敏感数据外传', '新备注', '个人网盘'])
    sheet.append(['经营管理风险', '渠道管理', '业绩跨区转移', '新增', ''])
    sheet.append(['', '渠道管理', '缺一级', '', ''])
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    response = client.post(
        '/api/v2/risk-governance/taxonomy/import', headers=auth_headers,
        data={'file': (buffer, 'risk-types.xlsx')}, content_type='multipart/form-data',
    )
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is True and data['created'] == 1 and data['updated'] == 1 and data['failed'] == 1
    listed = _workspace(client, auth_headers).get_json()['data']['taxonomy']
    updated = next(item for item in listed if item['level3'] == '敏感数据外传')
    assert updated['version'] == 2 and updated['remark'] == '新备注'


def test_legacy_copy_keeps_ids_history_and_is_idempotent(app):
    from app.extensions import db
    from app.models import SysUser
    from app.services.risk_governance import RiskGovernanceService

    legacy_type = {
        'id': 41, 'level1_risk': '廉洁风险', 'level2_risk': '利益冲突', 'level3_risk': '未申报关联关系',
        'remark': '旧备注', 'example': '旧例子', 'modify_description': '初始化', 'adjuster': '旧系统',
        'version': 2, 'is_active': 1, 'created_at': None, 'updated_at': None,
    }
    legacy_history = {
        'id': 7, 'risk_type_id': 41, 'level1_risk': '廉洁风险', 'level2_risk': '利益冲突', 'level3_risk': '旧名称',
        'remark': '', 'example': '', 'modify_description': '初版', 'adjuster': '旧系统',
        'version': 1, 'change_type': 'update', 'created_at': None,
    }
    with app.app_context():
        user = db.session.scalar(db.select(SysUser).where(SysUser.username == 'admin'))
        service = RiskGovernanceService(user)
        first = service.copy_legacy([legacy_type], [legacy_history], refresh=False)
        second = service.copy_legacy([legacy_type], [legacy_history], refresh=False)
    assert first['inserted'] == 1 and first['historyInserted'] == 1
    assert second['skipped'] == 1 and second['historySkipped'] == 1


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
    assert data['persisted'] is False
    assert data['snapshotPersisted'] is True
    assert data['formula']['riskCoverage'] and data['departmentCards'] and data['riskStructure']
    snapshot = client.post('/api/v2/risk-governance/coverage/snapshots', headers=auth_headers,
                           json={'period': '2026-06~2026-11', 'formulaVersion': 'COV-2.1'})
    assert snapshot.status_code == 200
    body = snapshot.get_json()['data']
    assert body['persisted'] is True and body['snapshotPersisted'] is True
    assert body['snapshot']['code'].startswith('COVERAGE-')
    assert body['summary']['caseCount'] == 5

    listed = client.get('/api/v2/risk-governance/coverage/snapshots?limit=5', headers=auth_headers)
    assert listed.status_code == 200
    listed_body = listed.get_json()['data']
    assert listed_body['persisted'] is True and listed_body['count'] >= 1
    assert listed_body['items'][0]['code'] == body['snapshot']['code']

    again = client.get('/api/v2/risk-governance/coverage', headers=auth_headers).get_json()['data']
    assert again['latestSnapshot']['code'] == body['snapshot']['code']
    assert again['snapshot']['lastSavedCode'] == body['snapshot']['code']


def test_coverage_drilldown_validates_dimension(client, auth_headers):
    result = client.get('/api/v2/risk-governance/coverage/drilldown?dimension=risk&value=廉洁风险', headers=auth_headers)
    assert result.status_code == 200
    assert result.get_json()['data']['count'] == 1
    invalid = client.get('/api/v2/risk-governance/coverage/drilldown?dimension=unknown&value=x', headers=auth_headers)
    assert invalid.status_code == 422


def test_coverage_aggregates_from_audit_and_supervision_ledgers(app, client, auth_headers):
    from datetime import date

    from app.extensions import db
    from app.models import (
        AuditIssue, AuditProject, AuditRectification, RiskType, SupervisionCase, SupervisionCaseRisk, SysUser,
    )

    with app.app_context():
        actor = db.session.scalar(db.select(SysUser).where(SysUser.username == 'admin'))
        db.session.add(RiskType(
            level1_risk='廉洁风险', level2_risk='利益冲突', level3_risk='员工与供应商存在未申报关联关系',
            remark='', example='', modify_description='覆盖率测试', adjuster='测试管理员',
            version=1, is_active=True,
        ))
        db.session.add(RiskType(
            level1_risk='经营管理风险', level2_risk='采购管理', level3_risk='采购询比价过程不充分',
            remark='', example='', modify_description='覆盖率测试', adjuster='测试管理员',
            version=1, is_active=True,
        ))
        project = AuditProject(
            code='SJ2026-COV', name='覆盖率审计项目', status='进行中', owner='测试管理员',
            raw_json={}, created_by=actor.id,
        )
        db.session.add(project)
        db.session.flush()
        db.session.add(AuditIssue(
            code='SJ2026-COV01', project_id=project.id, project_code=project.code, project_name=project.name,
            auditor='测试管理员', risk_l1='经营管理风险', risk_l2='采购管理', risk_l3='采购询比价过程不充分',
            department_l1='采购中心', summary='询比价不充分', detail='仅有单一报价', risk_level='H',
            found_at=date(2026, 10, 12), raw_json={'status': 'rectifying'}, created_by=actor.id,
        ))
        db.session.add(AuditRectification(
            code='SJ2026-COVZG01', project_id=project.id, project_code=project.code, project_name=project.name,
            title='完善采购比价审批', owner='采购中心', auditor='测试管理员', due_date=date(2026, 11, 20),
            status='整改跟进', department_l1='采购中心', rectification_type='流程优化',
            issue_codes_json=['SJ2026-COV01'], raw_json={}, created_by=actor.id,
        ))
        case = SupervisionCase(
            code='JC2026COV1', name='覆盖率监察案件', source='OA', case_type='员工违规',
            investigation_line='采购线', lead='何静', accepted_at=date(2026, 11, 1),
            description='关联关系未申报', department='采购中心', status='调查中',
            objects_json=[], risks_json=[], penalties_json=[], documents_json=[], activities_json=[],
            raw_header_json={'classification': 'internal'}, created_by=actor.id,
        )
        db.session.add(case)
        db.session.flush()
        db.session.add(SupervisionCaseRisk(
            code='FX2026-COV01', case_id=case.id, case_code=case.code, risk_type='员工与供应商存在未申报关联关系',
            urgent=True, description='关联关系未申报', action='补齐申报并回避', department='采购中心',
            due_date=date(2026, 11, 30), status='进行中', progress_json=[], created_by=actor.id,
        ))
        db.session.commit()

    response = client.get('/api/v2/risk-governance/coverage', headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['persisted'] is True
    assert data['source'] == 'database'
    assert data['summary']['caseCount'] == 2
    assert data['summary']['rectificationCount'] >= 2
    assert data['summary']['riskTotal'] == 2
    assert data['summary']['coveredRisks'] == 2
    assert data['summary']['riskCoverage'] == 100
    assert {item['source'] for item in data['cases']} == {'审计项目', '监察案件'}
    drill = client.get(
        '/api/v2/risk-governance/coverage/drilldown?dimension=department&value=采购中心',
        headers=auth_headers,
    )
    assert drill.status_code == 200
    assert drill.get_json()['data']['persisted'] is True
    assert drill.get_json()['data']['count'] == 2
