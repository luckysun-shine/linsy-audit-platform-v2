"""data requirements

Revision ID: a64e3b9c72d8
Revises: f53d2a8b61c7
Create Date: 2026-11-09
"""
from alembic import op
import sqlalchemy as sa

revision = "a64e3b9c72d8"
down_revision = "f53d2a8b61c7"
branch_labels = None
depends_on = None


def _timestamps():
    return [sa.Column("id", sa.String(36), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False)]


def upgrade():
    op.create_table("v2_data_requirement",
        sa.Column("code", sa.String(64), nullable=False), sa.Column("title", sa.String(500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False), sa.Column("data_scope", sa.Text(), nullable=False),
        sa.Column("requested_on", sa.Date(), nullable=False), sa.Column("requester", sa.String(128), nullable=False),
        sa.Column("department", sa.String(128), nullable=False), sa.Column("priority", sa.String(16), nullable=False),
        sa.Column("assignee", sa.String(128), nullable=False), sa.Column("status", sa.String(24), nullable=False),
        sa.Column("expected_date", sa.Date()), sa.Column("completed_date", sa.Date()),
        sa.Column("current_sql", sa.Text(), nullable=False), sa.Column("delivery_result", sa.Text(), nullable=False),
        sa.Column("acceptance_note", sa.Text(), nullable=False), sa.Column("block_reason", sa.Text(), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False), sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False), sa.Column("updated_by", sa.String(36), nullable=False),
        sa.Column("deleted_at", sa.DateTime()), *_timestamps(),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.ForeignKeyConstraint(["updated_by"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_v2_data_requirement_code"))
    for column in ("code", "title", "requested_on", "requester", "department", "priority", "assignee", "status", "expected_date"):
        op.create_index(f"ix_v2_data_requirement_{column}", "v2_data_requirement", [column])

    op.create_table("v2_data_requirement_delivery",
        sa.Column("requirement_id", sa.String(36), nullable=False), sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("delivery_type", sa.String(24), nullable=False), sa.Column("title", sa.String(500), nullable=False),
        sa.Column("status", sa.String(24), nullable=False), sa.Column("planned_at", sa.Date()),
        sa.Column("completed_at", sa.DateTime()), sa.Column("sql_version", sa.Integer(), nullable=False),
        sa.Column("sql_code", sa.Text(), nullable=False), sa.Column("result_note", sa.Text(), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False), *_timestamps(),
        sa.ForeignKeyConstraint(["requirement_id"], ["v2_data_requirement.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("requirement_id", "sequence_no", name="uq_v2_data_requirement_delivery_sequence"))
    op.create_index("ix_v2_data_requirement_delivery_requirement_id", "v2_data_requirement_delivery", ["requirement_id"])
    op.create_index("ix_v2_data_requirement_delivery_delivery_type", "v2_data_requirement_delivery", ["delivery_type"])
    op.create_index("ix_v2_data_requirement_delivery_status", "v2_data_requirement_delivery", ["status"])

    op.create_table("v2_data_requirement_revision",
        sa.Column("requirement_id", sa.String(36), nullable=False), sa.Column("revision_no", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(32), nullable=False), sa.Column("snapshot_json", sa.JSON(), nullable=False),
        sa.Column("change_note", sa.String(1000), nullable=False), sa.Column("created_by", sa.String(36), nullable=False),
        *_timestamps(), sa.ForeignKeyConstraint(["requirement_id"], ["v2_data_requirement.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("requirement_id", "revision_no", name="uq_v2_data_requirement_revision"))
    op.create_index("ix_v2_data_requirement_revision_requirement_id", "v2_data_requirement_revision", ["requirement_id"])


def downgrade():
    op.drop_table("v2_data_requirement_revision")
    op.drop_table("v2_data_requirement_delivery")
    op.drop_table("v2_data_requirement")
