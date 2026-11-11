"""excel import foundation

Revision ID: f84c19d2a6e1
Revises: a73b902ce514
Create Date: 2026-11-06
"""
from alembic import op
import sqlalchemy as sa


revision = "f84c19d2a6e1"
down_revision = "a73b902ce514"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_sys_import_batch",
        sa.Column("template_code", sa.String(length=64), nullable=False),
        sa.Column("template_version", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("sheet_name", sa.String(length=128)),
        sa.Column("header_row", sa.Integer()),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("attachment_id", sa.String(length=36), nullable=False),
        sa.Column("mapping_json", sa.JSON()),
        sa.Column("context_json", sa.JSON()),
        sa.Column("summary_json", sa.JSON()),
        sa.Column("total_count", sa.Integer(), nullable=False),
        sa.Column("valid_count", sa.Integer(), nullable=False),
        sa.Column("error_count", sa.Integer(), nullable=False),
        sa.Column("creator_id", sa.String(length=36), nullable=False),
        sa.Column("committed_by", sa.String(length=36)),
        sa.Column("committed_at", sa.DateTime()),
        sa.Column("rolled_back_by", sa.String(length=36)),
        sa.Column("rolled_back_at", sa.DateTime()),
        sa.Column("failure_message", sa.Text()),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["attachment_id"], ["v2_biz_attachment.id"]),
        sa.ForeignKeyConstraint(["creator_id"], ["v2_sys_user.id"]),
        sa.ForeignKeyConstraint(["committed_by"], ["v2_sys_user.id"]),
        sa.ForeignKeyConstraint(["rolled_back_by"], ["v2_sys_user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_v2_sys_import_batch_template_code", "v2_sys_import_batch", ["template_code"])
    op.create_index("ix_v2_sys_import_batch_status", "v2_sys_import_batch", ["status"])
    op.create_index("ix_v2_sys_import_batch_file_sha256", "v2_sys_import_batch", ["file_sha256"])
    op.create_index("ix_v2_sys_import_batch_creator_id", "v2_sys_import_batch", ["creator_id"])
    op.create_table(
        "v2_sys_import_row",
        sa.Column("batch_id", sa.String(length=36), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("source_json", sa.JSON(), nullable=False),
        sa.Column("normalized_json", sa.JSON()),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("errors_json", sa.JSON()),
        sa.Column("target_id", sa.String(length=36)),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["batch_id"], ["v2_sys_import_batch.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_id", "row_number", name="uq_v2_import_row_number"),
    )
    op.create_index("ix_v2_sys_import_row_batch_id", "v2_sys_import_row", ["batch_id"])
    op.create_index("ix_v2_sys_import_row_status", "v2_sys_import_row", ["status"])
    op.create_table(
        "v2_risk_position_source_record",
        sa.Column("batch_id", sa.String(length=36), nullable=False),
        sa.Column("import_row_id", sa.String(length=36), nullable=False),
        sa.Column("version_id", sa.String(length=36), nullable=False),
        sa.Column("employee_name", sa.String(length=128)),
        sa.Column("position_name", sa.String(length=128), nullable=False),
        sa.Column("department", sa.String(length=128), nullable=False),
        sa.Column("dimension_json", sa.JSON(), nullable=False),
        sa.Column("evaluation_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["batch_id"], ["v2_sys_import_batch.id"]),
        sa.ForeignKeyConstraint(["import_row_id"], ["v2_sys_import_row.id"]),
        sa.ForeignKeyConstraint(["version_id"], ["v2_risk_position_version.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_id", "import_row_id", name="uq_v2_position_source_import_row"),
    )
    op.create_index("ix_v2_risk_position_source_record_batch_id", "v2_risk_position_source_record", ["batch_id"])
    op.create_index("ix_v2_risk_position_source_record_version_id", "v2_risk_position_source_record", ["version_id"])
    op.create_index("ix_v2_risk_position_source_record_position_name", "v2_risk_position_source_record", ["position_name"])
    op.create_index("ix_v2_risk_position_source_record_department", "v2_risk_position_source_record", ["department"])
    op.create_index("ix_v2_risk_position_source_record_status", "v2_risk_position_source_record", ["status"])


def downgrade():
    op.drop_index("ix_v2_risk_position_source_record_status", table_name="v2_risk_position_source_record")
    op.drop_index("ix_v2_risk_position_source_record_department", table_name="v2_risk_position_source_record")
    op.drop_index("ix_v2_risk_position_source_record_position_name", table_name="v2_risk_position_source_record")
    op.drop_index("ix_v2_risk_position_source_record_version_id", table_name="v2_risk_position_source_record")
    op.drop_index("ix_v2_risk_position_source_record_batch_id", table_name="v2_risk_position_source_record")
    op.drop_table("v2_risk_position_source_record")
    op.drop_index("ix_v2_sys_import_row_status", table_name="v2_sys_import_row")
    op.drop_index("ix_v2_sys_import_row_batch_id", table_name="v2_sys_import_row")
    op.drop_table("v2_sys_import_row")
    op.drop_index("ix_v2_sys_import_batch_creator_id", table_name="v2_sys_import_batch")
    op.drop_index("ix_v2_sys_import_batch_file_sha256", table_name="v2_sys_import_batch")
    op.drop_index("ix_v2_sys_import_batch_status", table_name="v2_sys_import_batch")
    op.drop_index("ix_v2_sys_import_batch_template_code", table_name="v2_sys_import_batch")
    op.drop_table("v2_sys_import_batch")
