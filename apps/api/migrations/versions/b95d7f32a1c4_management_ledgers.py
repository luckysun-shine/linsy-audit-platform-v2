"""management ledgers

Revision ID: b95d7f32a1c4
Revises: f84c19d2a6e1
Create Date: 2026-11-06
"""
from alembic import op
import sqlalchemy as sa


revision = "b95d7f32a1c4"
down_revision = "f84c19d2a6e1"
branch_labels = None
depends_on = None


def _timestamps():
    return [sa.Column("id", sa.String(36), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False), sa.PrimaryKeyConstraint("id")]


def upgrade():
    op.create_table("v2_mgmt_metric_definition",
        sa.Column("year", sa.Integer(), nullable=False), sa.Column("module", sa.String(32), nullable=False),
        sa.Column("name", sa.String(255), nullable=False), sa.Column("annual_target", sa.Numeric(18, 4), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False), sa.Column("aggregation", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False), sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("creator_id", sa.String(36), nullable=False), *_timestamps(),
        sa.ForeignKeyConstraint(["creator_id"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("year", "module", "name", name="uq_v2_mgmt_metric_year_module_name"))
    for column in ("year", "module", "status"):
        op.create_index(f"ix_v2_mgmt_metric_definition_{column}", "v2_mgmt_metric_definition", [column])
    op.create_table("v2_mgmt_metric_month_value",
        sa.Column("metric_id", sa.String(36), nullable=False), sa.Column("period", sa.String(7), nullable=False),
        sa.Column("plan_value", sa.Numeric(18, 4)), sa.Column("actual_value", sa.Numeric(18, 4)),
        sa.Column("note", sa.Text()), sa.Column("source", sa.String(500)), sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_by", sa.String(36), nullable=False), *_timestamps(),
        sa.ForeignKeyConstraint(["metric_id"], ["v2_mgmt_metric_definition.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("metric_id", "period", name="uq_v2_mgmt_metric_period"))
    op.create_index("ix_v2_mgmt_metric_month_value_metric_id", "v2_mgmt_metric_month_value", ["metric_id"])
    op.create_index("ix_v2_mgmt_metric_month_value_period", "v2_mgmt_metric_month_value", ["period"])
    op.create_table("v2_mgmt_work_detail",
        sa.Column("detail_type", sa.String(32), nullable=False), sa.Column("period", sa.String(7)),
        sa.Column("business_code", sa.String(64)), sa.Column("title", sa.String(500), nullable=False),
        sa.Column("department", sa.String(128)), sa.Column("owner", sa.String(128)),
        sa.Column("status", sa.String(32), nullable=False), sa.Column("occurred_on", sa.Date()),
        sa.Column("closed_on", sa.Date()), sa.Column("amount", sa.Numeric(18, 2)),
        sa.Column("data_json", sa.JSON(), nullable=False), sa.Column("source_import_batch_id", sa.String(36)),
        sa.Column("source_import_row_id", sa.String(36)), sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False), sa.Column("updated_by", sa.String(36), nullable=False),
        sa.Column("deleted_at", sa.DateTime()), *_timestamps(),
        sa.ForeignKeyConstraint(["source_import_batch_id"], ["v2_sys_import_batch.id"]),
        sa.ForeignKeyConstraint(["source_import_row_id"], ["v2_sys_import_row.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.ForeignKeyConstraint(["updated_by"], ["v2_sys_user.id"]))
    for column in ("detail_type", "period", "business_code", "department", "owner", "status", "source_import_batch_id"):
        op.create_index(f"ix_v2_mgmt_work_detail_{column}", "v2_mgmt_work_detail", [column])
    op.create_table("v2_mgmt_consultation",
        sa.Column("registration_code", sa.String(64), nullable=False), sa.Column("period", sa.String(7), nullable=False),
        sa.Column("module", sa.String(32), nullable=False), sa.Column("department", sa.String(128), nullable=False),
        sa.Column("requester", sa.String(128), nullable=False), sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(32), nullable=False), sa.Column("status", sa.String(32), nullable=False),
        sa.Column("handler", sa.String(128)), sa.Column("handling_opinion", sa.Text()),
        sa.Column("conclusion", sa.Text()), sa.Column("notes", sa.Text()),
        sa.Column("source_import_batch_id", sa.String(36)), sa.Column("source_import_row_id", sa.String(36)),
        sa.Column("version", sa.Integer(), nullable=False), sa.Column("created_by", sa.String(36), nullable=False),
        sa.Column("updated_by", sa.String(36), nullable=False), sa.Column("deleted_at", sa.DateTime()), *_timestamps(),
        sa.ForeignKeyConstraint(["source_import_batch_id"], ["v2_sys_import_batch.id"]),
        sa.ForeignKeyConstraint(["source_import_row_id"], ["v2_sys_import_row.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.ForeignKeyConstraint(["updated_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("registration_code", name="uq_v2_mgmt_consultation_code"))
    for column in ("registration_code", "period", "module", "department", "requester", "category", "status", "handler", "source_import_batch_id"):
        op.create_index(f"ix_v2_mgmt_consultation_{column}", "v2_mgmt_consultation", [column])


def downgrade():
    op.drop_table("v2_mgmt_consultation")
    op.drop_table("v2_mgmt_work_detail")
    op.drop_table("v2_mgmt_metric_month_value")
    op.drop_table("v2_mgmt_metric_definition")
