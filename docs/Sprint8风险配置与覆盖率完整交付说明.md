# Sprint 8 风险配置与覆盖率完整交付说明

## 1. 交付结论

Sprint 8 已完成迁移前的完整风险治理契约和前端交互闭环，覆盖风险分类、岗位/员工/合作商风险配置、合作商风险评估调度、覆盖率快照与案例下钻。

本迭代遵循已确认的数据边界：继续使用旧项目数据库，但当前不创建新的 V2 表、不修改旧表、不写入业务数据。新增操作均为迁移预览，响应明确包含 `persisted: false`。正式持久化将在整体迁移阶段统一实施。

## 2. 已完成能力

### 2.1 风险分类治理

- 风险分类页面已彻底移除 `localStorage`。
- 后端统一返回一级、二级、三级风险树、引用次数及历史版本。
- 新增和编辑支持组合唯一性校验并生成新版本预览。
- 已被业务引用的分类禁止物理删除，只允许停用。
- 历史版本支持查看、对比和回滚预演。

### 2.2 三类风险评估配置

- 岗位风险继续复用现有版本化配置和旧项目 21 项指标基线。
- 员工和合作商风险新增统一配置工作台。
- 支持指标编码、启停、权重合计、阈值顺序校验。
- 支持 1—500 条校准样本试算并返回高、中、低风险分布。
- 支持发布说明和版本编码校验，发布结果为迁移预览。

### 2.3 合作商风险任务调度

- 支持全量评估和增量评估计划。
- 展示任务编号、计划时间、处理数量、成功/失败数量和状态。
- 仅失败任务可以生成失败记录重跑任务。
- 所有任务均为调度契约预览，未启动真实调度器、未写运行日志表。

### 2.4 风险覆盖率

- 提供风险覆盖率、部门覆盖率和整改闭环率的明确公式。
- 提供期间、口径版本、生成时间组成的覆盖率快照。
- 提供部门卡片、风险结构、案例和整改明细。
- 支持按部门、风险、来源、状态和负责人下钻。
- 后端根据账号权限决定全量或本人数据范围。

## 3. 主要实现位置

- 后端领域服务：`apps/api/app/services/risk_governance.py`
- 后端接口：`apps/api/app/api/v2/risk_governance.py`
- 前端 API：`apps/web/src/api/riskGovernance.ts`
- 风险配置工作台：`apps/web/src/components/risk/RiskConfigurationWorkbench.vue`
- 风险类型库：`apps/web/src/views/risk/RiskTypeLibrary.vue`
- 风险覆盖率：`apps/web/src/views/risk/CaseRiskCoverageDashboard.vue`
- 系统管理接入：`apps/web/src/views/system/SystemManagement.vue`
- 自动化测试：`apps/api/tests/test_risk_governance.py`

## 4. 接口范围

统一前缀：`/api/v2/risk-governance`

- `GET /workspace`
- `POST /taxonomy/validate`
- `POST /taxonomy/{id}/disable`
- `POST /taxonomy/{id}/rollback`
- `POST /configs/{subject}/validate`
- `POST /configs/{subject}/simulate`
- `POST /configs/{subject}/publish`
- `POST /assessments/schedule`
- `POST /assessments/{taskCode}/retry`
- `GET /coverage`
- `POST /coverage/snapshots`
- `GET /coverage/drilldown`

新增权限：`risk:governance:read`、`risk:governance:write`、`risk:governance:publish`、`risk:governance:execute`、`risk:governance:all`。

## 5. 质量结果

- 后端全量测试：81 项通过，其中 Sprint 8 新增 11 项。
- 前端 TypeScript 类型检查：通过。
- UI 设计基线检查：通过。
- 前端生产构建：通过。
- 构建仍有既存主包超过 500 kB 的提示，不阻断本迭代；拆包与缓存治理按计划在 Sprint 11 统一处理。

## 6. 未在本迭代执行

- 未创建任何 V2 风险相关数据库表。
- 未修改或清洗旧项目数据库数据。
- 未启动真实评估调度器或定时任务。
- 未执行历史风险分类、配置、覆盖率快照的正式迁移和对账。
- 未把校准样例当作正式业务数据。

## 7. 下一阶段

Sprint 9 进入员工/合作商画像与知识库：建设画像聚合、风险信号和趋势、合作商关系与关注机制、评估历史，以及五类知识库的版本、标签、权限、有效期和检索契约。正式表和旧数据迁移仍留在整体迁移阶段统一实施。
