# Sprint 5 数据需求台账正式化交付说明

## 1. 交付结论

数据需求台账已由共享静态原型升级为独立业务模块，覆盖需求登记、受理开发、SQL 留痕、交付节点、业务验收、状态约束和变更历史。模块继续使用旧项目数据库，仅通过增量迁移新增 `v2_` 表，不修改旧表。

## 2. 数据结构

| 表 | 用途 |
| --- | --- |
| `v2_data_requirement` | 需求主档、申请范围、经办人、优先级、进度、状态、交付及验收结果 |
| `v2_data_requirement_delivery` | 口径分析、SQL 版本、样例、正式交付和验收节点 |
| `v2_data_requirement_revision` | 创建、编辑、状态流转及交付变更快照 |

主档使用 `version` 实现乐观并发控制；删除采用软删除。SQL 每次变化均形成独立交付版本，不以覆盖方式丢失历史。

## 3. 状态规则

```text
待确认 → 处理中 → 待验收 → 已完成
   └──────────────→ 已取消
已取消 → 待确认
待验收 → 处理中（验收退回）
```

标记为“已完成”前必须填写交付结果和验收说明。非法跨状态流转由后端拒绝，避免前端绕过业务约束。

## 4. API 与权限

- `GET/POST /api/v2/data-requirements`
- `GET /api/v2/data-requirements/summary`
- `GET/PUT/DELETE /api/v2/data-requirements/{id}`
- `POST /api/v2/data-requirements/{id}/deliveries`
- `PUT /api/v2/data-requirements/{id}/deliveries/{deliveryId}`
- `GET /api/v2/data-requirements/{id}/revisions`

读取权限为 `models:requirement:read`，维护权限为 `models:requirement:write`。前端按钮和后端接口同时校验权限。

## 5. 页面交互

- 看板与明细台账双视图，共用同一数据源和筛选口径。
- 管理摘要展示总量、待确认、处理中、待验收、完成率、逾期和紧急需求。
- 详情工作台分为需求概览、逻辑 SQL、交付节点和变更记录。
- 支持登记需求、更新负责人/范围/进度、保存 SQL 新版本、增加及完成交付节点、验收闭环。
- 后端未启动或未迁移时显示可恢复错误态，页面不会因接口异常整体空白。
- 已移除 `featurePages.ts` 和共享工作台中的数据需求模拟数据及专用模板逻辑。

## 6. 数据库迁移

迁移文件：`apps/api/migrations/versions/a64e3b9c72d8_data_requirements.py`。

执行顺序仍遵循旧数据库策略：先备份，在测试库执行 `flask db upgrade` 并完成业务验收，再安排生产窗口。当前开发过程仅完成 SQLite 升降级演练，未直接操作旧项目 MySQL。

## 7. 验证结果

- 后端全量自动化测试：46 项通过。
- 数据需求专项测试：3 项通过，覆盖 SQL 版本、状态约束、验收必填、交付节点及并发冲突。
- Alembic：上一版本升级至最新、回退、再次升级均通过。
- 前端 TypeScript 类型检查、生产构建、UI 基线检查通过。
- 本地浏览器核验：1280×720 无页面级横向溢出；接口异常时结构、空态、错误说明和重试入口正常显示。

## 8. 后续衔接

下一阶段优先建设角色化管理看板聚合接口和下钻页面，将部门管理台账、咨询类工作台账、月度计划、部门周报、模型项目及数据需求形成统一管理口径。模型真实任务执行器留在调度集成阶段接入。
