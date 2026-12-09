# Sprint 3 岗位风险配置版本化交付说明

## 1. 建设目标

承接旧项目岗位风险评估的 21 项指标、8 类风险规则与计算口径，将原来的 JSON 文件配置和可覆盖历史结果升级为可审计、可试算、可发布、不可覆盖的版本体系。

本阶段只新增 `v2_` 表，不修改旧项目的 `position_assessments`、`position_risk_details` 或配置文件。

## 2. 已完成能力

- 创建岗位风险配置草稿；首个草稿自动带入旧项目的 21 项指标和 8 类规则。
- 可从当前版本或任意历史版本复制新草稿。
- 草稿支持完整替换指标与规则，并校验编码、引用关系和阈值范围。
- 发布前支持 1 至 500 条岗位数据试算，试算不写正式评估结果。
- 计算逻辑保留旧项目风险等级标准化、规则等级计算和岗位最终等级汇总方法。
- 发布时归档原生效版本；已发布和已归档版本不可修改。
- 历史版本如需恢复，必须复制为新草稿并重新审核发布，保留完整审计链。
- 前端岗位风险页面已接入版本列表、当前版本、创建草稿、保存校验和发布接口。

## 3. 新增数据表

| 表名 | 说明 |
| --- | --- |
| `v2_risk_position_version` | 草稿、生效和归档版本 |
| `v2_risk_position_dimension` | 某个版本下的岗位风险指标 |
| `v2_risk_position_rule` | 某个版本下的组合判断规则与阈值 |

迁移文件：`a73b902ce514_position_risk_versioning.py`。

## 4. 主要接口

- `GET /api/v2/risk/position/versions`
- `GET /api/v2/risk/position/versions/current`
- `POST /api/v2/risk/position/versions`
- `GET /api/v2/risk/position/versions/{id}`
- `PUT /api/v2/risk/position/versions/{id}/config`
- `POST /api/v2/risk/position/versions/{id}/validate`
- `POST /api/v2/risk/position/versions/{id}/trial`
- `POST /api/v2/risk/position/versions/{id}/publish`
- `POST /api/v2/risk/position/versions/{id}/clone`

权限分为查看、草稿维护和正式发布三类，发布权限可只授予系统管理员或审监负责人。

## 5. 发布约束

1. 只有草稿可以修改和发布。
2. 启用规则引用的指标必须存在且处于启用状态。
3. 每项规则至少引用一个指标，阈值必须在该规则指标数量范围内。
4. 发布说明必填。
5. 同一时间最多只有一个生效版本。
6. 发布、复制和配置替换均记录操作日志。

## 6. 后续建设

- 将 Excel 岗位底表接入统一导入预检和批次回滚框架。
- 将试算摘要扩展为岗位明细对比、版本差异和影响人员清单。
- 复用本版本框架建设合作商风险评估与员工风险评估配置。

## 7. 验证结果

- 后端完整回归：22 项测试通过。
- 前端 TypeScript 检查及生产构建：通过。
- UI 品牌令牌、通用组件和样式入口基线检查：通过。
- Alembic 从空库依次升级 Sprint 2、系统配置底座和岗位风险版本化，再完整降级：通过。
- 迁移验证使用临时 SQLite，未连接或写入正式 MySQL。
