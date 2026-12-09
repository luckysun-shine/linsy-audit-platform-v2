# Sprint 6 审计业务基础闭环完整交付说明

版本：2026-11-09  
交付范围：审计项目、审计问题、整改任务、挽损成果、证据附件与 Excel 迁移预检  
数据策略：继续使用旧项目数据库；本阶段不创建 V2 表、不执行迁移、不写入旧库

## 1. 本次完成结果

Sprint 6 的迁移前业务闭环已经完整实现，可用于页面与流程验收：

1. 审计项目：列表、详情、五步立项向导、在线编辑预览、成员与组织范围、项目结项阻塞检查。
2. 审计问题：30 秒快速登记、详细字段补齐、风险分类与金额校验、问题确认、问题生成整改任务。
3. 整改任务：四列看板、开始整改、申请完成、审计复核、退回整改、延期、进度时间线和跨状态批量处理。
4. 挽损成果：直接挽损/降本挽损登记、业务确认、审计复核、退回补充、月度统计和证据关联。
5. 证据附件：项目、问题、整改、挽损四类对象的附件预检，支持类型、大小、摘要校验和版本关系预览。
6. Excel 迁移：项目、问题、整改三表识别，字段别名映射、逐行校验、重复编号、跨表关联、错误 CSV 和迁移确认单。
7. 权限与范围：写操作统一要求 `audit:workspace:write`，工作台按账号权限返回全量或本人范围。

## 2. 核心业务状态

### 2.1 问题

`待完善 → 已确认 → 整改中 → 已关闭`

快速登记只要求归属项目、风险等级、发现日期和问题概要；确认前补齐风险分类、责任部门、问题详情和金额口径。

### 2.2 整改任务

`待开始 → 进行中/已逾期 → 待复核 → 已完成`

- 申请完成、退回、延期均要求说明。
- 批量操作逐项校验，单项失败不阻断其他任务。
- 结项检查会同时检查未关闭问题和未完成整改。

### 2.3 挽损成果

`待业务确认 → 待审计复核 → 已确认`

审计复核前可退回业务补充；确认后记录确认日期。金额必须大于 0，月份统一为 `YYYY-MM`。

## 3. Excel 迁移边界

当前导入功能是迁移前预检，不是正式入库：

- 文件只在请求内存中解析，不保存源文件。
- 预检无错误后生成“待整体迁移”确认单。
- 确认单不产生数据库记录。
- 正式迁移时再根据旧数据库结构建立映射、备份、对账和回滚方案。

由于本轮工作区未提供原始《审计项目管理系统.xlsx》，字段识别基于已冻结的三表契约和常见中文表头别名；正式迁移前仍需使用原始样本做一次字段校准。

## 4. 附件安全与版本规则

- 支持 PDF、Word、Excel、PNG/JPG 和 ZIP 证据包。
- 单文件不超过 20 MB。
- 后端读取文件内容计算 SHA-256，不落盘。
- 新上传版本根据当前版本号递增，并记录父版本、上传人和时间。
- 正式存储接入时应增加病毒扫描、对象存储、下载鉴权和保留策略。

## 5. 本轮接口

- `GET /api/v2/audit/workspace`
- `POST /api/v2/audit/contracts/projects/validate`
- `POST /api/v2/audit/contracts/issues/quick`
- `POST /api/v2/audit/contracts/issues/{code}/confirm`
- `POST /api/v2/audit/contracts/issues/{code}/rectification`
- `POST /api/v2/audit/contracts/rectifications/{code}/transition`
- `POST /api/v2/audit/contracts/rectifications/batch-transition`
- `POST /api/v2/audit/contracts/rectifications/progress`
- `POST /api/v2/audit/contracts/recoveries/validate`
- `POST /api/v2/audit/contracts/recoveries/{code}/transition`
- `POST /api/v2/audit/contracts/attachments/preview`
- `POST /api/v2/audit/contracts/import-preflight`
- `POST /api/v2/audit/contracts/import-confirm`
- `GET /api/v2/audit/contracts/projects/{code}/closure-check`

所有新增/流转接口当前均返回 `persisted: false`，用于确认业务规则与页面交互。

## 6. 验收结果

- 后端全量测试：60 项通过。
- 前端 TypeScript 类型检查：通过。
- UI 设计基线检查：通过。
- 前端生产构建：通过。
- 构建存在 Vite 大包提示，不影响本轮功能验收；正式发布前应继续按路由拆包。

## 7. 正式迁移前置条件

1. 审计负责人确认项目、问题、整改和挽损字段与状态口径。
2. 提供原始审计 Excel 样本并完成真实数据预检。
3. 对旧数据库完成备份、字段映射、数据质量报告和回滚演练。
4. 确认附件存储位置、权限、保留期限和涉密规则。
5. 将当前会话预览服务替换为旧数据库适配层，再开放正式保存按钮。

