"""Persist the risk type library and its version history.

Revision ID: b8c4e1a90d33
Revises: a27d9e5f1b64
"""

from alembic import op
import sqlalchemy as sa


revision = "b8c4e1a90d33"
down_revision = "a27d9e5f1b64"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_risk_type",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, comment="主键ID"),
        sa.Column("legacy_id", sa.Integer(), nullable=True, comment="旧风险类型库ID"),
        sa.Column("level1_risk", sa.String(255), nullable=False, comment="一级风险"),
        sa.Column("level2_risk", sa.String(255), nullable=False, comment="二级风险"),
        sa.Column("level3_risk", sa.String(500), nullable=False, comment="三级风险"),
        sa.Column("remark", sa.Text(), nullable=False, comment="备注"),
        sa.Column("example", sa.Text(), nullable=False, comment="典型案例"),
        sa.Column("modify_description", sa.Text(), nullable=False, comment="修改说明"),
        sa.Column("adjuster", sa.String(128), nullable=False, comment="调整人"),
        sa.Column("version", sa.Integer(), nullable=False, comment="当前版本号"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true(), comment="是否启用"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.UniqueConstraint("legacy_id", name="uq_v2_risk_type_legacy_id"),
        comment="风险类型库",
    )
    op.create_index("ix_v2_risk_type_level1", "v2_risk_type", ["level1_risk"])
    op.create_index("ix_v2_risk_type_level2", "v2_risk_type", ["level2_risk"])
    op.create_index("ix_v2_risk_type_active", "v2_risk_type", ["is_active"])

    op.create_table(
        "v2_risk_type_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, comment="主键ID"),
        sa.Column("legacy_id", sa.Integer(), nullable=True, comment="旧历史记录ID"),
        sa.Column("risk_type_id", sa.Integer(), nullable=False, comment="风险类型ID"),
        sa.Column("level1_risk", sa.String(255), nullable=False, comment="一级风险"),
        sa.Column("level2_risk", sa.String(255), nullable=False, comment="二级风险"),
        sa.Column("level3_risk", sa.String(500), nullable=False, comment="三级风险"),
        sa.Column("remark", sa.Text(), nullable=False, comment="备注"),
        sa.Column("example", sa.Text(), nullable=False, comment="典型案例"),
        sa.Column("modify_description", sa.Text(), nullable=False, comment="修改说明"),
        sa.Column("adjuster", sa.String(128), nullable=False, comment="调整人"),
        sa.Column("version", sa.Integer(), nullable=False, comment="被替换的版本号"),
        sa.Column("change_type", sa.String(16), nullable=False, comment="变更类型"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="归档时间"),
        sa.ForeignKeyConstraint(["risk_type_id"], ["v2_risk_type.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("legacy_id", name="uq_v2_risk_type_history_legacy_id"),
        comment="风险类型历史版本",
    )
    op.create_index("ix_v2_risk_type_history_type", "v2_risk_type_history", ["risk_type_id"])
    op.create_index("ix_v2_risk_type_history_version", "v2_risk_type_history", ["risk_type_id", "version"])


def downgrade():
    op.drop_table("v2_risk_type_history")
    op.drop_table("v2_risk_type")
