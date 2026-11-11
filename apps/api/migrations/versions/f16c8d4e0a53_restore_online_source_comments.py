"""Restore comments on nullable import lineage columns.

Revision ID: f16c8d4e0a53
Revises: e05b7c3d9f42
"""

from alembic import op
import sqlalchemy as sa


revision = "f16c8d4e0a53"
down_revision = "e05b7c3d9f42"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("v2_audit_project", "v2_audit_issue", "v2_audit_rectification", "v2_supervision_case"):
        op.alter_column(table, "source_import_batch_id", existing_type=sa.String(36), nullable=True, comment="来源导入批次ID")
        op.alter_column(table, "source_import_row_id", existing_type=sa.String(36), nullable=True, comment="来源导入行ID")


def downgrade():
    for table in ("v2_audit_project", "v2_audit_issue", "v2_audit_rectification", "v2_supervision_case"):
        op.alter_column(table, "source_import_batch_id", existing_type=sa.String(36), nullable=True, comment=None)
        op.alter_column(table, "source_import_row_id", existing_type=sa.String(36), nullable=True, comment=None)
