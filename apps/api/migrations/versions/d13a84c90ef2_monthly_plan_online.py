"""monthly plan online

Revision ID: d13a84c90ef2
Revises: b95d7f32a1c4
Create Date: 2026-11-06
"""
from alembic import op
import sqlalchemy as sa

revision = "d13a84c90ef2"
down_revision = "b95d7f32a1c4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("v2_mgmt_monthly_plan",
        sa.Column("business_code", sa.String(64), nullable=False), sa.Column("period", sa.String(7), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False), sa.Column("module", sa.String(32), nullable=False),
        sa.Column("primary_project", sa.String(255), nullable=False), sa.Column("secondary_plan", sa.Text(), nullable=False),
        sa.Column("deliverable", sa.Text(), nullable=False), sa.Column("owner", sa.String(128), nullable=False),
        sa.Column("collaborators", sa.String(500)), sa.Column("start_date", sa.Date()), sa.Column("end_date", sa.Date()),
        sa.Column("actual_completion_date", sa.Date()), sa.Column("status", sa.String(24), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False), sa.Column("notes", sa.Text()),
        sa.Column("support_needed", sa.Text()), sa.Column("source_plan_id", sa.String(36)),
        sa.Column("source_import_batch_id", sa.String(36)), sa.Column("source_import_row_id", sa.String(36)),
        sa.Column("version", sa.Integer(), nullable=False), sa.Column("created_by", sa.String(36), nullable=False),
        sa.Column("updated_by", sa.String(36), nullable=False), sa.Column("deleted_at", sa.DateTime()),
        sa.Column("id", sa.String(36), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False), sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["source_plan_id"], ["v2_mgmt_monthly_plan.id"]),
        sa.ForeignKeyConstraint(["source_import_batch_id"], ["v2_sys_import_batch.id"]),
        sa.ForeignKeyConstraint(["source_import_row_id"], ["v2_sys_import_row.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.ForeignKeyConstraint(["updated_by"], ["v2_sys_user.id"]),
        sa.UniqueConstraint("business_code", name="uq_v2_mgmt_monthly_plan_code"))
    for column in ("business_code", "period", "module", "owner", "end_date", "status", "source_import_batch_id"):
        op.create_index(f"ix_v2_mgmt_monthly_plan_{column}", "v2_mgmt_monthly_plan", [column])
    op.create_table("v2_mgmt_plan_progress",
        sa.Column("plan_id", sa.String(36), nullable=False), sa.Column("review_no", sa.Integer()),
        sa.Column("status", sa.String(24), nullable=False), sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text()), sa.Column("risk_note", sa.Text()), sa.Column("support_needed", sa.Text()),
        sa.Column("recorded_by", sa.String(36), nullable=False), sa.Column("id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["v2_mgmt_monthly_plan.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recorded_by"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id", "review_no", name="uq_v2_mgmt_plan_review_no"))
    op.create_index("ix_v2_mgmt_plan_progress_plan_id", "v2_mgmt_plan_progress", ["plan_id"])


def downgrade():
    op.drop_table("v2_mgmt_plan_progress")
    op.drop_table("v2_mgmt_monthly_plan")
