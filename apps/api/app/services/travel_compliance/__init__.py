"""全员差旅监管台账与合规看板。"""

from app.services.travel_compliance.analysis import TravelComplianceAnalysisService
from app.services.travel_compliance.report import TravelComplianceReport

__all__ = ["TravelComplianceReport", "TravelComplianceAnalysisService"]
