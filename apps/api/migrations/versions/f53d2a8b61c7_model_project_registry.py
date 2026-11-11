"""model project registry

Revision ID: f53d2a8b61c7
Revises: e42c91a7f5d0
Create Date: 2026-11-09
"""
from alembic import op
import sqlalchemy as sa

revision = "f53d2a8b61c7"
down_revision = "e42c91a7f5d0"
branch_labels = None
depends_on = None


def _timestamps():
    return [sa.Column("id", sa.String(36), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False)]


def upgrade():
    op.create_table("v2_model_project",
        sa.Column("code", sa.String(64), nullable=False), sa.Column("name", sa.String(255), nullable=False),
        sa.Column("project_type", sa.String(64), nullable=False), sa.Column("business_domain", sa.String(128), nullable=False),
        sa.Column("owner", sa.String(128), nullable=False), sa.Column("status", sa.String(24), nullable=False),
        sa.Column("semantic_version", sa.String(32), nullable=False), sa.Column("description", sa.Text(), nullable=False),
        sa.Column("run_cycle", sa.String(32), nullable=False), sa.Column("cron_expression", sa.String(255), nullable=False),
        sa.Column("schedule_window", sa.String(255), nullable=False), sa.Column("schedule_enabled", sa.Boolean(), nullable=False),
        sa.Column("retry_enabled", sa.Boolean(), nullable=False), sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("timeout_minutes", sa.Integer(), nullable=False), sa.Column("alert_owners", sa.String(500), nullable=False),
        sa.Column("last_run_at", sa.DateTime()), sa.Column("next_run_at", sa.DateTime()),
        sa.Column("health_note", sa.String(500), nullable=False), sa.Column("model_logic", sa.Text(), nullable=False),
        sa.Column("input_scope", sa.Text(), nullable=False), sa.Column("rules_json", sa.JSON(), nullable=False),
        sa.Column("output_description", sa.Text(), nullable=False), sa.Column("update_order", sa.Text(), nullable=False),
        sa.Column("validation_rule", sa.Text(), nullable=False), sa.Column("parameters_json", sa.JSON(), nullable=False),
        sa.Column("output_location", sa.String(1000), nullable=False), sa.Column("maintenance_note", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False), sa.Column("created_by", sa.String(36), nullable=False),
        sa.Column("updated_by", sa.String(36), nullable=False), sa.Column("deleted_at", sa.DateTime()), *_timestamps(),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.ForeignKeyConstraint(["updated_by"], ["v2_sys_user.id"]),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("code", name="uq_v2_model_project_code"))
    for column in ("code", "name", "project_type", "status"):
        op.create_index(f"ix_v2_model_project_{column}", "v2_model_project", [column])

    op.create_table("v2_model_sql_version",
        sa.Column("project_id", sa.String(36), nullable=False), sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("sql_code", sa.Text(), nullable=False), sa.Column("change_note", sa.String(1000), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False), *_timestamps(),
        sa.ForeignKeyConstraint(["project_id"], ["v2_model_project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "version_no", name="uq_v2_model_sql_version"))
    op.create_index("ix_v2_model_sql_version_project_id", "v2_model_sql_version", ["project_id"])

    op.create_table("v2_model_dependency_step",
        sa.Column("project_id", sa.String(36), nullable=False), sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("dependency_type", sa.String(24), nullable=False), sa.Column("object_name", sa.String(500), nullable=False),
        sa.Column("description", sa.String(1000), nullable=False), sa.Column("required", sa.Boolean(), nullable=False),
        *_timestamps(), sa.ForeignKeyConstraint(["project_id"], ["v2_model_project.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "sequence_no", name="uq_v2_model_dependency_sequence"))
    op.create_index("ix_v2_model_dependency_step_project_id", "v2_model_dependency_step", ["project_id"])
    op.create_index("ix_v2_model_dependency_step_dependency_type", "v2_model_dependency_step", ["dependency_type"])

    op.create_table("v2_model_run_record",
        sa.Column("project_id", sa.String(36), nullable=False), sa.Column("run_code", sa.String(64), nullable=False),
        sa.Column("sql_version_id", sa.String(36)), sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime()), sa.Column("trigger_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(24), nullable=False), sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("processed_rows", sa.Integer(), nullable=False), sa.Column("operator_name", sa.String(128), nullable=False),
        sa.Column("message", sa.String(1000), nullable=False), sa.Column("log_text", sa.Text(), nullable=False), *_timestamps(),
        sa.ForeignKeyConstraint(["project_id"], ["v2_model_project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sql_version_id"], ["v2_model_sql_version.id"]),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("run_code", name="uq_v2_model_run_record_code"))
    for column in ("project_id", "run_code", "started_at", "status"):
        op.create_index(f"ix_v2_model_run_record_{column}", "v2_model_run_record", [column])

    op.create_table("v2_model_project_revision",
        sa.Column("project_id", sa.String(36), nullable=False), sa.Column("revision_no", sa.Integer(), nullable=False),
        sa.Column("snapshot_json", sa.JSON(), nullable=False), sa.Column("change_note", sa.String(1000), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False), *_timestamps(),
        sa.ForeignKeyConstraint(["project_id"], ["v2_model_project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "revision_no", name="uq_v2_model_project_revision"))
    op.create_index("ix_v2_model_project_revision_project_id", "v2_model_project_revision", ["project_id"])


def downgrade():
    op.drop_table("v2_model_project_revision")
    op.drop_table("v2_model_run_record")
    op.drop_table("v2_model_dependency_step")
    op.drop_table("v2_model_sql_version")
    op.drop_table("v2_model_project")
