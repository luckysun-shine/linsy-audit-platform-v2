# 林氏智鉴·审监平台 V2

林氏智鉴·审监平台（LINSY INSIGHT）是面向审计、监察、数字化风险管理和部门管理者的一体化工作平台。本仓库是 V2 的独立开发与部署目录，包含 Vue 3 前端、Flask API、Docker 编排、产品与研发文档、自动化测试和持续集成配置。

当前版本已经完成平台底座和主要业务模块的正式接口接入。监察案件的立案、审批、结案和处罚在 OA 办理；本平台负责导入、展示、检索已归档结果与文件。员工画像、合作商查询库仍使用评审样本，页面会标明演示数据。

## 功能范围

| 模块 | 主要能力 |
| --- | --- |
| 管理驾驶舱 | 管理看板、部门管理台账、咨询类工作台账、部门周报概览分析、月度计划 |
| 模型列表 | 模型项目台账、数据需求台账、调度与运行记录 |
| 审计业务台账 | 项目、问题、整改、挽损和审计管理看板 |
| 监察案件台账 | 已归档案件查阅、文件下载、监察管理看板、走访记录 |
| 风险管理 | 风险类型库、风险覆盖率 |
| 监察管理 | 举报投诉线索、员工画像、员工轨迹、合作商画像与关系图谱 |
| 知识库管理 | 制度库、业务标准库、工作模板库、岗位风险标准库、岗位技能库 |
| 审监报表 | 报表中心、全员差旅监管台账与合规看板 |
| 审监工具 | IP 归属地、图片 PS 鉴别、门店竞品、发票查验、Excel 整合拆分 |
| 系统管理 | 用户与权限、风险配置、系统参数、数据同步、上线准备中心 |

平台同时提供 JWT 登录、角色权限、数据范围、附件、操作日志、Excel 导入和异步任务。

## 技术栈

- 前端：Vue 3、TypeScript、Vite、Vue Router、Element Plus、ECharts
- 后端：Flask、SQLAlchemy、Flask-Migrate、JWT、Pytest
- 数据：MySQL（业务库 `linsy_audit_platform`，表名统一 `v2_` 前缀）、Redis
- 可选依赖：Neo4j 关系图谱、Oracle JDBC 数据同步、员工轨迹仓、差旅合规库
- 部署：Docker Compose 运行 web / api / redis；MySQL 使用本机或内网实例

## 目录结构

```text
linsy-audit-platform-v2/
├─ apps/web/                 Vue 3 前端（开发端口 8082，Docker 由 Nginx 提供）
├─ apps/api/                 Flask V2 API（端口 5001）
├─ docs/                     产品、设计、开发、验收与归档文档
├─ scripts/                  本地启动、依赖初始化和 MySQL 导入导出脚本
├─ docker/                   本地 dump 与 JDBC 驱动挂载目录（内容不入库）
├─ docker-compose.yml        web + api + redis；可选 neo4j profile
├─ .env.docker.example       Docker 环境变量模板
├─ start.cmd / start.ps1     Windows 本地一键启动
└─ .github/workflows/ci.yml  前端质量门禁与后端测试
```

制度 PDF 放在 `docs/active_institutions_pdf/`，仅保留在本机，不提交 Git。

## 环境要求

- Docker Desktop（推荐，Mac / Windows 通用）
- 或本机：Python 3.12+、Node.js 22、MySQL 8
- 本机或内网 MySQL 中准备数据库 `linsy_audit_platform`

V2 使用独立数据库。旧项目库只作为只读来源，迁移过程不修改旧表。

## Docker 一键部署（推荐）

Mac 与 Windows 的 Docker Desktop 都运行 Linux 容器，使用同一套 Compose 文件即可。MySQL 始终使用各机器自己的本地实例。

### 1. 准备本机 MySQL

确保 MySQL 已启动，并存在库 `linsy_audit_platform`。容器通过 `host.docker.internal` 访问宿主机。若连接被拒绝，可为应用账号开放来源，例如：

```sql
CREATE USER IF NOT EXISTS 'root'@'%' IDENTIFIED BY '你的密码';
GRANT ALL PRIVILEGES ON linsy_audit_platform.* TO 'root'@'%';
FLUSH PRIVILEGES;
```

生产或共用环境建议改用专用账号，不要长期使用 root。

### 2. 准备环境变量

```bash
cp .env.docker.example .env.docker
```

编辑 `.env.docker`：

- `DATABASE_URL` 指向本机 MySQL，主机名保持 `host.docker.internal`
- 修改 `SECRET_KEY`、`JWT_SECRET_KEY`、`PARAMETER_ENCRYPTION_KEY`、Redis 密码和管理员密码
- 如需差旅或轨迹能力，再补充 `TRAVEL_DATABASE_URI`、`PRESENCE_DATABASE_URI`

Windows 示例：

```env
DATABASE_URL=mysql+pymysql://root:你的密码@host.docker.internal:3306/linsy_audit_platform?charset=utf8mb4
```

### 3. 启动

```bash
docker compose --env-file .env.docker up -d --build
```

访问：

- 前端：http://127.0.0.1:8082
- API 存活检查：http://127.0.0.1:5001/api/v2/health/live
- API 就绪检查：http://127.0.0.1:5001/api/v2/health/ready

首次启动会执行 `flask db upgrade`，并按 `V2_BOOTSTRAP_ADMIN_*` 初始化权限目录和管理员。可用 `RUN_INIT_V2_SYSTEM=false` 关闭自动初始化。

需要本地图数据库时：

```bash
docker compose --env-file .env.docker --profile neo4j up -d
```

生产环境应把 `NEO4J_URI` 指向现有图库，不要依赖 Compose 里的可选 Neo4j。

### 4. 数据同步与制度文件

- Compose 会把宿主机 DBeaver 驱动目录只读挂载到容器：Windows 为 `%APPDATA%\DBeaverData\drivers`，macOS 为 `~/Library/DBeaverData/drivers`。其他位置可设置 `DBEAVER_DRIVERS_DIR`。
- 也可以把 `ojdbc*.jar` 放到 `docker/jdbc/`。都找不到时使用镜像内置的 ojdbc11。
- 容器和 JDBC 默认时区为 `Asia/Shanghai`，可通过 `APP_TIMEZONE`、`ORACLE_JDBC_TIMEZONE` 调整。
- 数据同步配置保存在 Docker 卷 `linsy_v2_sync_data`。
- 制度库读取 `docs/active_institutions_pdf/`。轨迹底表可在「系统管理 → 数据同步 → 轨迹底表」上传维护。

### 5. 迁移已有业务数据

不要把 SQL dump 提交到 Git。在有数据的机器上导出，拷到目标机后导入本机 MySQL：

```bash
./scripts/docker-export-mysql.sh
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

Windows 可在项目根目录执行：

```powershell
.\scripts\bootstrap.ps1 -PythonPath "C:\path\to\python.exe"
.\start.cmd
```

如官方 PyPI 较慢，可通过 `-PipIndexUrl` 指定镜像源。

### 后端

macOS / Linux：

```bash
cd apps/api
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
# 编辑 .env，将 DATABASE_URL 指向 V2 独立数据库
python -m flask --app manage db upgrade
python -m flask --app manage init-v2-system
python manage.py
```

Windows：

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -m flask --app manage db upgrade
python -m flask --app manage init-v2-system
python manage.py
```

默认地址：http://127.0.0.1:5001

由指定管理员本人设置初始密码时，再执行 `python -m flask --app manage init-v2-admin`。仅测试或 UAT 环境可生成分角色验收账号：

```bash
python -m flask --app manage init-v2-uat-users --confirm INIT_V2_UAT_USERS
```

持续集成或需要完全复现已验证环境时，可改用 `requirements-lock.txt`。

### 前端

```bash
cd apps/web
npm ci
npm run dev
```

默认地址：http://127.0.0.1:8082。开发服务器将 `/api` 代理到后端 5001 端口。默认进入登录页。仅在界面预览时，于 `apps/web/.env` 设置 `VITE_AUTH_ENABLED=false`。

## 质量检查

```bash
cd apps/web
npm run ui:check
npm run security:check
npm run type-check
npm run build

cd ../api
python -m pytest
```

GitHub Actions 会在 `main` 推送和 Pull Request 上执行同样的前端门禁、依赖审计和后端测试。

## 配置安全

- `.env`、`.env.docker`、密钥、邮箱授权码和 AI API Key 不得提交。
- 生产环境必须设置随机 `SECRET_KEY`，不得使用示例值。
- 前端环境变量只能存放公开配置，任何秘密均由后端保存和使用。
- 更多基线见 [SECURITY.md](SECURITY.md)。

## 文档

完整索引见 [docs/README.md](docs/README.md)。

### 当前口径

- [V2 产品说明书](docs/林氏智鉴审监平台V2产品说明书.md)
- [UI 设计系统](docs/审监平台UI设计系统V1.0.md)
- [安全基线](SECURITY.md)

### 开发与迁移

- [V2 开发说明书](docs/审监平台V2开发说明书.md)（建设期方案，目录名以本 README 为准）
- [V2 开发计划](docs/审监平台V2开发计划.md)（建设期计划，进度以交付记录和当前代码为准）
- [审计监察 Excel 导入与新数据库迁移说明](docs/审计监察Excel导入与新数据库迁移说明.md)
- [旧身份数据迁移演练指南](docs/旧身份数据迁移演练指南.md)

### 验收与上线

- [UAT 验收脚本](docs/Sprint11_UAT验收脚本.md)
- [上线演练与回滚运行手册](docs/上线演练与回滚运行手册.md)
- [正式切换检查清单](docs/正式切换检查清单.md)

### 归档

- [初始产品需求说明书](docs/审监平台产品需求说明书.md)
- [Sprint 与阶段交付记录](docs/交付记录/)：仅用于追溯，不作为当前功能口径
