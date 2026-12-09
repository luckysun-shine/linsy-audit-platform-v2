"""Add monitor project ledger source fields.

Revision ID: e9b2c4d7a185
Revises: d7f1a4c93b26
"""

from alembic import op
import sqlalchemy as sa


revision = "e9b2c4d7a185"
down_revision = "d7f1a4c93b26"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("v2_model_project", sa.Column("assistant", sa.String(128), nullable=False, server_default="", comment="协助人"))
    op.add_column("v2_model_project", sa.Column("plan_priority", sa.String(16), nullable=False, server_default="", comment="规划优先级"))
    op.add_column("v2_model_project", sa.Column("planned_online_at", sa.DateTime(), nullable=True, comment="计划上线日期"))
    op.add_column("v2_model_project", sa.Column("actual_online_at", sa.DateTime(), nullable=True, comment="实际上线日期"))
    op.create_index("ix_v2_model_project_plan_priority", "v2_model_project", ["plan_priority"])


def downgrade():
    op.drop_index("ix_v2_model_project_plan_priority", table_name="v2_model_project")
    for column in ("actual_online_at", "planned_online_at", "plan_priority", "assistant"):
        op.drop_column("v2_model_project", column)
