"""Persist report export and tool operation tasks.

Revision ID: b2d4f6a8c013
Revises: a1c3e5f7b902
"""

from alembic import op
import sqlalchemy as sa


revision = "b2d4f6a8c013"
down_revision = "a1c3e5f7b902"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "v2_ops_operation_task",
        sa.Column("id", sa.String(36), primary_key=True, comment="主键ID"),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("v2_sys_user.id", ondelete="CASCADE"), nullable=False, comment="用户ID"),
        sa.Column("domain", sa.String(16), nullable=False, comment="任务域 report/tool"),
        sa.Column("code", sa.String(64), nullable=False, comment="任务编号"),
        sa.Column("resource_id", sa.String(64), nullable=False, comment="报表或工具编码"),
        sa.Column("name", sa.String(255), nullable=False, comment="任务名称"),
        sa.Column("kind", sa.String(32), nullable=False, comment="任务类型"),
        sa.Column("format", sa.String(16), nullable=False, server_default="", comment="导出格式"),
        sa.Column("status", sa.String(24), nullable=False, comment="状态"),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0", comment="进度"),
        sa.Column("total", sa.Integer(), nullable=False, server_default="0", comment="工具任务总量"),
        sa.Column("completed", sa.Integer(), nullable=False, server_default="0", comment="工具任务完成量"),
        sa.Column("filters_json", sa.JSON(), nullable=False, comment="筛选条件"),
        sa.Column("requested_at", sa.DateTime(), nullable=False, comment="发起时间"),
        sa.Column("finished_at", sa.DateTime(), nullable=True, comment="结束时间"),
        sa.Column("retention_until", sa.DateTime(), nullable=True, comment="结果保留截止"),
        sa.Column("operator_name", sa.String(128), nullable=False, comment="操作人"),
        sa.Column("error", sa.String(1000), nullable=False, server_default="", comment="错误信息"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
        sa.UniqueConstraint("code", name="uq_v2_ops_operation_task_code"),
        comment="审监报表导出与工具运行任务",
    )
    op.create_index("ix_v2_ops_operation_task_user_id", "v2_ops_operation_task", ["user_id"])
    op.create_index("ix_v2_ops_operation_task_domain", "v2_ops_operation_task", ["domain"])
    op.create_index("ix_v2_ops_operation_task_resource_id", "v2_ops_operation_task", ["resource_id"])
    op.create_index("ix_v2_ops_operation_task_status", "v2_ops_operation_task", ["status"])
    op.create_index("ix_v2_ops_operation_task_code", "v2_ops_operation_task", ["code"])


def downgrade():
    op.drop_index("ix_v2_ops_operation_task_code", table_name="v2_ops_operation_task")
    op.drop_index("ix_v2_ops_operation_task_status", table_name="v2_ops_operation_task")
    op.drop_index("ix_v2_ops_operation_task_resource_id", table_name="v2_ops_operation_task")
    op.drop_index("ix_v2_ops_operation_task_domain", table_name="v2_ops_operation_task")
    op.drop_index("ix_v2_ops_operation_task_user_id", table_name="v2_ops_operation_task")
    op.drop_table("v2_ops_operation_task")
