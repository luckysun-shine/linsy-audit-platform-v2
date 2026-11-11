# 林氏智鉴·审监平台 V2

这是审监平台新版本的独立开发目录。目录内包含前端、V2 后端、产品与研发文档、测试和持续集成配置，后期可以整体复制为独立仓库。

## 目录结构

```text
linsy-audit-platform-v2/
├─ apps/
│  ├─ web/                 Vue 3 + TypeScript + Vite 前端
│  └─ api/                 Flask V2 API
├─ docs/                   产品、设计、开发与计划文档
├─ scripts/                本地开发辅助脚本
└─ .github/workflows/      持续集成
```

## 当前完成范围

开发计划 Sprint 1 的工程基线：

- V2 前端源码独立迁入，不包含依赖、构建产物和缓存。
- Flask 应用工厂与环境配置。
- `/api/v2` 统一响应、错误码、请求追踪号和健康检查。
- SQLAlchemy 与 Flask-Migrate 数据库迁移入口。
- CORS、安全响应头和生产配置校验。
- Pytest 基础接口测试。
- 前端统一 API Client 和健康检查 Repository。
- GitHub Actions 质量门禁。

Sprint 2 平台底座（第一批）也已完成：

- JWT 登录、刷新、退出、登录失败锁定和 HttpOnly 刷新 Cookie。
- 用户、角色、权限、数据范围及后端权限校验。
- 附件上传、查询、鉴权下载、软删除和 SHA-256 校验值。
- 操作日志与异步任务创建、查询、取消基础接口。
- 前端登录页、会话恢复、路由守卫和可控认证开关。
- 首份只新增 `v2_` 表的数据库迁移，以及持续扩展的后端自动化测试。

Sprint 2 系统管理联调（第二批）当前已完成：

- 用户管理拆分为独立正式页面，不再依赖旧静态演示组件。
- 账户查询、新增、编辑、状态切换、密码重置入口和角色分配接入正式 API。
- 角色新增、编辑、权限点勾选和账号数量展示接入正式 API。
- 用户数据范围配置、操作日志时间线接入正式 API。
- 系统管理路由、侧边菜单和页面按钮按权限编码控制。
- 导航显示真实登录用户并支持安全退出；认证关闭时使用明确标识的预览模式。

V2 当前使用独立 MySQL 数据库 `10.20.2.73:3306/linsy_audit_platform`。所有新表统一使用 `v2_` 前缀；旧项目数据库保持只读来源，不在迁移过程中修改旧表。

## 本地启动

也可以在项目根目录执行初始化脚本：

```powershell
.\scripts\bootstrap.ps1 -PythonPath "C:\path\to\python.exe"
```

如官方 PyPI 网络较慢，可通过 `-PipIndexUrl` 指定企业允许的镜像源。

### 后端

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
## 编辑 .env，将 DATABASE_URL 指向 V2 独立数据库（当前目标 10.20.2.73:3306）
python -m flask --app manage db upgrade
python -m flask --app manage init-v2-system
# 由指定管理员本人设置初始密码时再执行：
python -m flask --app manage init-v2-admin
python manage.py
```

默认地址：`http://127.0.0.1:5001`  
健康检查：`http://127.0.0.1:5001/api/v2/health/live`

持续集成或需要完全复现已验证环境时，可改用 `requirements-lock.txt`。

### 前端

```powershell
cd apps/web
npm ci
npm run dev
```

默认地址：`http://127.0.0.1:8082`，开发服务器将 `/api` 代理到后端 `5001` 端口。

完成后端联调后，在 `apps/web/.env` 设置 `VITE_AUTH_ENABLED=true` 启用登录拦截；默认 `false` 便于当前 UI 原型验收。

## 质量检查

```powershell
cd apps/web
npm run ui:check
npm run type-check
npm run build

cd ..\api
python -m pytest
```

## 配置安全

- `.env`、密钥、邮箱授权码和 AI API Key 不得提交。
- 生产环境必须设置随机 `SECRET_KEY`，不得使用示例值。
- 前端环境变量只能存放公开配置，任何秘密均由后端保存和使用。

## 文档

- [V2 产品说明书](docs/林氏智鉴审监平台V2产品说明书.md)
- [V2 开发说明书](docs/审监平台V2开发说明书.md)
- [V2 开发计划](docs/审监平台V2开发计划.md)
- [UI 设计系统](docs/审监平台UI设计系统V1.0.md)
- [Sprint 2 平台底座与系统管理交付说明](docs/Sprint2平台底座交付说明.md)
- [旧身份数据迁移演练指南](docs/旧身份数据迁移演练指南.md)
- [Sprint 3 系统配置底座交付说明](docs/Sprint3系统配置底座交付说明.md)
- [Sprint 3 岗位风险配置版本化交付说明](docs/Sprint3岗位风险配置版本化交付说明.md)
- [Sprint 4 管理台账线上化第一阶段交付说明](docs/Sprint4管理台账线上化第一阶段交付说明.md)
- [Sprint 4 月度计划线上化交付说明](docs/Sprint4月度计划线上化交付说明.md)
- [Sprint 5 部门周报 V2 正式化第一阶段交付说明](docs/Sprint5部门周报V2正式化第一阶段交付说明.md)
- [Sprint 5 模型项目台账正式化交付说明](docs/Sprint5模型项目台账正式化交付说明.md)
- [Sprint 5 数据需求台账正式化交付说明](docs/Sprint5数据需求台账正式化交付说明.md)
- [Sprint 5 角色化管理看板正式化交付说明](docs/Sprint5角色化管理看板正式化交付说明.md)
- [Sprint 6 审计业务基础闭环第一批交付说明](docs/Sprint6审计业务基础闭环第一批交付说明.md)
- [Sprint 6 审计业务基础闭环第二批交付说明](docs/Sprint6审计业务基础闭环第二批交付说明.md)
- [Sprint 6 审计业务基础闭环第三批交付说明](docs/Sprint6审计业务基础闭环第三批交付说明.md)
- [Sprint 6 审计业务基础闭环第四批交付说明](docs/Sprint6审计业务基础闭环第四批交付说明.md)
- [Sprint 6 审计业务基础闭环完整交付说明](docs/Sprint6审计业务基础闭环完整交付说明.md)
- [Sprint 7 监察、线索与审监看板完整交付说明](docs/Sprint7监察线索与审监看板完整交付说明.md)
- [Sprint 8 风险配置与覆盖率完整交付说明](docs/Sprint8风险配置与覆盖率完整交付说明.md)
- [Sprint 9 员工/合作商画像与知识库完整交付说明](docs/Sprint9画像与知识库完整交付说明.md)
- [Sprint 10 报表与工具迁移完整交付说明](docs/Sprint10报表与工具迁移完整交付说明.md)
- [Sprint 11 全量测试与上线演练交付说明](docs/Sprint11全量测试与上线演练交付说明.md)
- [上线演练与回滚运行手册](docs/上线演练与回滚运行手册.md)
- [Sprint 11 UAT 验收脚本](docs/Sprint11_UAT验收脚本.md)
- [Sprint 12 UAT、试运行与切换准备交付说明](docs/Sprint12_UAT试运行与切换准备交付说明.md)
- [审计监察 Excel 导入与新数据库迁移说明](docs/审计监察Excel导入与新数据库迁移说明.md)
- [正式切换检查清单](docs/正式切换检查清单.md)
