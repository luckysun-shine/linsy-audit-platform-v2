from flask import Blueprint, request, send_file

from app.common.errors import AppError
from app.common.response import success
from app.common.security import current_user, permission_required
from app.services.intelligence_knowledge import IntelligenceKnowledgeService

intelligence_knowledge_bp=Blueprint('intelligence_knowledge',__name__)

def payload():
    data=request.get_json(silent=True) or {}
    if not isinstance(data,dict): raise AppError('VALIDATION_ERROR','请求内容必须是 JSON 对象',422)
    return data

@intelligence_knowledge_bp.get('/profiles/<subject>')
@permission_required('supervision:profile:read')
def profiles(subject): return success(IntelligenceKnowledgeService(current_user()).profile_workspace(subject))

@intelligence_knowledge_bp.get('/profiles/<subject>/<profile_id>')
@permission_required('supervision:profile:read')
def profile_detail(subject,profile_id): return success(IntelligenceKnowledgeService(current_user()).profile_detail(subject,profile_id))

@intelligence_knowledge_bp.post('/partners/<partner_id>/watch')
@permission_required('supervision:profile:write')
def partner_watch(partner_id): return success(IntelligenceKnowledgeService(current_user()).update_watch(partner_id,payload()),'关注状态校验通过')

@intelligence_knowledge_bp.get('/partners/reverse-person')
@permission_required('supervision:profile:read')
def reverse_person(): return success(IntelligenceKnowledgeService(current_user()).reverse_person(str(request.args.get('keyword') or '')))

@intelligence_knowledge_bp.post('/partners/<partner_id>/evaluate')
@permission_required('supervision:profile:execute')
def evaluate(partner_id): return success(IntelligenceKnowledgeService(current_user()).evaluate_partner(partner_id,payload()),'评估预览完成')

@intelligence_knowledge_bp.get('/knowledge/<library>')
@permission_required('knowledge:document:read')
def knowledge(library):
    filters = {key: str(request.args.get(key) or '') for key in ('categoryL1', 'categoryL2', 'departmentL1', 'secretLevel', 'docType')}
    return success(IntelligenceKnowledgeService(current_user()).knowledge_workspace(library, str(request.args.get('query') or ''), str(request.args.get('status') or ''), filters))

@intelligence_knowledge_bp.get('/knowledge/policies/<document_id>/file')
@permission_required('knowledge:document:read')
def policy_file(document_id):
    path, filename = IntelligenceKnowledgeService(current_user()).policy_file(document_id)
    return send_file(path, mimetype='application/pdf', as_attachment=False, download_name=filename, max_age=0)

@intelligence_knowledge_bp.post('/knowledge/<library>/documents/validate')
@permission_required('knowledge:document:write')
def validate_document(library): return success(IntelligenceKnowledgeService(current_user()).validate_document(library,payload()),'文档草稿校验通过')

@intelligence_knowledge_bp.post('/knowledge/documents/<document_id>/transition')
@permission_required('knowledge:document:publish')
def transition_document(document_id): return success(IntelligenceKnowledgeService(current_user()).transition_document(document_id,payload()),'文档状态流转校验通过')
