# Sprint 3 系统配置底座交付说明

## 1. 本阶段范围

本阶段完成系统管理中的基础字典和系统参数正式能力。所有新表继续使用 `v2_` 前缀，并与旧项目共用现有数据库实例；不修改、不重命名旧业务表。

## 2. 已完成能力

### 2.1 基础字典

- 按字典类型、编码、排序和状态维护。
- 同一类型下编码唯一。
- 已投入使用的字典项不提供物理删除接口，只允许停用。
- 支持父级编码、扩展属性和操作日志。

### 2.2 系统参数

- 支持字符串、整数、数值、布尔和 JSON 五种类型。
- 支持按分组批量保存，并在写入前完成整批校验；任一参数不合法时整批不写入。
- 每次保存均生成不可覆盖的版本快照和操作日志。
- 支持选择历史版本回滚；回滚会生成新版本，不删除历史记录。
- 敏感值使用独立密钥加密后写入数据库，接口只返回 `********` 和是否已配置，不回显明文。
- 前端系统参数页面已经连接正式 API，不再仅显示本地保存提示。

## 3. 数据表

| 表名 | 用途 |
| --- | --- |
| `v2_sys_dictionary` | 基础字典及状态 |
| `v2_sys_parameter` | 参数当前生效值 |
| `v2_sys_parameter_revision` | 参数版本快照和回滚来源 |

数据库迁移：`c42e01f1d7b8_sprint3_configuration_foundation.py`。

## 4. 安全配置

生产环境必须设置独立的 `PARAMETER_ENCRYPTION_KEY`，且长度不少于 32 位。该密钥不能与 `SECRET_KEY` 或 `JWT_SECRET_KEY` 共用，也不得提交到仓库。密钥丢失将导致已有敏感参数无法解密，应纳入企业密钥备份和轮换制度。

## 5. API

- `GET /api/v2/system/dictionaries`
- `POST /api/v2/system/dictionaries`
- `PATCH /api/v2/system/dictionaries/{id}`
- `GET /api/v2/system/parameters`
- `PUT /api/v2/system/parameters`
- `GET /api/v2/system/parameters/{key}/history`
- `POST /api/v2/system/parameters/{key}/rollback`

读接口需要 `system:config:read`，写接口需要 `system:config:write`。

## 6. 验证结果

- 后端自动化测试：16 项通过。
- 前端 TypeScript 检查及生产构建：通过。
- Alembic 从空库升级到 Sprint 3，再降级到空库：通过。
- 验证过程仅使用内存或临时 SQLite 数据库，未迁移正式 MySQL。

## 7. 后续工作

下一阶段进入风险评估配置版本化，优先建设岗位风险配置的指标、规则、草稿、发布、历史版本和试算能力，再复用同一版本框架建设合作商及员工风险配置。
