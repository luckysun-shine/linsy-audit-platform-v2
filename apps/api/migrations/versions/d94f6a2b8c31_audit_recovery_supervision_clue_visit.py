"""Persist audit recoveries, supervision clues and visit records.

Revision ID: d94f6a2b8c31
Revises: c82a6d1f4e93
"""

from alembic import op
import sqlalchemy as sa


revision = "d94f6a2b8c31"
down_revision = "c82a6d1f4e93"
branch_labels = None
depends_on = None


def _timestamps():
    return (
        sa.Column("id", sa.String(36), primary_key=True, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
    )


def upgrade():
    op.create_table(
        "v2_audit_recovery",
        *_timestamps(),
        sa.Column("code", sa.String(64), nullable=False, comment="挽损成果编码"),
        sa.Column("project_id", sa.String(36), nullable=False, comment="审计项目ID"),
        sa.Column("project_code", sa.String(64), nullable=False, comment="审计项目编码"),
        sa.Column("project_name", sa.String(255), nullable=False, comment="审计项目名称"),
        sa.Column("period", sa.String(7), nullable=False, comment="成果所属月份，格式YYYY-MM"),
        sa.Column("recovery_type", sa.String(16), nullable=False, comment="成果类型：direct直接挽损、cost降本挽损"),
        sa.Column("amount", sa.Numeric(20, 2), nullable=False, comment="挽损或降本金额"),
        sa.Column("basis", sa.Text(), nullable=False, comment="确认依据"),
        sa.Column("confirmer", sa.String(255), nullable=False, comment="业务确认人"),
        sa.Column("auditor", sa.String(255), comment="审计复核人"),
        sa.Column("status", sa.String(32), nullable=False, comment="成果状态"),
        sa.Column("evidence_count", sa.Integer(), nullable=False, server_default="0", comment="证据附件数量"),
        sa.Column("confirmed_at", sa.Date(), comment="最终确认日期"),
        sa.Column("activity_json", sa.JSON(), nullable=False, comment="流转记录JSON"),
        sa.Column("created_by", sa.String(36), nullable=False, comment="创建人ID"),
        sa.ForeignKeyConstraint(["project_id"], ["v2_audit_project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("code", name="uq_v2_audit_recovery_code"),
        comment="审计挽损成果台账",
    )
    for name, columns in (
        ("ix_v2_audit_recovery_code", ["code"]), ("ix_v2_audit_recovery_project_id", ["project_id"]),
        ("ix_v2_audit_recovery_project_code", ["project_code"]), ("ix_v2_audit_recovery_period", ["period"]),
        ("ix_v2_audit_recovery_type", ["recovery_type"]), ("ix_v2_audit_recovery_status", ["status"]),
    ):
        op.create_index(name, "v2_audit_recovery", columns)

    op.create_table(
        "v2_supervision_clue",
        *_timestamps(),
        sa.Column("code", sa.String(64), nullable=False, comment="举报投诉线索编码"),
        sa.Column("title", sa.String(500), nullable=False, comment="线索标题"),
        sa.Column("source", sa.String(255), nullable=False, comment="来源渠道"),
        sa.Column("received_at", sa.Date(), nullable=False, comment="接收日期"),
        sa.Column("reporter_type", sa.String(64), nullable=False, comment="举报类型"),
        sa.Column("sensitivity", sa.String(16), nullable=False, comment="敏感程度"),
        sa.Column("credibility", sa.Integer(), nullable=False, server_default="50", comment="可信度评分"),
        sa.Column("status", sa.String(32), nullable=False, comment="办理状态"),
        sa.Column("owner", sa.String(255), comment="承办人"),
        sa.Column("department", sa.String(255), comment="涉及或转办部门"),
        sa.Column("deadline", sa.Date(), nullable=False, comment="办理时限"),
        sa.Column("summary", sa.Text(), nullable=False, comment="线索内容"),
        sa.Column("related_objects_json", sa.JSON(), nullable=False, comment="关联对象JSON"),
        sa.Column("case_code", sa.String(64), comment="转化后的案件编码"),
        sa.Column("feedback", sa.Text(), comment="反馈内容"),
        sa.Column("activity_json", sa.JSON(), nullable=False, comment="办理过程JSON"),
        sa.Column("created_by", sa.String(36), nullable=False, comment="创建人ID"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("code", name="uq_v2_supervision_clue_code"),
        comment="举报投诉线索库",
    )
    for name, columns in (
        ("ix_v2_supervision_clue_code", ["code"]), ("ix_v2_supervision_clue_title", ["title"]),
        ("ix_v2_supervision_clue_received_at", ["received_at"]), ("ix_v2_supervision_clue_sensitivity", ["sensitivity"]),
        ("ix_v2_supervision_clue_status", ["status"]), ("ix_v2_supervision_clue_owner", ["owner"]),
        ("ix_v2_supervision_clue_department", ["department"]), ("ix_v2_supervision_clue_deadline", ["deadline"]),
        ("ix_v2_supervision_clue_case_code", ["case_code"]),
    ):
        op.create_index(name, "v2_supervision_clue", columns)

    op.create_table(
        "v2_supervision_visit",
        *_timestamps(),
        sa.Column("code", sa.String(64), nullable=False, comment="走访记录编码"),
        sa.Column("visited_at", sa.Date(), nullable=False, comment="走访日期"),
        sa.Column("visit_type", sa.String(128), nullable=False, comment="走访类型"),
        sa.Column("visit_object", sa.String(500), nullable=False, comment="走访对象"),
        sa.Column("region", sa.String(255), nullable=False, comment="走访地区"),
        sa.Column("case_code", sa.String(64), comment="关联案件编码"),
        sa.Column("purpose", sa.Text(), nullable=False, comment="走访目的"),
        sa.Column("participants_json", sa.JSON(), nullable=False, comment="参与人员JSON"),
        sa.Column("owner", sa.String(255), nullable=False, comment="负责人"),
        sa.Column("summary", sa.Text(), nullable=False, comment="过程纪要"),
        sa.Column("conclusion", sa.Text(), nullable=False, comment="走访结论"),
        sa.Column("follow_ups_json", sa.JSON(), nullable=False, comment="后续事项JSON"),
        sa.Column("status", sa.String(32), nullable=False, comment="记录状态"),
        sa.Column("attachment_count", sa.Integer(), nullable=False, server_default="0", comment="附件数量"),
        sa.Column("created_by", sa.String(36), nullable=False, comment="创建人ID"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("code", name="uq_v2_supervision_visit_code"),
        comment="监察走访记录台账",
    )
    for name, columns in (
        ("ix_v2_supervision_visit_code", ["code"]), ("ix_v2_supervision_visit_visited_at", ["visited_at"]),
        ("ix_v2_supervision_visit_type", ["visit_type"]), ("ix_v2_supervision_visit_object", ["visit_object"]),
        ("ix_v2_supervision_visit_case_code", ["case_code"]), ("ix_v2_supervision_visit_owner", ["owner"]),
        ("ix_v2_supervision_visit_status", ["status"]),
    ):
        op.create_index(name, "v2_supervision_visit", columns)


def downgrade():
    op.drop_table("v2_supervision_visit")
    op.drop_table("v2_supervision_clue")
    op.drop_table("v2_audit_recovery")
