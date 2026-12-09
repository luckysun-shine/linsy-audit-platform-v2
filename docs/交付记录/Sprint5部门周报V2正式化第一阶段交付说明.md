# Sprint 5 部门周报 V2 正式化第一阶段交付说明

## 1. 阶段目标

将部门周报从“旧后端即时读取、前端内存展示”的测试流程迁入 V2 正式数据体系，形成邮箱配置、同步批次、邮件原文、结构化分析、分析版本和人工复核的可追溯闭环。

继续沿用旧项目数据库连接，不修改旧表。本阶段只新增 `v2_` 前缀表。

## 2. 已交付能力

### 2.1 邮箱与 AI 设置

- 每个用户可保存一套周报邮箱和 AI 模型设置。
- 邮箱授权码及 AI API Key 使用后端加密服务保存，接口和页面不回显明文。
- 支持 IMAP SSL/STARTTLS、收件箱、已发送邮件、主题关键词和同步数量配置。
- 支持 OpenAI 兼容模型地址、模型名称和超时时间配置。
- 邮箱连接测试保持只读，不移动、删除或标记邮件。

### 2.2 邮件同步与正式入库

- 复用并迁入旧项目已经验证的 IMAP、HTML、纯文本、表格和附件解析能力。
- 自动同步收件箱和已发送文件夹，并按 Message-ID 去重。
- 重复同步更新原邮件，不重复生成周报记录。
- 保存同步批次、扫描数量、匹配数量、新增/更新数量、文件夹统计、警告和失败信息。
- 已覆盖“数字化支持组”“数智化支持组”等部门别名识别。

### 2.3 AI 结构化分析

- 支持单封重新分析。
- 支持当前筛选结果一次性批量分析；逐封提交并分别记录成功与失败，避免只完成第一封。
- 继续使用经过验证的 JSON 提取、格式修复、Python 字典兼容和二次格式修复机制。
- 固定提取管理摘要、关键指标、本周完成、下周计划、风险与管理关注、需协调/决策事项。
- 每次 AI 或人工更新均新增分析版本，不覆盖历史分析记录。

### 2.4 人工复核

- 页面增加“确认分析”入口。
- 后端支持部门修正、结构化内容修正、通过/驳回及乐观锁校验。
- 记录复核人、复核时间、分析来源和完整版本结果。

## 3. 新增数据表

| 表名 | 用途 |
|---|---|
| `v2_mgmt_weekly_mail_setting` | 加密保存用户邮箱与 AI 模型设置 |
| `v2_mgmt_weekly_sync_batch` | 保存同步执行过程和结果 |
| `v2_mgmt_weekly_report` | 保存邮件原文、元数据和当前分析结果 |
| `v2_mgmt_weekly_analysis_revision` | 保存每次 AI/人工分析版本 |

迁移版本：`e42c91a7f5d0_weekly_report_intelligence.py`。

## 4. 权限与接口

新增权限：

- `management:weekly:read`
- `management:weekly:write`

主要接口：

- `GET/PUT /api/v2/weekly-reports/settings`
- `POST /api/v2/weekly-reports/connection-test`
- `POST /api/v2/weekly-reports/sync`
- `GET /api/v2/weekly-reports`
- `GET /api/v2/weekly-reports/summary`
- `POST /api/v2/weekly-reports/ai-test`
- `POST /api/v2/weekly-reports/<id>/analyze`
- `POST /api/v2/weekly-reports/analyze-batch`
- `PUT /api/v2/weekly-reports/<id>/review`
- `GET /api/v2/weekly-reports/<id>/revisions`

## 5. 验证结果

- 新增周报自动化测试 4 项通过。
- 后端全量自动化测试 40 项全部通过。
- 覆盖敏感配置加密、两封邮件批量分析、重复同步去重、同步批次、人工复核版本和部门别名。
- Alembic 完成全链升级、降级至上一版本、再次升级验证。
- 前端 TypeScript 类型检查通过。
- 前端生产构建通过。
- UI 基线检查通过。

## 6. 后续工作

Sprint 5 下一批进入模型项目台账正式化：建设模型项目、SQL 版本、数据依赖、执行步骤、运行周期、执行记录和数据需求台账，移除模型页面 `localStorage`。之后将部门台账、咨询台账、月度计划和部门周报汇总接入管理看板聚合接口。
