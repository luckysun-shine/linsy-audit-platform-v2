# Sprint 10 报表与工具迁移完整交付说明

## 1. 交付结论

Sprint 10 已完成迁移前的报表治理与四项审监工具统一任务闭环。交付继续遵守当前数据库决策：复用旧项目数据库，但本阶段不新建 `v2_` 表、不修改旧表、不持久化预览操作。所有新增写操作均返回 `persisted: false` 和 `migrationPending: true`，待整体迁移阶段统一落库。

## 2. 报表中心

- 将 10 个现有报表按业务访问频次、业务重要性拆分为 3 个迁移批次。
- 每个报表具备迁移状态、优先级、负责人、最近使用、访问次数与对账结果。
- 对账契约覆盖筛选条件、记录数、金额口径和导出文件四个维度。
- 报表中心顶部快捷入口由“我的订阅”驱动，不再展示固定宣传卡片。
- 支持查询预览、最近使用、订阅、运行历史和 `xlsx/csv/pdf` 异步导出任务。
- 任务具备排队、运行、完成、失败、取消状态，以及失败重试、结果保留期和操作者信息。
- 旧路由继续重定向至新报表中心，便于后续灰度观察与旧入口下线。

## 3. 审监工具

- IP 查询、PS 鉴别、门店竞品分析、发票红冲校验统一纳入任务契约。
- 工具中心顶部快捷入口由用户订阅驱动。
- 首页集中展示每日额度、已使用/剩余额度、执行进度、失败原因、取消、重试和结果保留期。
- 四个旧工具页面保留原操作界面，并增加统一任务记录条，可填写本次处理量并进入任务中心治理。
- 额度在任务创建前校验，超限返回 `QUOTA_EXCEEDED`，不影响旧工具的独立降级使用。

## 4. 接口与权限

统一前缀：`/api/v2/operations`

| 能力 | 接口 | 权限 |
| --- | --- | --- |
| 报表工作区 | `GET /reports` | `reports:catalog:read` |
| 报表订阅 | `PUT /reports/{id}/subscription` | `reports:subscription:write` |
| 报表预览 | `POST /reports/{id}/run` | `reports:run:execute` |
| 异步导出 | `POST /reports/{id}/exports` | `reports:run:execute` |
| 报表任务操作 | `POST /report-tasks/{code}/{cancel|retry}` | `reports:run:manage` |
| 工具工作区 | `GET /tools` | `tools:catalog:read` |
| 工具订阅 | `PUT /tools/{id}/subscription` | `tools:subscription:write` |
| 创建工具任务 | `POST /tools/{id}/tasks` | `tools:run:execute` |
| 工具任务操作 | `POST /tool-tasks/{code}/{cancel|retry}` | `tools:run:manage` |

## 5. 状态机与保留规则

任务状态为 `queued → running → completed/failed/cancelled`。仅运行中任务可取消，仅失败任务可重试。报表导出默认保留 7 天；IP/PS 结果保留 7 天，竞品分析 14 天，发票核验 30 天。正式落库时应由任务执行器计算保留截止时间，并由清理作业删除到期文件和敏感结果。

## 6. 验收与迁移待办

- 已补充报表批次、订阅、预览、格式校验、状态机、工具额度和保留期接口测试；全量后端 101 项测试通过。
- 前端类型检查、UI 基线检查和生产构建已通过。
- 正式迁移时需抽取旧系统真实访问日志重新计算批次优先级。
- 首批 P0 报表需使用同一筛选条件在新旧系统执行，记录数和金额差异必须为 0，导出列序和数据类型须完成抽样签字。
- 生产灰度达到观察期后，旧入口改为只读提示，再统一重定向；本 Sprint 不执行生产流量切换。
