# 林氏智鉴·审监平台 V2

这是审监平台新版本的独立开发目录。目录内包含前端、V2 后端、产品与研发文档、测试和持续集成配置，后期可以整体复制为独立仓库。

## 目录结构

```text
linsy-audit-platform-v2/
├─ apps/
│  ├─ web/                 Vue 3 + TypeScript + Vite 前端（含 Docker/Nginx）
│  └─ api/                 Flask V2 API（含 Docker/Gunicorn）
├─ docker/data/            本地 MySQL dump（不入库，仅迁移用）
├─ docs/                   产品、设计、开发与计划文档
├─ scripts/                本地开发与 Docker 数据导入导出脚本
├─ docker-compose.yml      跨平台一键部署（web + api + redis；MySQL 用本机）
├─ .env.docker.example     Docker 环境变量模板（含本机 DATABASE_URL）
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

V2 使用独立 MySQL 数据库 `linsy_audit_platform`（本机或内网实例均可）。**Docker 只跑 web / api / redis，不部署 MySQL**；通过 `.env.docker` 的 `DATABASE_URL` 指定本机库。所有新表统一使用 `v2_` 前缀；旧项目数据库保持只读来源，不在迁移过程中修改旧表。

## Docker 一键部署（推荐，Mac / Windows 通用）

Mac 与 Windows 的 Docker Desktop 都运行 **Linux 容器**，用同一套 `docker-compose.yml` 即可避开本机 Python / Node 环境差异。MySQL 始终使用各机器自己安装的本地实例。

### 1. 准备本机 MySQL

确保本机已安装并启动 MySQL，且存在库 `linsy_audit_platform`（或允许 API 启动时自动迁移建表）。

容器通过 `host.docker.internal` 访问宿主机 MySQL。若连接被拒，在本机 MySQL 中为应用账号开放远程来源（示例）：

```sql
CREATE USER IF NOT EXISTS 'root'@'%' IDENTIFIED BY '你的密码';
GRANT ALL PRIVILEGES ON linsy_audit_platform.* TO 'root'@'%';
FLUSH PRIVILEGES;
```

也可新建专用账号，不必用 root。

### 2. 准备环境变量

```bash
cp .env.docker.example .env.docker
# 编辑 .env.docker：
# - DATABASE_URL 指向本机 MySQL（主机名保持 host.docker.internal）
# - 修改 SECRET_KEY / JWT_* / Redis 密码 / 管理员密码
```

Windows 示例：

```env
DATABASE_URL=mysql+pymysql://root:你的密码@host.docker.internal:3306/linsy_audit_platform?charset=utf8mb4
```

### 3. 启动

```bash
docker compose --env-file .env.docker up -d --build
```

访问：

- 前端：`http://127.0.0.1:8082`
- API 健康检查：`http://127.0.0.1:5001/api/v2/health/live`
- 就绪检查：`http://127.0.0.1:5001/api/v2/health/ready`

首次启动会自动执行 `flask db upgrade`，并按 `.env.docker` 中的 `V2_BOOTSTRAP_ADMIN_*` 初始化权限目录与管理员（可关闭 `RUN_INIT_V2_SYSTEM`）。

### 4. Windows Docker Desktop

1. 安装并启动本机 MySQL，以及 [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/)（Linux 容器模式）。
2. `git clone` 本仓库。
3. 复制 `.env.docker.example` 为 `.env.docker`，把 `DATABASE_URL` 改成你的 Windows 本机账号密码。
4. 执行：

```powershell
docker compose --env-file .env.docker up -d --build
```

浏览器打开 `http://127.0.0.1:8082`。

#### 数据同步（Oracle JDBC）

- Compose 会把宿主机 DBeaver 驱动目录只读挂载到容器：Windows 为 `%APPDATA%\DBeaverData\drivers`，macOS 为 `~/Library/DBeaverData/drivers`。其他位置可在 `.env.docker` 中设置 `DBEAVER_DRIVERS_DIR`。
- 也可以把 `ojdbc*.jar` 放到 `docker/jdbc/`。都找不到时使用镜像内置的 ojdbc11。
- 容器和 JDBC 默认使用 `Asia/Shanghai` 时区，可通过 `APP_TIMEZONE`、`ORACLE_JDBC_TIMEZONE` 调整。
- 数据同步配置保存在 Docker 卷 `linsy_v2_sync_data`。

### 5. 迁移已有业务数据

不要把 SQL dump 提交到 Git。在有数据的机器上导出，拷到目标机后导入**本机 MySQL**：

```bash
# 导出
./scripts/docker-export-mysql.sh

# 导入到本机 MySQL（脚本会读 .env.docker 中的账号，主机自动用 127.0.0.1）
./scripts/docker-import-mysql.sh docker/data/linsy_audit_platform_latest.sql
```

Windows 也可直接用本机 `mysql` 客户端导入 dump。

常用命令：

```bash
docker compose --env-file .env.docker ps
docker compose --env-file .env.docker logs -f api
docker compose --env-file .env.docker down
```

## 本地启动（非 Docker）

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
# 仅测试/UAT：生成分角色验收账号（执行时输入初始密码）
python -m flask --app manage init-v2-uat-users --confirm INIT_V2_UAT_USERS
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

默认进入登录页。仅在界面预览时，于 `apps/web/.env` 设置 `VITE_AUTH_ENABLED=false`。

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

### 产品与设计

- [V2 产品说明书](docs/林氏智鉴审监平台V2产品说明书.md)（当前产品基线）
- [产品需求说明书](docs/审监平台产品需求说明书.md)（初始需求基线，仅供追溯）
- [UI 设计系统](docs/审监平台UI设计系统V1.0.md)

### 开发与迁移

- [V2 开发说明书](docs/审监平台V2开发说明书.md)
- [V2 开发计划](docs/审监平台V2开发计划.md)
- [审计监察 Excel 导入与新数据库迁移说明](docs/审计监察Excel导入与新数据库迁移说明.md)
- [旧身份数据迁移演练指南](docs/旧身份数据迁移演练指南.md)

### 上线与切换

- [UAT 验收脚本](docs/Sprint11_UAT验收脚本.md)
- [上线演练与回滚运行手册](docs/上线演练与回滚运行手册.md)
- [正式切换检查清单](docs/正式切换检查清单.md)

### 交付记录（归档）

Sprint 2–12 与阶段 13–17 的历史交付说明统一归档在 [docs/交付记录](docs/交付记录/)，仅用于追溯，不作为当前功能口径。
