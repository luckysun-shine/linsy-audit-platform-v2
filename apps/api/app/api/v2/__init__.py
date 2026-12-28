from flask import Blueprint

from app.api.v2.health import health_bp
from app.api.v2.attachments import attachments_bp
from app.api.v2.auth import auth_bp
from app.api.v2.system import system_bp
from app.api.v2.tasks import tasks_bp
from app.api.v2.weekly_reports import weekly_reports_bp
from app.api.v2.position_risk import position_risk_bp
from app.api.v2.imports import imports_bp
from app.api.v2.management import management_bp
from app.api.v2.model_projects import model_projects_bp
from app.api.v2.data_requirements import data_requirements_bp
from app.api.v2.audit import audit_bp
from app.api.v2.supervision import supervision_bp
from app.api.v2.risk_governance import risk_governance_bp
from app.api.v2.intelligence_knowledge import intelligence_knowledge_bp
from app.api.v2.report_tool_operations import report_tool_operations_bp
from app.api.v2.release import release_bp
from app.api.v2.travel_compliance import travel_compliance_bp
from app.api.v2.inbox import inbox_bp
from app.api.v2.graph import graph_bp
from app.api.v2.position_skills import position_skills_bp
from app.api.v2.presence import presence_bp


api_v2 = Blueprint("api_v2", __name__)
api_v2.register_blueprint(health_bp, url_prefix="/health")
api_v2.register_blueprint(auth_bp, url_prefix="/auth")
api_v2.register_blueprint(system_bp, url_prefix="/system")
api_v2.register_blueprint(attachments_bp, url_prefix="/attachments")
api_v2.register_blueprint(tasks_bp, url_prefix="/tasks")
api_v2.register_blueprint(weekly_reports_bp, url_prefix="/weekly-reports")
api_v2.register_blueprint(position_risk_bp, url_prefix="/risk/position")
api_v2.register_blueprint(imports_bp, url_prefix="/imports")
api_v2.register_blueprint(management_bp, url_prefix="/management")
api_v2.register_blueprint(model_projects_bp, url_prefix="/model-projects")
api_v2.register_blueprint(data_requirements_bp, url_prefix="/data-requirements")
api_v2.register_blueprint(audit_bp, url_prefix="/audit")
api_v2.register_blueprint(supervision_bp, url_prefix="/supervision")
api_v2.register_blueprint(risk_governance_bp, url_prefix="/risk-governance")
api_v2.register_blueprint(intelligence_knowledge_bp, url_prefix="/intelligence")
api_v2.register_blueprint(report_tool_operations_bp, url_prefix="/operations")
api_v2.register_blueprint(travel_compliance_bp, url_prefix="/reports/travel-compliance")
api_v2.register_blueprint(release_bp, url_prefix="/release")
api_v2.register_blueprint(inbox_bp, url_prefix="/inbox")
api_v2.register_blueprint(graph_bp, url_prefix="/graph")
api_v2.register_blueprint(position_skills_bp, url_prefix="/position-skills")
api_v2.register_blueprint(presence_bp, url_prefix="/presence")
