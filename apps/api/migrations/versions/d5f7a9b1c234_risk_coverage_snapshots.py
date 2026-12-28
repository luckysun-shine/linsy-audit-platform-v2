"""Persist risk coverage snapshots.

Revision ID: d5f7a9b1c234
Revises: c4e6a8b0d125
"""

from alembic import op
import sqlalchemy as sa


revision = "d5f7a9b1c234"
down_revision = "c4e6a8b0d125"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_risk_coverage_snapshot",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("code", sa.String(64), nullable=False, comment="快照编号"),
        sa.Column("period", sa.String(64), nullable=False, server_default="", comment="统计期间"),
        sa.Column("formula_version", sa.String(32), nullable=False, server_default="COV-2.1", comment="口径版本"),
        sa.Column("as_of", sa.DateTime(), nullable=False, comment="快照时点"),
        sa.Column("scope", sa.String(16), nullable=False, server_default="all", comment="all/self"),
        sa.Column("source", sa.String(32), nullable=False, server_default="database", comment="数据来源"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("v2_sys_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by_name", sa.String(128), nullable=False, server_default="", comment="创建人姓名"),
        sa.Column("summary_json", sa.JSON(), nullable=False, comment="汇总指标"),
        sa.Column("formula_json", sa.JSON(), nullable=False, comment="口径说明"),
        sa.Column("department_cards_json", sa.JSON(), nullable=False, comment="部门卡片"),
        sa.Column("risk_structure_json", sa.JSON(), nullable=False, comment="风险结构"),
        sa.Column("note", sa.String(500), nullable=False, server_default="", comment="备注"),
        comment="风险覆盖率口径快照",
    )
    op.create_index("ix_v2_risk_coverage_snapshot_code", "v2_risk_coverage_snapshot", ["code"], unique=True)
    op.create_index("ix_v2_risk_coverage_snapshot_as_of", "v2_risk_coverage_snapshot", ["as_of"])
    op.create_index("ix_v2_risk_coverage_snapshot_created_by", "v2_risk_coverage_snapshot", ["created_by"])


def downgrade():
    op.drop_index("ix_v2_risk_coverage_snapshot_created_by", table_name="v2_risk_coverage_snapshot")
    op.drop_index("ix_v2_risk_coverage_snapshot_as_of", table_name="v2_risk_coverage_snapshot")
    op.drop_index("ix_v2_risk_coverage_snapshot_code", table_name="v2_risk_coverage_snapshot")
    op.drop_table("v2_risk_coverage_snapshot")
