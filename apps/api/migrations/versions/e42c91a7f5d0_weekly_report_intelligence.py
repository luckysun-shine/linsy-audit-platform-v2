"""weekly report intelligence

Revision ID: e42c91a7f5d0
Revises: d13a84c90ef2
Create Date: 2026-11-09
"""
from alembic import op
import sqlalchemy as sa

revision = "e42c91a7f5d0"
down_revision = "d13a84c90ef2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("v2_mgmt_weekly_mail_setting",
        sa.Column("owner_id", sa.String(36), nullable=False), sa.Column("mail_host", sa.String(255), nullable=False),
        sa.Column("mail_port", sa.Integer(), nullable=False), sa.Column("mail_security", sa.String(16), nullable=False),
        sa.Column("mail_account", sa.String(255), nullable=False), sa.Column("mail_password_payload", sa.Text()),
        sa.Column("mail_folder", sa.String(255), nullable=False), sa.Column("include_sent", sa.Boolean(), nullable=False),
        sa.Column("subject_keywords", sa.String(1000), nullable=False), sa.Column("sync_limit", sa.Integer(), nullable=False),
        sa.Column("ai_base_url", sa.String(1000), nullable=False), sa.Column("ai_model", sa.String(255), nullable=False),
        sa.Column("ai_key_payload", sa.Text()), sa.Column("ai_timeout", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False), sa.Column("last_tested_at", sa.DateTime()),
        sa.Column("last_synced_at", sa.DateTime()), sa.Column("id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_id", name="uq_v2_mgmt_weekly_mail_setting_owner"))
    op.create_index("ix_v2_mgmt_weekly_mail_setting_owner_id", "v2_mgmt_weekly_mail_setting", ["owner_id"])
    op.create_index("ix_v2_mgmt_weekly_mail_setting_status", "v2_mgmt_weekly_mail_setting", ["status"])

    op.create_table("v2_mgmt_weekly_sync_batch",
        sa.Column("setting_id", sa.String(36), nullable=False), sa.Column("status", sa.String(24), nullable=False),
        sa.Column("scanned_count", sa.Integer(), nullable=False), sa.Column("matched_count", sa.Integer(), nullable=False),
        sa.Column("created_count", sa.Integer(), nullable=False), sa.Column("updated_count", sa.Integer(), nullable=False),
        sa.Column("folders_json", sa.JSON(), nullable=False), sa.Column("warnings_json", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text()), sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime()), sa.Column("created_by", sa.String(36), nullable=False),
        sa.Column("id", sa.String(36), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["setting_id"], ["v2_mgmt_weekly_mail_setting.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"))
    op.create_index("ix_v2_mgmt_weekly_sync_batch_setting_id", "v2_mgmt_weekly_sync_batch", ["setting_id"])
    op.create_index("ix_v2_mgmt_weekly_sync_batch_status", "v2_mgmt_weekly_sync_batch", ["status"])

    op.create_table("v2_mgmt_weekly_report",
        sa.Column("message_key", sa.String(500), nullable=False), sa.Column("week_label", sa.String(32), nullable=False),
        sa.Column("department", sa.String(128), nullable=False), sa.Column("sender", sa.String(255), nullable=False),
        sa.Column("sender_email", sa.String(255)), sa.Column("recipients_json", sa.JSON(), nullable=False),
        sa.Column("received_label", sa.String(64), nullable=False), sa.Column("subject", sa.String(1000), nullable=False),
        sa.Column("folder", sa.String(500), nullable=False), sa.Column("folder_label", sa.String(255), nullable=False),
        sa.Column("direction", sa.String(16), nullable=False), sa.Column("body", sa.Text()), sa.Column("body_html", sa.Text()),
        sa.Column("attachments_json", sa.JSON(), nullable=False), sa.Column("summary", sa.Text()),
        sa.Column("metrics_json", sa.JSON(), nullable=False), sa.Column("completed_json", sa.JSON(), nullable=False),
        sa.Column("next_plan_json", sa.JSON(), nullable=False), sa.Column("risks_json", sa.JSON(), nullable=False),
        sa.Column("coordination_json", sa.JSON(), nullable=False), sa.Column("risk_count", sa.Integer(), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False), sa.Column("analysis_source", sa.String(16), nullable=False),
        sa.Column("analysis_model", sa.String(255)), sa.Column("review_status", sa.String(24), nullable=False),
        sa.Column("reviewed_by", sa.String(36)), sa.Column("reviewed_at", sa.DateTime()),
        sa.Column("version", sa.Integer(), nullable=False), sa.Column("sync_batch_id", sa.String(36), nullable=False),
        sa.Column("deleted_at", sa.DateTime()), sa.Column("id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["reviewed_by"], ["v2_sys_user.id"]),
        sa.ForeignKeyConstraint(["sync_batch_id"], ["v2_mgmt_weekly_sync_batch.id"]),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("message_key", name="uq_v2_mgmt_weekly_report_message_key"))
    for column in ("message_key", "week_label", "department", "sender_email", "direction", "risk_level", "review_status", "sync_batch_id"):
        op.create_index(f"ix_v2_mgmt_weekly_report_{column}", "v2_mgmt_weekly_report", [column])

    op.create_table("v2_mgmt_weekly_analysis_revision",
        sa.Column("report_id", sa.String(36), nullable=False), sa.Column("revision_no", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(24), nullable=False), sa.Column("model", sa.String(255)),
        sa.Column("result_json", sa.JSON(), nullable=False), sa.Column("created_by", sa.String(36), nullable=False),
        sa.Column("id", sa.String(36), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["report_id"], ["v2_mgmt_weekly_report.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["v2_sys_user.id"]), sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("report_id", "revision_no", name="uq_v2_weekly_analysis_revision"))
    op.create_index("ix_v2_mgmt_weekly_analysis_revision_report_id", "v2_mgmt_weekly_analysis_revision", ["report_id"])


def downgrade():
    op.drop_table("v2_mgmt_weekly_analysis_revision")
    op.drop_table("v2_mgmt_weekly_report")
    op.drop_table("v2_mgmt_weekly_sync_batch")
    op.drop_table("v2_mgmt_weekly_mail_setting")
