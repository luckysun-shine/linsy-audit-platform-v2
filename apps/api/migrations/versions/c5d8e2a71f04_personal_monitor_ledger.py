"""Store the personal monitoring ledger in the V2 MySQL database.

Revision ID: c5d8e2a71f04
Revises: b8c4e1a90d33
"""

from alembic import op
import sqlalchemy as sa


revision = "c5d8e2a71f04"
down_revision = "b8c4e1a90d33"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("v2_model_project", sa.Column("legacy_id", sa.String(80), nullable=True, comment="个人工作台原编号"))
    op.add_column("v2_model_project", sa.Column("ledger_category", sa.String(64), nullable=False, server_default="", comment="监测分类"))
    op.add_column("v2_model_project", sa.Column("monitor_cycle", sa.String(16), nullable=False, server_default="按需", comment="监测周期"))
    op.add_column("v2_model_project", sa.Column("cycle_note", sa.Text(), nullable=True, comment="周期说明"))
    op.add_column("v2_model_project", sa.Column("plan_detail", sa.Text(), nullable=True, comment="规划说明"))
    op.add_column("v2_model_project", sa.Column("code_backup", sa.Text(), nullable=True, comment="代码备份"))
    op.add_column("v2_model_project", sa.Column("code_note", sa.Text(), nullable=True, comment="代码说明"))
    op.add_column("v2_model_project", sa.Column("next_action", sa.String(1000), nullable=False, server_default="", comment="下一步动作"))
    op.add_column("v2_model_project", sa.Column("progress", sa.Integer(), nullable=False, server_default="0", comment="进度"))
    op.add_column("v2_model_project", sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0", comment="分类内排序"))
    op.create_index("uq_v2_model_project_legacy_id", "v2_model_project", ["legacy_id"], unique=True)
    op.create_index("ix_v2_model_project_ledger_category", "v2_model_project", ["ledger_category"])

    op.create_table(
        "v2_model_project_step",
        sa.Column("id", sa.String(36), primary_key=True, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.Column("project_id", sa.String(36), nullable=False, comment="模型项目ID"),
        sa.Column("legacy_id", sa.String(80), nullable=True, comment="个人工作台原编号"),
        sa.Column("title", sa.String(200), nullable=False, comment="步骤名称"),
        sa.Column("detail", sa.Text(), nullable=True, comment="步骤说明"),
        sa.Column("status", sa.String(16), nullable=False, comment="步骤状态"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0", comment="排序"),
        sa.Column("done_at", sa.DateTime(), nullable=True, comment="完成时间"),
        sa.ForeignKeyConstraint(["project_id"], ["v2_model_project.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("legacy_id", name="uq_v2_model_project_step_legacy_id"),
        comment="监测项目更新步骤",
    )
    op.create_index("ix_v2_model_project_step_project", "v2_model_project_step", ["project_id"])
    op.create_index("ix_v2_model_project_step_status", "v2_model_project_step", ["status"])

    op.create_table(
        "v2_model_project_execution",
        sa.Column("id", sa.String(36), primary_key=True, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.Column("project_id", sa.String(36), nullable=False, comment="模型项目ID"),
        sa.Column("legacy_id", sa.String(80), nullable=True, comment="个人工作台原编号"),
        sa.Column("executed_at", sa.DateTime(), nullable=False, comment="执行时间"),
        sa.Column("result", sa.String(16), nullable=False, comment="执行结果"),
        sa.Column("summary", sa.Text(), nullable=True, comment="执行摘要"),
        sa.Column("evidence_note", sa.Text(), nullable=True, comment="证据说明"),
        sa.ForeignKeyConstraint(["project_id"], ["v2_model_project.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("legacy_id", name="uq_v2_model_project_execution_legacy_id"),
        comment="监测项目执行记录",
    )
    op.create_index("ix_v2_model_project_execution_project", "v2_model_project_execution", ["project_id"])
    op.create_index("ix_v2_model_project_execution_time", "v2_model_project_execution", ["executed_at"])

    op.add_column("v2_data_requirement", sa.Column("project_id", sa.String(36), nullable=True, comment="关联监测项目ID"))
    op.add_column("v2_data_requirement", sa.Column("project_name", sa.String(255), nullable=False, server_default="", comment="关联监测项目名称"))
    op.add_column("v2_data_requirement", sa.Column("legacy_id", sa.String(80), nullable=True, comment="个人工作台原编号"))
    op.create_foreign_key("fk_v2_data_requirement_project", "v2_data_requirement", "v2_model_project", ["project_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_v2_data_requirement_project_id", "v2_data_requirement", ["project_id"])
    op.create_index("uq_v2_data_requirement_legacy_id", "v2_data_requirement", ["legacy_id"], unique=True)


def downgrade():
    op.drop_index("uq_v2_data_requirement_legacy_id", table_name="v2_data_requirement")
    op.drop_index("ix_v2_data_requirement_project_id", table_name="v2_data_requirement")
    op.drop_constraint("fk_v2_data_requirement_project", "v2_data_requirement", type_="foreignkey")
    op.drop_column("v2_data_requirement", "legacy_id")
    op.drop_column("v2_data_requirement", "project_name")
    op.drop_column("v2_data_requirement", "project_id")
    op.drop_table("v2_model_project_execution")
    op.drop_table("v2_model_project_step")
    op.drop_index("ix_v2_model_project_ledger_category", table_name="v2_model_project")
    op.drop_index("uq_v2_model_project_legacy_id", table_name="v2_model_project")
    for column in ("sort_order", "progress", "next_action", "code_note", "code_backup", "plan_detail", "cycle_note", "monitor_cycle", "ledger_category", "legacy_id"):
        op.drop_column("v2_model_project", column)
