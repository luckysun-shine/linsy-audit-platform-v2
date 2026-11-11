"""Enable online audit and supervision workflow records.

Revision ID: e05b7c3d9f42
Revises: d94f6a2b8c31
"""

from alembic import op
import sqlalchemy as sa


revision = "e05b7c3d9f42"
down_revision = "d94f6a2b8c31"
branch_labels = None
depends_on = None


def _timestamps():
    return (
        sa.Column("id", sa.String(36), primary_key=True, comment="主键ID"),
        sa.Column("created_at", sa.DateTime(), nullable=False, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, comment="更新时间"),
    )


def upgrade():
    for table in ("v2_audit_project", "v2_audit_issue", "v2_audit_rectification", "v2_supervision_case"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column("source_import_batch_id", existing_type=sa.String(36), nullable=True)
            batch.alter_column("source_import_row_id", existing_type=sa.String(36), nullable=True)

    op.create_table(
        "v2_audit_rectification_progress", *_timestamps(),
        sa.Column("task_id", sa.String(36), nullable=False, comment="整改任务ID"),
        sa.Column("task_code", sa.String(64), nullable=False, comment="整改任务编码"),
        sa.Column("content", sa.Text(), nullable=False, comment="进展内容"),
        sa.Column("attachments_json", sa.JSON(), nullable=False, comment="关联附件JSON"),
        sa.Column("operator_id", sa.String(36), nullable=False, comment="操作人ID"),
        sa.Column("operator_name", sa.String(255), nullable=False, comment="操作人姓名"),
        sa.ForeignKeyConstraint(["task_id"], ["v2_audit_rectification.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["operator_id"], ["v2_sys_user.id"]),
        comment="审计整改进展记录",
    )
    op.create_index("ix_v2_audit_progress_task_id", "v2_audit_rectification_progress", ["task_id"])
    op.create_index("ix_v2_audit_progress_task_code", "v2_audit_rectification_progress", ["task_code"])

    op.create_table(
        "v2_supervision_case_timeline", *_timestamps(),
        sa.Column("case_id", sa.String(36), nullable=False, comment="监察案件ID"),
        sa.Column("case_code", sa.String(64), nullable=False, comment="监察案件编码"),
        sa.Column("event_type", sa.String(64), nullable=False, comment="事件类型"),
        sa.Column("title", sa.String(255), nullable=False, comment="事件标题"),
        sa.Column("content", sa.Text(), nullable=False, comment="事件内容"),
        sa.Column("attachment_count", sa.Integer(), nullable=False, server_default="0", comment="附件数量"),
        sa.Column("operator_id", sa.String(36), nullable=False, comment="操作人ID"),
        sa.Column("operator_name", sa.String(255), nullable=False, comment="操作人姓名"),
        sa.ForeignKeyConstraint(["case_id"], ["v2_supervision_case.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["operator_id"], ["v2_sys_user.id"]),
        comment="监察案件办理时间线",
    )
    op.create_index("ix_v2_case_timeline_case_id", "v2_supervision_case_timeline", ["case_id"])
    op.create_index("ix_v2_case_timeline_case_code", "v2_supervision_case_timeline", ["case_code"])
    op.create_index("ix_v2_case_timeline_event_type", "v2_supervision_case_timeline", ["event_type"])

    with op.batch_alter_table("v2_biz_attachment") as batch:
        batch.add_column(sa.Column("category", sa.String(64), nullable=False, server_default="其他材料", comment="附件分类"))
        batch.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="1", comment="版本号"))
        batch.add_column(sa.Column("parent_id", sa.String(36), nullable=True, comment="上一版本附件ID"))
        batch.add_column(sa.Column("metadata_json", sa.JSON(), nullable=False, server_default=sa.text("('{}')"), comment="附件扩展信息JSON"))
        batch.create_foreign_key("fk_v2_attachment_parent", "v2_biz_attachment", ["parent_id"], ["id"])
        batch.create_index("ix_v2_biz_attachment_category", ["category"])
        batch.create_index("ix_v2_biz_attachment_parent_id", ["parent_id"])


def downgrade():
    with op.batch_alter_table("v2_biz_attachment") as batch:
        batch.drop_index("ix_v2_biz_attachment_parent_id")
        batch.drop_index("ix_v2_biz_attachment_category")
        batch.drop_constraint("fk_v2_attachment_parent", type_="foreignkey")
        batch.drop_column("metadata_json")
        batch.drop_column("parent_id")
        batch.drop_column("version")
        batch.drop_column("category")
    op.drop_table("v2_supervision_case_timeline")
    op.drop_table("v2_audit_rectification_progress")
    for table in ("v2_audit_project", "v2_audit_issue", "v2_audit_rectification", "v2_supervision_case"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column("source_import_batch_id", existing_type=sa.String(36), nullable=False)
            batch.alter_column("source_import_row_id", existing_type=sa.String(36), nullable=False)
