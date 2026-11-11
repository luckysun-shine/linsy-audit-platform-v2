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


def test_five_knowledge_libraries_are_available(client, auth_headers):
    libraries=['policies','business-standards','work-templates','position-risks','position-skills']
    for library in libraries:
        response=client.get(f'/api/v2/intelligence/knowledge/{library}',headers=auth_headers)
        assert response.status_code==200
        data=response.get_json()['data']
        assert data['persisted'] is False and data['items'][0]['library']==library


def test_knowledge_fulltext_and_status_filters(client, auth_headers):
    query=client.get('/api/v2/intelligence/knowledge/policies?query=利益冲突',headers=auth_headers)
    assert query.status_code==200 and query.get_json()['data']['summary']['total']==1
    empty=client.get('/api/v2/intelligence/knowledge/policies?status=draft',headers=auth_headers)
    assert empty.status_code==200 and empty.get_json()['data']['items']==[]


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
    invalid=client.post('/api/v2/intelligence/knowledge/documents/DOC-001/transition',headers=auth_headers,json={'action':'submit','currentStatus':'published'})
    assert invalid.status_code==409
