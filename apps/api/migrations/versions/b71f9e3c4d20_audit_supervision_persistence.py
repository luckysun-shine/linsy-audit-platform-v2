"""audit and supervision persistent import targets

Revision ID: b71f9e3c4d20
Revises: a64e3b9c72d8
"""

from alembic import op
import sqlalchemy as sa


revision = "b71f9e3c4d20"
down_revision = "a64e3b9c72d8"
branch_labels = None
depends_on = None


def _common():
    return [
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    ]


def upgrade():
    op.create_table(
        "v2_audit_project", *_common(),
        sa.Column("code", sa.String(64), nullable=False), sa.Column("name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), nullable=False), sa.Column("owner", sa.String(128)),
        sa.Column("members", sa.Text()), sa.Column("project_type", sa.String(128)), sa.Column("level", sa.String(32)),
        sa.Column("source", sa.String(128)), sa.Column("departments", sa.Text()), sa.Column("start_date", sa.Date()),
        sa.Column("planned_end_date", sa.Date()), sa.Column("summary", sa.Text()),
        sa.Column("direct_recovery", sa.Numeric(20, 2), nullable=False), sa.Column("cost_recovery", sa.Numeric(20, 2), nullable=False),
        sa.Column("raw_json", sa.JSON(), nullable=False),
        sa.Column("source_import_batch_id", sa.String(36), nullable=False), sa.Column("source_import_row_id", sa.String(36), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False),
        sa.ForeignKeyConstraint(["source_import_batch_id"], ["v2_sys_import_batch.id"]),
        sa.ForeignKeyConstraint(["source_import_row_id"], ["v2_sys_import_row.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("code"), sa.UniqueConstraint("source_import_row_id"),
    )
    op.create_index("ix_v2_audit_project_code", "v2_audit_project", ["code"])
    op.create_index("ix_v2_audit_project_name", "v2_audit_project", ["name"])
    op.create_index("ix_v2_audit_project_status", "v2_audit_project", ["status"])
    op.create_index("ix_v2_audit_project_owner", "v2_audit_project", ["owner"])
    op.create_index("ix_v2_audit_project_batch", "v2_audit_project", ["source_import_batch_id"])

    op.create_table(
        "v2_audit_issue", *_common(),
        sa.Column("code", sa.String(64), nullable=False), sa.Column("project_id", sa.String(36), nullable=False),
        sa.Column("project_code", sa.String(64), nullable=False), sa.Column("project_name", sa.String(255)),
        sa.Column("auditor", sa.String(255)), sa.Column("risk_l1", sa.String(255)), sa.Column("risk_l2", sa.String(255)),
        sa.Column("risk_l3", sa.String(255)), sa.Column("department_l1", sa.String(255)), sa.Column("department_l2", sa.String(255)),
        sa.Column("summary", sa.Text(), nullable=False), sa.Column("detail", sa.Text()), sa.Column("risk_level", sa.String(32)),
        sa.Column("found_at", sa.Date()), sa.Column("loss_amount", sa.Numeric(20, 2), nullable=False),
        sa.Column("recoverable_amount", sa.Numeric(20, 2), nullable=False), sa.Column("raw_json", sa.JSON(), nullable=False),
        sa.Column("source_import_batch_id", sa.String(36), nullable=False), sa.Column("source_import_row_id", sa.String(36), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["v2_audit_project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_import_batch_id"], ["v2_sys_import_batch.id"]),
        sa.ForeignKeyConstraint(["source_import_row_id"], ["v2_sys_import_row.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("code"), sa.UniqueConstraint("source_import_row_id"),
    )
    for name, cols in (("code", ["code"]), ("project_id", ["project_id"]), ("project_code", ["project_code"]), ("risk", ["risk_level"]), ("batch", ["source_import_batch_id"])):
        op.create_index(f"ix_v2_audit_issue_{name}", "v2_audit_issue", cols)

    op.create_table(
        "v2_audit_rectification", *_common(),
        sa.Column("code", sa.String(64), nullable=False), sa.Column("project_id", sa.String(36), nullable=False),
        sa.Column("project_code", sa.String(64), nullable=False), sa.Column("project_name", sa.String(255)), sa.Column("title", sa.Text(), nullable=False),
        sa.Column("department_l1", sa.String(255)), sa.Column("department_l2", sa.String(255)), sa.Column("owner", sa.String(255)),
        sa.Column("collaborators", sa.String(255)), sa.Column("auditor", sa.String(255)), sa.Column("rectification_type", sa.String(255)),
        sa.Column("risk_level", sa.String(32)), sa.Column("completion_note", sa.Text()), sa.Column("issue_codes_json", sa.JSON(), nullable=False),
        sa.Column("due_date", sa.Date()), sa.Column("completed_at", sa.Date()), sa.Column("status", sa.String(64), nullable=False),
        sa.Column("urgency", sa.String(64)), sa.Column("expected_direct_recovery", sa.Numeric(20, 2), nullable=False),
        sa.Column("expected_cost_recovery", sa.Numeric(20, 2), nullable=False), sa.Column("actual_direct_recovery", sa.Numeric(20, 2), nullable=False),
        sa.Column("actual_cost_recovery", sa.Numeric(20, 2), nullable=False), sa.Column("recovery_period", sa.String(16)),
        sa.Column("monthly_recovery", sa.Numeric(20, 2), nullable=False), sa.Column("notes", sa.Text()), sa.Column("raw_json", sa.JSON(), nullable=False),
        sa.Column("source_import_batch_id", sa.String(36), nullable=False), sa.Column("source_import_row_id", sa.String(36), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["v2_audit_project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_import_batch_id"], ["v2_sys_import_batch.id"]),
        sa.ForeignKeyConstraint(["source_import_row_id"], ["v2_sys_import_row.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("code"), sa.UniqueConstraint("source_import_row_id"),
    )
    for name, cols in (("code", ["code"]), ("project_id", ["project_id"]), ("project_code", ["project_code"]), ("status", ["status"]), ("owner", ["owner"]), ("batch", ["source_import_batch_id"])):
        op.create_index(f"ix_v2_audit_rectification_{name}", "v2_audit_rectification", cols)

    op.create_table(
        "v2_supervision_case", *_common(),
        sa.Column("code", sa.String(64), nullable=False), sa.Column("name", sa.String(500), nullable=False),
        sa.Column("source", sa.String(500)), sa.Column("nature", sa.String(255)), sa.Column("case_type", sa.String(255)),
        sa.Column("investigation_line", sa.String(255)), sa.Column("lead", sa.String(255)), sa.Column("assistants", sa.Text()),
        sa.Column("accepted_at", sa.Date()), sa.Column("description", sa.Text()), sa.Column("department", sa.Text()),
        sa.Column("status", sa.String(64), nullable=False), sa.Column("closed_at", sa.Date()), sa.Column("has_risk", sa.Boolean(), nullable=False),
        sa.Column("source_detail", sa.Text()), sa.Column("conclusion", sa.Text()), sa.Column("suggestion", sa.Text()),
        sa.Column("penalty_amount", sa.Numeric(20, 2), nullable=False), sa.Column("recovery_amount", sa.Numeric(20, 2), nullable=False),
        sa.Column("cost_reduction_amount", sa.Numeric(20, 2), nullable=False), sa.Column("direct_people", sa.Integer(), nullable=False),
        sa.Column("accountability_people", sa.Integer(), nullable=False), sa.Column("objects_json", sa.JSON(), nullable=False),
        sa.Column("risks_json", sa.JSON(), nullable=False), sa.Column("penalties_json", sa.JSON(), nullable=False),
        sa.Column("documents_json", sa.JSON(), nullable=False), sa.Column("activities_json", sa.JSON(), nullable=False),
        sa.Column("raw_header_json", sa.JSON(), nullable=False), sa.Column("source_import_batch_id", sa.String(36), nullable=False),
        sa.Column("source_import_row_id", sa.String(36), nullable=False), sa.Column("created_by", sa.String(36), nullable=False),
        sa.ForeignKeyConstraint(["source_import_batch_id"], ["v2_sys_import_batch.id"]),
        sa.ForeignKeyConstraint(["source_import_row_id"], ["v2_sys_import_row.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("code"),
    )
    for name, cols in (("code", ["code"]), ("name", ["name"]), ("lead", ["lead"]), ("status", ["status"]), ("batch", ["source_import_batch_id"])):
        op.create_index(f"ix_v2_supervision_case_{name}", "v2_supervision_case", cols)


def downgrade():
    op.drop_table("v2_supervision_case")
    op.drop_table("v2_audit_rectification")
    op.drop_table("v2_audit_issue")
    op.drop_table("v2_audit_project")
