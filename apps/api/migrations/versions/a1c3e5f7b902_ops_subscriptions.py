"""Persist per-user report and tool subscriptions.

Revision ID: a1c3e5f7b902
Revises: f2a8c1d4e907
"""

from alembic import op
import sqlalchemy as sa


revision = "a1c3e5f7b902"
down_revision = "f2a8c1d4e907"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_ops_subscription",
        sa.Column("id", sa.String(36), primary_key=True, comment="主键ID"),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("v2_sys_user.id", ondelete="CASCADE"), nullable=False, comment="用户ID"),
        sa.Column("resource_type", sa.String(16), nullable=False, comment="资源类型 report/tool"),
        sa.Column("resource_id", sa.String(64), nullable=False, comment="报表或工具编码"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true(), comment="是否订阅"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.UniqueConstraint("user_id", "resource_type", "resource_id", name="uq_v2_ops_subscription_user_resource"),
        comment="审监报表与工具用户订阅",
    )
    op.create_index("ix_v2_ops_subscription_user_id", "v2_ops_subscription", ["user_id"])
    op.create_index("ix_v2_ops_subscription_resource_type", "v2_ops_subscription", ["resource_type"])
    op.create_index("ix_v2_ops_subscription_resource_id", "v2_ops_subscription", ["resource_id"])


def downgrade():
    op.drop_index("ix_v2_ops_subscription_resource_id", table_name="v2_ops_subscription")
    op.drop_index("ix_v2_ops_subscription_resource_type", table_name="v2_ops_subscription")
    op.drop_index("ix_v2_ops_subscription_user_id", table_name="v2_ops_subscription")
    op.drop_table("v2_ops_subscription")
