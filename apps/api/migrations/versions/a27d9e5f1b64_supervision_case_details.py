"""Persist supervision case objects, risks, penalties and documents.

Revision ID: a27d9e5f1b64
Revises: f16c8d4e0a53
"""

from alembic import op
import sqlalchemy as sa


revision = "a27d9e5f1b64"
down_revision = "f16c8d4e0a53"
branch_labels = None
depends_on = None


def _timestamps():
    return (
        sa.Column("id", sa.String(36), primary_key=True, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
    )


def _indexes(table, definitions):
    for name, columns in definitions:
        op.create_index(name, table, columns)


def upgrade():
    op.create_table(
        "v2_supervision_case_object", *_timestamps(),
        sa.Column("case_id", sa.String(36), nullable=False, comment="监察案件ID"),
        sa.Column("case_code", sa.String(64), nullable=False, comment="监察案件编码"),
        sa.Column("object_type", sa.String(64), nullable=False, comment="对象类型"),
        sa.Column("name", sa.String(500), nullable=False, comment="对象名称"),
        sa.Column("detail", sa.Text(), comment="对象说明"),
        sa.Column("risk_flag", sa.Boolean(), nullable=False, server_default=sa.false(), comment="是否存在风险"),
        sa.Column("profile_type", sa.String(32), comment="关联画像类型"),
        sa.Column("profile_id", sa.String(64), comment="关联画像ID"),
        sa.Column("status", sa.String(32), nullable=False, comment="核查状态"),
        sa.Column("created_by", sa.String(36), nullable=False, comment="创建人ID"),
        sa.ForeignKeyConstraint(["case_id"], ["v2_supervision_case.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        comment="监察案件调查对象",
    )
    _indexes("v2_supervision_case_object", (
        ("ix_v2_case_object_case_id", ["case_id"]), ("ix_v2_case_object_case_code", ["case_code"]),
        ("ix_v2_case_object_type", ["object_type"]), ("ix_v2_case_object_name", ["name"]),
        ("ix_v2_case_object_risk", ["risk_flag"]), ("ix_v2_case_object_status", ["status"]),
    ))

    op.create_table(
        "v2_supervision_case_risk", *_timestamps(),
        sa.Column("code", sa.String(64), nullable=False, comment="案件风险编码"),
        sa.Column("case_id", sa.String(36), nullable=False, comment="监察案件ID"),
        sa.Column("case_code", sa.String(64), nullable=False, comment="监察案件编码"),
        sa.Column("risk_type", sa.String(255), nullable=False, comment="风险类型"),
        sa.Column("urgent", sa.Boolean(), nullable=False, server_default=sa.false(), comment="是否重要紧急"),
        sa.Column("description", sa.Text(), nullable=False, comment="风险描述"),
        sa.Column("action", sa.Text(), nullable=False, comment="整改要求"),
        sa.Column("department", sa.String(255), nullable=False, comment="责任部门"),
        sa.Column("due_date", sa.Date(), nullable=False, comment="计划完成日期"),
        sa.Column("status", sa.String(32), nullable=False, comment="整改状态"),
        sa.Column("progress_json", sa.JSON(), nullable=False, comment="整改进展JSON"),
        sa.Column("created_by", sa.String(36), nullable=False, comment="创建人ID"),
        sa.ForeignKeyConstraint(["case_id"], ["v2_supervision_case.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("code", name="uq_v2_supervision_case_risk_code"),
        comment="监察案件风险整改台账",
    )
    _indexes("v2_supervision_case_risk", (
        ("ix_v2_case_risk_code", ["code"]), ("ix_v2_case_risk_case_id", ["case_id"]),
        ("ix_v2_case_risk_case_code", ["case_code"]), ("ix_v2_case_risk_type", ["risk_type"]),
        ("ix_v2_case_risk_urgent", ["urgent"]), ("ix_v2_case_risk_department", ["department"]),
        ("ix_v2_case_risk_due_date", ["due_date"]), ("ix_v2_case_risk_status", ["status"]),
    ))

    op.create_table(
        "v2_supervision_case_penalty", *_timestamps(),
        sa.Column("code", sa.String(64), nullable=False, comment="处罚记录编码"),
        sa.Column("case_id", sa.String(36), nullable=False, comment="监察案件ID"),
        sa.Column("case_code", sa.String(64), nullable=False, comment="监察案件编码"),
        sa.Column("subject_name", sa.String(500), nullable=False, comment="处罚对象"),
        sa.Column("subject_type", sa.String(64), nullable=False, comment="对象类型"),
        sa.Column("suggestion", sa.Text(), nullable=False, comment="建议处罚"),
        sa.Column("actual", sa.Text(), comment="实际处罚"),
        sa.Column("amount", sa.Numeric(20, 2), nullable=False, server_default="0", comment="经济处罚金额"),
        sa.Column("status", sa.String(32), nullable=False, comment="执行状态"),
        sa.Column("direct_people", sa.Integer(), nullable=False, server_default="0", comment="直接处罚人数"),
        sa.Column("accountability_people", sa.Integer(), nullable=False, server_default="0", comment="追责人数"),
        sa.Column("executed_at", sa.Date(), comment="执行日期"),
        sa.Column("created_by", sa.String(36), nullable=False, comment="创建人ID"),
        sa.ForeignKeyConstraint(["case_id"], ["v2_supervision_case.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("code", name="uq_v2_supervision_case_penalty_code"),
        comment="监察案件处罚处理记录",
    )
    _indexes("v2_supervision_case_penalty", (
        ("ix_v2_case_penalty_code", ["code"]), ("ix_v2_case_penalty_case_id", ["case_id"]),
        ("ix_v2_case_penalty_case_code", ["case_code"]), ("ix_v2_case_penalty_subject", ["subject_name"]),
        ("ix_v2_case_penalty_status", ["status"]),
    ))

    op.create_table(
        "v2_supervision_case_document", *_timestamps(),
        sa.Column("code", sa.String(64), nullable=False, comment="案件文档编码"),
        sa.Column("case_id", sa.String(36), nullable=False, comment="监察案件ID"),
        sa.Column("case_code", sa.String(64), nullable=False, comment="监察案件编码"),
        sa.Column("document_type", sa.String(64), nullable=False, comment="文档类型"),
        sa.Column("name", sa.String(500), nullable=False, comment="文档名称"),
        sa.Column("status", sa.String(32), nullable=False, comment="文档状态"),
        sa.Column("category", sa.String(64), nullable=False, comment="文档分类"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1", comment="版本号"),
        sa.Column("attachment_id", sa.String(36), comment="关联附件ID"),
        sa.Column("created_by", sa.String(36), nullable=False, comment="创建人ID"),
        sa.ForeignKeyConstraint(["case_id"], ["v2_supervision_case.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["attachment_id"], ["v2_biz_attachment.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("code", name="uq_v2_supervision_case_document_code"),
        comment="监察案件流程文档与材料索引",
    )
    _indexes("v2_supervision_case_document", (
        ("ix_v2_case_document_code", ["code"]), ("ix_v2_case_document_case_id", ["case_id"]),
        ("ix_v2_case_document_case_code", ["case_code"]), ("ix_v2_case_document_type", ["document_type"]),
        ("ix_v2_case_document_status", ["status"]), ("ix_v2_case_document_category", ["category"]),
        ("ix_v2_case_document_attachment", ["attachment_id"]),
    ))


def downgrade():
    op.drop_table("v2_supervision_case_document")
    op.drop_table("v2_supervision_case_penalty")
    op.drop_table("v2_supervision_case_risk")
    op.drop_table("v2_supervision_case_object")
