"""Link model projects to data-sync pipelines.

Revision ID: f2a8c1d4e907
Revises: e9b2c4d7a185
"""

from alembic import op
import sqlalchemy as sa


revision = "f2a8c1d4e907"
down_revision = "e9b2c4d7a185"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "v2_model_project",
        sa.Column("sync_pipeline_id", sa.Integer(), nullable=True, comment="关联数据同步流水线 ID"),
    )
    op.add_column(
        "v2_model_run_record",
        sa.Column("sync_run_id", sa.Integer(), nullable=True, comment="关联数据同步运行记录 ID"),
    )
    op.create_index("ix_v2_model_project_sync_pipeline_id", "v2_model_project", ["sync_pipeline_id"])
    op.create_index("ix_v2_model_run_record_sync_run_id", "v2_model_run_record", ["sync_run_id"])


def downgrade():
    op.drop_index("ix_v2_model_run_record_sync_run_id", table_name="v2_model_run_record")
    op.drop_index("ix_v2_model_project_sync_pipeline_id", table_name="v2_model_project")
    op.drop_column("v2_model_run_record", "sync_run_id")
    op.drop_column("v2_model_project", "sync_pipeline_id")
