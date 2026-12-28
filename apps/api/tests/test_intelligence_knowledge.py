import json

import pytest

from app.services import policy_catalog


@pytest.fixture()
def sample_policies(monkeypatch, tmp_path):
    rows = [
        {'id': f'demo-policy-{index}', 'library': 'policies', 'code': f'DEMO-00{index}', 'title': title,
         'category': '示例分类', 'categoryL1': '示例分类', 'categoryL2': '子类', 'status': 'published',
         'tags': ['示例'], 'owner': '示例部门', 'summary': '示例制度', 'version': 'V1'}
        for index, title in enumerate(['示例冲突管理制度', '示例采购办法'], start=1)
    ]
    catalog = tmp_path / 'policy_catalog.json'
    catalog.write_text(json.dumps({'source': {'total': len(rows)}, 'items': rows}, ensure_ascii=False), encoding='utf-8')
    files = tmp_path / 'files'
    files.mkdir()
    (files / '示例冲突管理制度.pdf').write_bytes(b'%PDF-1.4 demo')
    monkeypatch.setattr(policy_catalog, 'CATALOG_PATH', catalog)
    monkeypatch.setenv('POLICY_FILE_ROOT', str(files))
    policy_catalog.load_policy_catalog.cache_clear()
    policy_catalog.policy_file_index.cache_clear()
    yield
    policy_catalog.load_policy_catalog.cache_clear()
    policy_catalog.policy_file_index.cache_clear()


def test_employee_profile_workspace_has_aggregation_and_sources(client, auth_headers):
    response=client.get('/api/v2/intelligence/profiles/employees',headers=auth_headers)
    assert response.status_code==200
    data=response.get_json()['data']
    assert data['persisted'] is False and data['migrationPending'] is True
    assert data['items'][0]['radar'] and data['items'][0]['signals'][0]['source']
    assert data['summary']['total']==2486


def test_partner_profile_uses_master_id_and_history(client, auth_headers):
    response=client.get('/api/v2/intelligence/profiles/partners',headers=auth_headers)
    assert response.status_code==200
    item=response.get_json()['data']['items'][0]
    assert item['masterId']=='MDM-S-000128'
    assert item['assessmentHistory'] and item['relations']


def test_profile_detail_contains_attachments_and_audit_trail(client, auth_headers):
    response=client.get('/api/v2/intelligence/profiles/employees/EP-001',headers=auth_headers)
    assert response.status_code==200
    data=response.get_json()['data']
    assert data['attachments'][0]['classification']=='internal'
    assert data['record']['source']


def test_partner_watch_and_blacklist_rules(client, auth_headers):
    watched=client.post('/api/v2/intelligence/partners/BP-003/watch',headers=auth_headers,json={'action':'watch'})
    assert watched.status_code==200 and watched.get_json()['data']['record']['watchlisted'] is True
    missing_reason=client.post('/api/v2/intelligence/partners/BP-003/watch',headers=auth_headers,json={'action':'blacklist'})
    assert missing_reason.status_code==422
    blacklisted=client.post('/api/v2/intelligence/partners/BP-003/watch',headers=auth_headers,json={'action':'blacklist','reason':'重大履约违规'})
    assert blacklisted.status_code==200 and blacklisted.get_json()['data']['record']['blacklisted'] is True


def test_reverse_person_requires_keyword_and_returns_graph(client, auth_headers):
    invalid=client.get('/api/v2/intelligence/partners/reverse-person?keyword=周',headers=auth_headers)
    assert invalid.status_code==422
    response=client.get('/api/v2/intelligence/partners/reverse-person?keyword=周某',headers=auth_headers)
    assert response.status_code==200
    data=response.get_json()['data']
    assert data['count']==3 and len(data['edges'])==2


def test_partner_assessment_preview_has_history_result(client, auth_headers):
    response=client.post('/api/v2/intelligence/partners/BP-001/evaluate',headers=auth_headers,json={'mode':'incremental'})
    assert response.status_code==200
    data=response.get_json()['data']
    assert data['persisted'] is False and data['result']['score']==91
    invalid=client.post('/api/v2/intelligence/partners/BP-001/evaluate',headers=auth_headers,json={'mode':'partial'})
    assert invalid.status_code==422


def test_five_knowledge_libraries_are_available(client, auth_headers, sample_policies):
    libraries=['policies','business-standards','work-templates','position-risks','position-skills']
    for library in libraries:
        response=client.get(f'/api/v2/intelligence/knowledge/{library}',headers=auth_headers)
        assert response.status_code==200
        data=response.get_json()['data']
        assert data['persisted'] is False and data['items'][0]['library']==library
        if library=='policies':
            assert data['summary']['total']==2
            assert data['catalog']['total']==2
            assert data['items'][0]['code']=='DEMO-001'
            assert data['items'][0]['title']=='示例冲突管理制度'
            assert data['items'][0]['hasFile'] is True
            assert data['summary']['files']==1
            assert data['catalog']['fileCount']==1


def test_knowledge_fulltext_and_status_filters(client, auth_headers, sample_policies):
    query=client.get('/api/v2/intelligence/knowledge/policies?query=冲突',headers=auth_headers)
    data=query.get_json()['data']
    assert query.status_code==200 and data['summary']['total']==1
    assert any('冲突' in item['title'] or '冲突' in item['category'] for item in data['items'])
    empty=client.get('/api/v2/intelligence/knowledge/policies?status=draft',headers=auth_headers)
    assert empty.status_code==200 and empty.get_json()['data']['items']==[]
    pdf=client.get('/api/v2/intelligence/knowledge/policies/demo-policy-1/file',headers=auth_headers)
    assert pdf.status_code==200 and pdf.mimetype=='application/pdf' and pdf.data[:4]==b'%PDF'
    missing=client.get('/api/v2/intelligence/knowledge/policies/missing-policy/file',headers=auth_headers)
    assert missing.status_code==404


def test_missing_policy_catalog_returns_empty_library(client, auth_headers, monkeypatch, tmp_path):
    from app.services import policy_catalog
    monkeypatch.setattr(policy_catalog, 'CATALOG_PATH', tmp_path / 'absent.json')
    policy_catalog.load_policy_catalog.cache_clear()
    try:
        response=client.get('/api/v2/intelligence/knowledge/policies',headers=auth_headers)
        assert response.status_code==200 and response.get_json()['data']['items']==[]
    finally:
        policy_catalog.load_policy_catalog.cache_clear()


def test_document_draft_validation(client, auth_headers):
    invalid=client.post('/api/v2/intelligence/knowledge/policies/documents/validate',headers=auth_headers,json={'title':'新制度'})
    assert invalid.status_code==422
    response=client.post('/api/v2/intelligence/knowledge/policies/documents/validate',headers=auth_headers,json={'title':'新制度','category':'廉洁合规','owner':'审计监察部','visibility':'全员','version':'V1.0','tags':['全员']})
    assert response.status_code==200
    assert response.get_json()['data']['record']['status']=='draft'


def test_document_workflow_validates_state_and_note(client, auth_headers):
    submitted=client.post('/api/v2/intelligence/knowledge/documents/DOC-005/transition',headers=auth_headers,json={'action':'submit','currentStatus':'draft'})
    assert submitted.status_code==200 and submitted.get_json()['data']['record']['status']=='review'
    missing_note=client.post('/api/v2/intelligence/knowledge/documents/DOC-002/transition',headers=auth_headers,json={'action':'publish','currentStatus':'review'})
    assert missing_note.status_code==422
    published=client.post('/api/v2/intelligence/knowledge/documents/DOC-002/transition',headers=auth_headers,json={'action':'publish','currentStatus':'review','note':'业务负责人审核通过'})
    assert published.status_code==200 and published.get_json()['data']['record']['status']=='published'
    invalid=client.post('/api/v2/intelligence/knowledge/documents/aefc03afb2ef40bcb9f3b81e2fa393f3/transition',headers=auth_headers,json={'action':'submit','currentStatus':'published'})
    assert invalid.status_code==409
