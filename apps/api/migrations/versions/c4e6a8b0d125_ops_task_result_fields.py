"""Add result file metadata to ops operation tasks.

Revision ID: c4e6a8b0d125
Revises: b2d4f6a8c013
"""

from alembic import op
import sqlalchemy as sa


revision = "c4e6a8b0d125"
down_revision = "b2d4f6a8c013"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("v2_ops_operation_task", sa.Column("result_storage_key", sa.String(500), nullable=False, server_default="", comment="结果相对存储路径"))
    op.add_column("v2_ops_operation_task", sa.Column("result_file_name", sa.String(255), nullable=False, server_default="", comment="结果下载文件名"))
    op.add_column("v2_ops_operation_task", sa.Column("result_mime_type", sa.String(128), nullable=False, server_default="", comment="结果 MIME"))


def downgrade():
    op.drop_column("v2_ops_operation_task", "result_mime_type")
    op.drop_column("v2_ops_operation_task", "result_file_name")
    op.drop_column("v2_ops_operation_task", "result_storage_key")
