"""add Chinese comments for all V2 tables and columns

Revision ID: c82a6d1f4e93
Revises: b71f9e3c4d20
"""

from alembic import op
import sqlalchemy as sa


revision = "c82a6d1f4e93"
down_revision = "b71f9e3c4d20"
branch_labels = None
depends_on = None


TABLE_COMMENTS = {
    "v2_alembic_version": "V2数据库结构迁移版本记录",
    "v2_sys_user": "系统用户账号主表",
    "v2_sys_role": "系统角色定义表",
    "v2_sys_permission": "系统功能权限定义表",
    "v2_sys_user_role": "用户与角色关联表",
    "v2_sys_role_permission": "角色与权限关联表",
    "v2_sys_data_scope": "用户数据权限范围表",
    "v2_sys_revoked_token": "已撤销登录令牌记录表",
    "v2_sys_async_task": "系统异步任务执行记录表",
    "v2_sys_dictionary": "系统基础数据字典表",
    "v2_sys_parameter": "系统参数当前版本表",
    "v2_sys_parameter_revision": "系统参数变更历史表",
    "v2_biz_attachment": "业务附件元数据及存储索引表",
    "v2_biz_operation_log": "业务操作审计日志表",
    "v2_sys_import_batch": "Excel导入批次主表",
    "v2_sys_import_row": "Excel导入逐行解析明细表",
    "v2_risk_position_version": "岗位风险配置版本表",
    "v2_risk_position_dimension": "岗位风险评估维度表",
    "v2_risk_position_rule": "岗位风险等级判定规则表",
    "v2_risk_position_source_record": "岗位风险评估导入来源记录表",
    "v2_mgmt_metric_definition": "部门管理台账指标定义表",
    "v2_mgmt_metric_month_value": "部门管理台账指标月度数据表",
    "v2_mgmt_work_detail": "部门管理工作明细表",
    "v2_mgmt_consultation": "咨询类工作登记台账",
    "v2_mgmt_monthly_plan": "部门月度计划主表",
    "v2_mgmt_plan_progress": "月度计划进展留痕表",
    "v2_mgmt_weekly_mail_setting": "部门周报邮箱及AI分析配置表",
    "v2_mgmt_weekly_sync_batch": "部门周报邮件同步批次表",
    "v2_mgmt_weekly_report": "部门周报邮件及结构化分析表",
    "v2_mgmt_weekly_analysis_revision": "部门周报分析版本历史表",
    "v2_model_project": "模型和监测项目台账主表",
    "v2_model_dependency_step": "模型底表及存储过程执行步骤表",
    "v2_model_sql_version": "模型逻辑SQL版本表",
    "v2_model_run_record": "模型项目运行记录表",
    "v2_model_project_revision": "模型项目主档变更历史表",
    "v2_data_requirement": "数据分析需求台账主表",
    "v2_data_requirement_delivery": "数据需求交付节点表",
    "v2_data_requirement_revision": "数据需求变更历史表",
    "v2_audit_project": "审计项目主档表",
    "v2_audit_issue": "审计发现问题明细表",
    "v2_audit_rectification": "审计整改任务台账",
    "v2_supervision_case": "监察案件聚合档案表",
}


COLUMN_COMMENTS = {
    "id": "主键ID", "created_at": "创建时间", "updated_at": "最后更新时间",
    "created_by": "创建人用户ID", "updated_by": "最后更新人用户ID", "deleted_at": "逻辑删除时间",
    "code": "业务编码", "name": "名称", "title": "标题", "status": "业务状态", "description": "说明",
    "version": "版本号", "revision_no": "修订版本号", "sequence_no": "顺序号", "sort_order": "排序序号",
    "source": "来源", "source_id": "来源系统记录ID", "source_system": "来源系统",
    "source_json": "源数据JSON", "raw_json": "原始数据JSON", "snapshot_json": "版本快照JSON",
    "result_json": "结果JSON", "payload_json": "任务请求参数JSON", "context_json": "业务上下文JSON",
    "summary_json": "汇总结果JSON", "extra_json": "扩展信息JSON", "errors_json": "校验错误JSON",
    "detail_json": "操作详情JSON", "mapping_json": "字段映射JSON", "warnings_json": "警告信息JSON",
    "enabled": "是否启用", "year": "所属年度", "month": "所属月份", "department": "所属或涉及部门",
    "owner": "负责人", "members": "项目成员", "notes": "备注", "summary": "摘要",
    "priority": "优先级", "progress": "完成进度百分比", "action": "操作动作", "message": "执行消息",
    "error_message": "错误信息", "failure_message": "失败原因", "change_note": "变更说明",
    "completed_at": "完成时间", "started_at": "开始时间", "finished_at": "结束时间",
    "due_date": "计划完成日期", "completed_date": "实际完成日期", "expected_date": "期望完成日期",
    "planned_at": "计划日期", "published_at": "发布时间", "reviewed_at": "审核时间",
    "creator_id": "创建人用户ID", "owner_id": "所属用户ID", "actor_id": "操作人用户ID",
    "user_id": "用户ID", "role_id": "角色ID", "permission_id": "权限ID",
    "username": "登录账号", "employee_no": "员工工号", "password_hash": "登录密码哈希",
    "email": "电子邮箱", "phone": "联系电话", "department_id": "部门主数据ID",
    "failed_login_count": "连续登录失败次数", "locked_until": "账号锁定截止时间", "last_login_at": "最后登录时间",
    "module": "所属功能模块", "scope_type": "数据范围类型", "scope_value": "数据范围值",
    "jti": "JWT令牌唯一标识", "expires_at": "令牌过期时间", "revoked_at": "令牌撤销时间",
    "business_type": "关联业务类型", "business_id": "关联业务记录ID", "original_name": "原始文件名",
    "storage_key": "文件存储键", "mime_type": "文件MIME类型", "size": "文件大小（字节）",
    "sha256": "文件SHA256摘要", "uploader_id": "上传人用户ID", "resource_type": "操作资源类型",
    "resource_id": "操作资源ID", "trace_id": "请求链路追踪ID", "ip_address": "操作来源IP地址",
    "task_type": "异步任务类型", "dict_type": "字典类型", "label": "显示名称", "value": "字典值",
    "parent_code": "上级字典编码", "key": "参数键", "group_code": "参数分组编码",
    "value_payload": "参数值载荷", "value_type": "参数值类型", "encrypted": "参数值是否加密",
    "parameter_id": "系统参数ID", "changed_by": "参数变更人用户ID",
    "template_code": "导入模板编码", "template_version": "导入模板版本", "sheet_name": "来源工作表名称",
    "header_row": "表头所在行", "file_sha256": "导入文件SHA256摘要", "attachment_id": "源文件附件ID",
    "total_count": "总记录数", "valid_count": "校验通过记录数", "error_count": "错误记录数",
    "committed_by": "确认入库人用户ID", "committed_at": "确认入库时间",
    "rolled_back_by": "批次回滚人用户ID", "rolled_back_at": "批次回滚时间",
    "batch_id": "导入批次ID", "row_number": "源文件行号", "normalized_json": "标准化数据JSON",
    "target_id": "入库后的目标记录ID", "import_row_id": "导入明细行ID",
    "version_id": "配置版本ID", "version_code": "配置版本编码", "source_version_id": "复制来源版本ID",
    "published_by": "发布人用户ID", "publish_note": "发布说明", "category": "业务分类",
    "dimension_codes": "适用评估维度编码JSON", "high_count": "高风险维度数量阈值",
    "high_medium_count": "高风险中等级数量阈值", "medium_count": "中风险维度数量阈值",
    "medium_medium_count": "中风险中等级数量阈值", "employee_name": "员工姓名",
    "position_name": "岗位名称", "dimension_json": "评估维度数据JSON", "evaluation_json": "评估结果JSON",
    "annual_target": "年度目标值", "unit": "计量单位", "aggregation": "汇总计算方式",
    "metric_id": "指标定义ID", "actual_value": "月度实际值", "annual_cumulative": "年度累计值",
    "completion_rate": "目标完成率", "work_type": "工作类型", "work_date": "工作日期",
    "content": "工作内容", "result": "工作成果", "risk_level": "风险等级",
    "related_project": "关联项目", "consultation_type": "咨询类型", "request_department": "需求部门",
    "requester": "需求人员", "received_date": "接收日期", "response_date": "反馈日期",
    "response_content": "反馈内容", "handler": "经办人", "is_major": "是否重大事项",
    "plan_month": "计划月份", "plan_type": "计划类别", "plan_content": "计划内容",
    "target_result": "目标成果", "responsible_person": "责任人", "collaborators": "协同人员",
    "weight": "计划权重", "start_date": "开始日期", "end_date": "结束日期", "actual_result": "实际成果",
    "plan_id": "月度计划ID", "progress_date": "进展日期", "progress_content": "进展内容",
    "progress_value": "本次更新后的进度", "risk_and_support": "风险及所需支持",
    "mail_host": "IMAP邮件服务器", "mail_port": "IMAP服务端口", "mail_security": "邮件连接安全方式",
    "mail_account": "邮箱账号", "mail_password_payload": "加密后的邮箱密码或授权码", "mail_folder": "默认同步文件夹",
    "include_sent": "是否同步已发送邮件", "subject_keywords": "周报主题匹配关键词", "sync_limit": "单次同步邮件上限",
    "ai_base_url": "AI模型API基础地址", "ai_model": "AI模型名称", "ai_key_payload": "加密后的AI接口密钥",
    "ai_timeout": "AI分析超时时间（秒）", "last_tested_at": "邮箱最后测试时间", "last_synced_at": "邮箱最后同步时间",
    "setting_id": "周报邮箱配置ID", "scanned_count": "扫描邮件数量", "matched_count": "匹配邮件数量",
    "created_count": "新增周报数量", "updated_count": "更新周报数量", "folders_json": "本次扫描文件夹JSON",
    "message_key": "邮件唯一标识", "week_label": "周次标签", "sender": "发件人名称", "sender_email": "发件人邮箱",
    "recipients_json": "收件人列表JSON", "received_label": "收发时间显示值", "subject": "邮件主题",
    "folder": "邮件所在文件夹", "folder_label": "文件夹显示名称", "direction": "邮件方向",
    "body": "邮件纯文本正文", "body_html": "邮件HTML原文", "attachments_json": "邮件附件列表JSON",
    "metrics_json": "周报指标数据JSON", "completed_json": "本周完成事项JSON", "next_plan_json": "下周计划JSON",
    "risks_json": "风险及管理关注事项JSON", "coordination_json": "需协调或决策事项JSON", "risk_count": "识别风险数量",
    "analysis_source": "分析来源", "analysis_model": "分析使用的AI模型", "review_status": "分析审核状态",
    "reviewed_by": "审核人用户ID", "sync_batch_id": "邮件同步批次ID", "report_id": "周报记录ID",
    "model": "分析模型名称", "project_id": "项目ID", "project_code": "项目编码", "project_name": "项目名称",
    "project_type": "项目类型", "level": "项目等级", "departments": "覆盖部门", "planned_end_date": "计划结项日期",
    "direct_recovery": "实际直接挽损金额", "cost_recovery": "实际降本挽损金额",
    "auditor": "审计人员", "risk_l1": "一级风险类型", "risk_l2": "二级风险类型", "risk_l3": "三级风险类型",
    "department_l1": "涉及一级部门", "department_l2": "涉及二级部门", "detail": "详细内容",
    "found_at": "问题发现日期", "loss_amount": "损失或不利影响金额", "recoverable_amount": "预计可挽损金额",
    "rectification_type": "整改类型", "completion_note": "整改完成情况说明", "issue_codes_json": "关联问题编码JSON",
    "urgency": "紧急程度", "expected_direct_recovery": "预计直接挽损金额", "expected_cost_recovery": "预计降本挽损金额",
    "actual_direct_recovery": "实际直接挽损金额", "actual_cost_recovery": "实际降本挽损金额",
    "recovery_period": "挽损归属月份", "monthly_recovery": "本月挽损金额",
    "source_import_batch_id": "来源导入批次ID", "source_import_row_id": "来源导入明细ID",
    "nature": "案件性质", "case_type": "案件类型", "investigation_line": "调查业务条线", "lead": "案件主办人",
    "assistants": "案件协办人", "accepted_at": "案件受理日期", "closed_at": "内部结案日期",
    "has_risk": "是否识别出风险", "source_detail": "案件来源详情", "conclusion": "调查结论", "suggestion": "监察建议",
    "penalty_amount": "处罚金额", "recovery_amount": "挽损金额", "cost_reduction_amount": "降本金额",
    "direct_people": "直接处罚人数", "accountability_people": "追责人数", "objects_json": "调查对象明细JSON",
    "penalties_json": "处罚记录JSON", "documents_json": "流程单据及附件索引JSON", "activities_json": "案件办理动态JSON",
    "raw_header_json": "案件首行原始数据JSON", "data_scope": "需求数据范围", "requested_on": "需求日期",
    "assignee": "需求负责人", "current_sql": "当前需求逻辑SQL", "delivery_result": "交付结果说明",
    "acceptance_note": "业务验收说明", "block_reason": "阻塞原因", "requirement_id": "数据需求ID",
    "delivery_type": "交付类型", "sql_version": "SQL版本号", "sql_code": "交付SQL代码", "result_note": "交付结果说明",
    "trigger_type": "运行触发方式", "duration_seconds": "运行耗时（秒）", "processed_rows": "处理数据行数",
    "operator_name": "执行人名称", "log_text": "执行日志", "dependency_type": "依赖步骤类型",
    "object_name": "依赖对象名称", "execution_order": "执行顺序", "execution_sql": "执行语句",
    "current_version": "当前逻辑版本号", "logic_description": "模型逻辑说明", "run_cycle": "运行周期",
    "schedule_expression": "调度表达式", "maintainer": "维护人", "business_owner": "业务负责人",
    "monitoring_scope": "监测范围", "bottom_tables": "依赖底表说明", "stored_procedures": "存储过程说明",
    "version_num": "当前数据库迁移版本号", "period": "数据归属期间", "plan_value": "月度计划值",
    "note": "补充说明", "detail_type": "工作明细类型", "business_code": "业务记录编码",
    "occurred_on": "事项发生日期", "closed_on": "事项关闭日期", "amount": "事项涉及金额",
    "data_json": "工作明细扩展数据JSON", "registration_code": "咨询登记编码",
    "handling_opinion": "咨询处理意见", "primary_project": "一级重点项目", "secondary_plan": "二级工作计划",
    "deliverable": "计划交付成果", "actual_completion_date": "实际完成日期", "support_needed": "所需支持事项",
    "source_plan_id": "复制来源计划ID", "review_no": "计划评审序号", "risk_note": "计划风险说明",
    "recorded_by": "进展记录人用户ID", "business_domain": "模型所属业务领域", "semantic_version": "模型语义版本号",
    "cron_expression": "定时调度Cron表达式", "schedule_window": "允许运行时间窗口", "schedule_enabled": "是否启用定时调度",
    "retry_enabled": "失败后是否自动重试", "retry_count": "失败重试次数", "timeout_minutes": "运行超时时间（分钟）",
    "alert_owners": "告警接收人", "last_run_at": "最后运行时间", "next_run_at": "下次计划运行时间",
    "health_note": "模型健康状态说明", "model_logic": "模型业务逻辑说明", "input_scope": "输入数据范围",
    "rules_json": "模型规则配置JSON", "output_description": "模型输出结果说明", "update_order": "模型更新执行顺序",
    "validation_rule": "运行结果校验规则", "parameters_json": "模型运行参数JSON", "output_location": "结果输出位置",
    "maintenance_note": "模型维护说明", "required": "是否为必执行步骤", "version_no": "SQL逻辑版本号",
    "run_code": "模型运行批次编码", "sql_version_id": "本次运行使用的SQL版本ID",
}


TOKEN_LABELS = {
    "id": "ID", "no": "序号", "json": "JSON", "at": "时间", "date": "日期", "time": "时间",
    "code": "编码", "name": "名称", "type": "类型", "count": "数量", "amount": "金额", "rate": "比率",
    "flag": "标记", "is": "是否", "has": "是否", "source": "来源", "target": "目标", "current": "当前",
    "actual": "实际", "expected": "预计", "planned": "计划", "annual": "年度", "monthly": "月度",
    "project": "项目", "requirement": "需求", "delivery": "交付", "revision": "修订", "record": "记录",
    "operator": "操作人", "review": "审核", "publish": "发布", "folder": "文件夹", "account": "账号",
    "row": "行", "column": "列", "value": "值", "text": "文本", "note": "说明", "reason": "原因",
}


def _column_comment(table_name: str, column_name: str) -> str:
    specific = COLUMN_COMMENTS.get(column_name)
    if specific:
        return specific
    words = [TOKEN_LABELS.get(part, part.upper()) for part in column_name.split("_")]
    return f"{TABLE_COMMENTS[table_name]}：{''.join(words)}"


def _apply_column_comments(table_name: str, remove: bool = False) -> None:
    bind = op.get_bind()
    columns = sa.inspect(bind).get_columns(table_name)
    for column in columns:
        kwargs = {
            "existing_type": column["type"],
            "existing_nullable": column["nullable"],
            "existing_server_default": column.get("default"),
            "existing_comment": column.get("comment"),
            "comment": None if remove else _column_comment(table_name, column["name"]),
        }
        if column.get("autoincrement") is not None:
            kwargs["existing_autoincrement"] = column.get("autoincrement")
        op.alter_column(table_name, column["name"], **kwargs)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    for table_name, comment in TABLE_COMMENTS.items():
        if table_name not in existing_tables:
            continue
        current = inspector.get_table_comment(table_name).get("text")
        op.create_table_comment(table_name, comment, existing_comment=current)
        _apply_column_comments(table_name)


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    for table_name, comment in reversed(list(TABLE_COMMENTS.items())):
        if table_name not in existing_tables:
            continue
        _apply_column_comments(table_name, remove=True)
        op.drop_table_comment(table_name, existing_comment=comment)
