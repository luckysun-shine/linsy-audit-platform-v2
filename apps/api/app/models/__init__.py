"""Application models exported here so Alembic can discover all tables."""

from app.models.system import (
    BizAttachment, BizOperationLog, PositionRiskDimension, PositionRiskRule, PositionRiskVersion,
    SysAsyncTask, SysDataScope, SysDictionary,
    SysParameter, SysParameterRevision, SysPermission, SysRevokedToken, SysRole,
    SysUser, role_permissions, user_roles,
)
from app.models.imports import ImportBatch, ImportRow, PositionRiskSourceRecord
from app.models.management import (
    ManagementConsultation, ManagementMetric, ManagementMetricMonthValue, ManagementWorkDetail,
    ManagementMonthlyPlan, ManagementPlanProgress,
)
from app.models.weekly import WeeklyAnalysisRevision, WeeklyMailSetting, WeeklyReport, WeeklySyncBatch
from app.models.model_registry import (
    ModelDependencyStep, ModelProject, ModelProjectExecution, ModelProjectRevision, ModelProjectStep,
    ModelRunRecord, ModelSqlVersion,
)
from app.models.data_requirements import DataRequirement, DataRequirementDelivery, DataRequirementRevision
from app.models.audit_supervision import (
    AuditIssue, AuditProject, AuditRecovery, AuditRectification, AuditRectificationProgress,
    SupervisionCase, SupervisionCaseDocument, SupervisionCaseObject, SupervisionCasePenalty,
    SupervisionCaseRisk, SupervisionCaseTimeline, SupervisionClue, SupervisionVisit,
)
from app.models.risk_library import RiskCoverageSnapshot, RiskType, RiskTypeHistory
from app.models.operations import OpsOperationTask, OpsSubscription
from app.models.release_inbox import InboxReadState, ReleaseSignOff, ReleaseUatCase
from app.models.position_skills import PositionSkillApplication, PositionSkillRequirement

__all__ = [
    "BizAttachment", "BizOperationLog", "PositionRiskDimension", "PositionRiskRule", "PositionRiskVersion",
    "SysAsyncTask", "SysDataScope", "SysDictionary",
    "SysParameter", "SysParameterRevision", "SysPermission", "SysRevokedToken", "SysRole", "SysUser",
    "role_permissions", "user_roles", "ImportBatch", "ImportRow", "PositionRiskSourceRecord",
    "ManagementConsultation", "ManagementMetric", "ManagementMetricMonthValue", "ManagementWorkDetail",
    "ManagementMonthlyPlan", "ManagementPlanProgress",
    "WeeklyAnalysisRevision", "WeeklyMailSetting", "WeeklyReport", "WeeklySyncBatch",
    "ModelDependencyStep", "ModelProject", "ModelProjectExecution", "ModelProjectRevision", "ModelProjectStep",
    "ModelRunRecord", "ModelSqlVersion",
    "DataRequirement", "DataRequirementDelivery", "DataRequirementRevision",
    "AuditProject", "AuditIssue", "AuditRectification", "AuditRectificationProgress", "AuditRecovery",
    "SupervisionCase", "SupervisionCaseDocument", "SupervisionCaseObject", "SupervisionCasePenalty",
    "SupervisionCaseRisk", "SupervisionCaseTimeline", "SupervisionClue", "SupervisionVisit",
    "RiskType", "RiskTypeHistory", "RiskCoverageSnapshot",
    "OpsSubscription", "OpsOperationTask",
    "InboxReadState", "ReleaseUatCase", "ReleaseSignOff",
    "PositionSkillApplication", "PositionSkillRequirement",
]
