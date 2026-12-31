import os
import sys
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from sj_sync.catalog import CatalogError, normalize_pipeline, normalize_program
from sj_sync.engine import Engine, default_biz_date
from sj_sync.mysql_tgt import MySQLTarget
from sj_sync.jdbc_runtime import runtime_status
from sj_sync.oracle_src import OracleSource
from sj_sync.query_sql import QueryError
from sj_sync.scheduler import Scheduler
from sj_sync.security import public_error
from sj_sync.store import Store

ROOT = Path(__file__).resolve().parent
PACKAGE_ROOT = ROOT.parent


def create_app(data_dir: Path, start_scheduler: bool = True) -> FastAPI:
    store = Store(data_dir / "sj_sync.db", data_dir / "secret.key")

    def source_factory():
        cfg = store.connection_secret("oracle")
        if not cfg:
            raise RuntimeError("还没有 Oracle 连接")
        return OracleSource(cfg)

    def target_factory():
        cfg = store.connection_secret("mysql")
        if not cfg:
            raise RuntimeError("还没有 MySQL 连接")
        return MySQLTarget(cfg)

    engine = Engine(store, source_factory, target_factory)
    scheduler = Scheduler(store, engine)
    templates = Jinja2Templates(directory=str(ROOT / "templates"))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store.mark_interrupted()
        if start_scheduler:
            scheduler.start()
        yield
        scheduler.stop()

    app = FastAPI(title="审监数据同步平台", lifespan=lifespan)
    app.state.store = store
    app.state.engine = engine
    app.state.scheduler = scheduler
    app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")

    def page(request: Request, name: str, **context):
        oracle = store.connection_public("oracle")
        context.update({"oracle": oracle, "active": name, "root": "/api/sync"})
        return templates.TemplateResponse(request, f"{name}.html", context)

    def schedule_label(item):
        mode = item["schedule_mode"]
        cfg = item["schedule"]
        if mode == "daily":
            return f"每天 {int(cfg['hour']):02d}:{int(cfg['minute']):02d}"
        if mode == "weekly":
            names = "一二三四五六日"
            days = "、".join(f"周{names[day]}" for day in cfg["weekdays"])
            return f"每{days} {int(cfg['hour']):02d}:{int(cfg['minute']):02d}"
        if mode == "interval":
            return f"每 {cfg['hours']} 小时（{cfg['start']}–{cfg['end']}）"
        return "不自动执行"

    def decorate_pipeline(item):
        nxt = scheduler.upcoming(item)
        item["next_at"] = nxt
        item["next_run"] = nxt.strftime("%m-%d %H:%M") if nxt else "—"
        item["schedule_label"] = schedule_label(item)
        return item

    @app.get("/")
    def home(request: Request):
        data = store.dashboard()
        pipelines = [decorate_pipeline(item) for item in data["pipelines"]]
        enabled = [item for item in pipelines if item["enabled"] and item["schedule_mode"] != "off"]
        upcoming = min(enabled, key=lambda item: item["next_at"] or datetime.max) if enabled else None
        return page(request, "index", pipelines=pipelines, enabled=enabled, upcoming=upcoming, runs=data["recent_runs"], failed_today=data["failed_today"], mysql=data["mysql"])

    @app.get("/connections")
    def connections_page(request: Request):
        return page(request, "connections", mysql=store.connection_public("mysql"))

    @app.get("/extracts")
    def extracts_page(request: Request):
        return page(request, "extracts", programs=store.list_programs())

    @app.get("/extracts/new")
    def new_extract(request: Request):
        return page(request, "wizard", program=None)

    @app.get("/extracts/{program_id}")
    def edit_extract(request: Request, program_id: int):
        program = store.get_program(program_id)
        if not program:
            raise HTTPException(404, "抽取程序不存在")
        return page(request, "wizard", program=program)

    @app.get("/pipelines")
    def pipelines_page(request: Request):
        return page(request, "pipelines", pipelines=[decorate_pipeline(item) for item in store.list_pipelines()])

    @app.get("/pipelines/new")
    def new_pipeline(request: Request):
        return page(request, "pipeline_editor", pipeline=None, programs=store.list_programs())

    @app.get("/pipelines/{pipeline_id}")
    def edit_pipeline(request: Request, pipeline_id: int):
        pipeline = store.get_pipeline(pipeline_id)
        if not pipeline:
            raise HTTPException(404, "流水线不存在")
        return page(request, "pipeline_editor", pipeline=pipeline, programs=store.list_programs())

    @app.get("/runs")
    def runs_page(request: Request):
        return page(request, "runs", runs=store.list_runs())

    @app.get("/runs/{run_id}")
    def run_page(request: Request, run_id: int):
        item = store.get_run(run_id)
        if not item:
            raise HTTPException(404, "运行记录不存在")
        return page(request, "run", run=item)

    @app.get("/settings")
    def settings_page(request: Request):
        return page(request, "settings", settings=store.settings())

    def _public_pipeline(item):
        data = decorate_pipeline(dict(item))
        moment = data.get("next_at")
        data["next_at"] = moment.isoformat(timespec="minutes") if isinstance(moment, datetime) else None
        return data

    @app.get("/api/overview")
    def overview_api():
        data = store.dashboard()
        pipelines = [_public_pipeline(item) for item in data["pipelines"]]
        enabled = [item for item in pipelines if item["enabled"] and item["schedule_mode"] != "off"]
        upcoming = min(enabled, key=lambda item: item["next_at"] or "9999") if enabled else None
        return {
            "oracle": store.connection_public("oracle"),
            "mysql": data["mysql"],
            "failed_today": data["failed_today"],
            "recent_runs": data["recent_runs"],
            "enabled_pipelines": enabled,
            "upcoming": upcoming,
            "program_count": store.count_programs(),
            "pipeline_count": store.count_pipelines(),
        }

    @app.get("/api/connections")
    def connections_api():
        return {"oracle": store.connection_public("oracle"), "mysql": store.connection_public("mysql")}

    @app.get("/api/runtime")
    def runtime_api(client_lib: str | None = None):
        if client_lib is None:
            client_lib = (store.connection_public("oracle") or {}).get("client_lib") or ""
        return runtime_status(client_lib)

    @app.get("/api/programs")
    def programs_api():
        return {"programs": store.list_programs()}

    @app.get("/api/programs/{program_id}")
    def program_api(program_id: int):
        program = store.get_program(program_id)
        if not program:
            raise HTTPException(404, "抽取程序不存在")
        return program

    @app.get("/api/pipelines")
    def pipelines_api():
        return {"pipelines": [_public_pipeline(item) for item in store.list_pipelines()]}

    @app.get("/api/pipelines/{pipeline_id}")
    def pipeline_api(pipeline_id: int):
        pipeline = store.get_pipeline(pipeline_id)
        if not pipeline:
            raise HTTPException(404, "流水线不存在")
        return _public_pipeline(pipeline)

    @app.get("/api/runs")
    def runs_api(status: str = "all", trigger: str = "all", q: str = ""):
        return {"runs": store.list_runs(status, trigger, q.strip() or None)}

    @app.get("/api/settings")
    def settings_api():
        return store.settings()

    @app.post("/api/connections/{kind}")
    async def save_connection(kind: str, request: Request):
        if kind not in {"oracle", "mysql"}:
            raise HTTPException(404)
        body = await request.json()
        password = body.get("password") or None
        fields = {
            "name": body.get("name") or ("生产 Oracle" if kind == "oracle" else "本地 MySQL"),
            "host": (body.get("host") or "").strip(),
            "port": body.get("port"),
            "ident_type": body.get("ident_type") or "service",
            "service_name": (body.get("service_name") or "").strip(),
            "username": (body.get("username") or "").strip(),
            "expire_at": body.get("expire_at") or None,
            "jumpserver_url": (body.get("jumpserver_url") or "").strip(),
            "note": (body.get("note") or "").strip(),
            "client_lib": (body.get("client_lib") or "").strip(),
        }
        if not fields["host"] or not fields["port"] or not fields["username"]:
            raise HTTPException(400, "主机、端口和用户名都要填写")
        fields["port"] = _port(fields["port"])
        if kind == "oracle":
            if not fields["service_name"] or not fields["expire_at"]:
                raise HTTPException(400, "服务名和失效时间都要填写")
            try:
                expires = datetime.fromisoformat(fields["expire_at"]).replace(tzinfo=None)
            except (TypeError, ValueError) as exc:
                raise HTTPException(400, "失效时间格式不正确") from exc
            if expires <= datetime.now():
                raise HTTPException(400, "失效时间需要晚于当前时间")
            fields["expire_at"] = expires.isoformat(timespec="minutes")
        try:
            store.save_connection(kind, fields, password)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return store.connection_public(kind)

    @app.post("/api/connections/{kind}/test")
    async def test_connection(kind: str, request: Request):
        if kind not in {"oracle", "mysql"}:
            raise HTTPException(404)
        body = await request.json()
        saved = store.connection_secret(kind)
        password = body.get("password") or (saved or {}).get("password")
        host = (body.get("host") or "").strip()
        username = (body.get("username") or "").strip()
        service_name = (body.get("service_name") or "").strip()
        if not host or not username:
            raise HTTPException(400, "主机和用户名都要填写")
        if kind == "oracle" and not service_name:
            raise HTTPException(400, "请填写服务名或 SID")
        if not password:
            raise HTTPException(400, "请先填写密码")
        client_lib = body["client_lib"] if "client_lib" in body else (saved or {}).get("client_lib")
        cfg = {
            "host": host,
            "port": _port(body.get("port")),
            "username": username,
            "password": password,
            "service_name": service_name,
            "ident_type": body.get("ident_type") or "service",
            "client_lib": (client_lib or "").strip(),
        }
        probe = OracleSource(cfg).test if kind == "oracle" else MySQLTarget(cfg).test
        try:
            message = await run_in_threadpool(probe)
            ok = True
        except Exception as exc:
            message = public_error(exc, password)
            ok = False
        same = saved and all(
            str(saved.get(key) or "") == str(cfg[key] or "")
            for key in ("host", "port", "username", "password", "service_name")
        )
        if same:
            store.mark_test(kind, ok, message)
        return {"ok": ok, "message": message}

    @app.get("/api/oracle/schemas")
    def oracle_schemas():
        _need_oracle()
        try:
            return {"schemas": source_factory().schemas()}
        except Exception as exc:
            raise HTTPException(400, public_error(exc, _password("oracle"))) from exc

    @app.get("/api/oracle/tables")
    def oracle_tables(schema: str):
        _need_oracle()
        try:
            return {"tables": source_factory().tables(schema)}
        except Exception as exc:
            raise HTTPException(400, public_error(exc, _password("oracle"))) from exc

    @app.get("/api/oracle/columns")
    def oracle_columns(schema: str, table: str):
        _need_oracle()
        try:
            return source_factory().columns(schema, table)
        except Exception as exc:
            raise HTTPException(400, public_error(exc, _password("oracle"))) from exc

    @app.post("/api/oracle/query-columns")
    async def oracle_query_columns(request: Request):
        _need_oracle()
        body = await request.json()
        try:
            return await run_in_threadpool(source_factory().query_columns, body.get("sql") or "")
        except QueryError as exc:
            raise HTTPException(400, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(400, public_error(exc, _password("oracle"))) from exc

    @app.get("/api/mysql/databases")
    def mysql_databases():
        try:
            return {"databases": target_factory().databases()}
        except Exception as exc:
            raise HTTPException(400, public_error(exc, _password("mysql"))) from exc

    @app.get("/api/mysql/procedures")
    def mysql_procedures(database: str):
        try:
            return {"procedures": target_factory().procedures(database)}
        except Exception as exc:
            raise HTTPException(400, public_error(exc, _password("mysql"))) from exc

    @app.get("/api/mysql/procedure-params")
    def mysql_procedure_params(database: str, name: str):
        try:
            return {"params": target_factory().procedure_params(database, name)}
        except Exception as exc:
            raise HTTPException(400, public_error(exc, _password("mysql"))) from exc

    @app.get("/api/mysql/columns")
    def mysql_columns(database: str, table: str):
        try:
            columns = target_factory().table_columns(database, table)
            return {"exists": columns is not None, "columns": columns or []}
        except Exception as exc:
            raise HTTPException(400, public_error(exc, _password("mysql"))) from exc

    @app.post("/api/programs")
    async def create_program(request: Request):
        return {"id": _save_program(None, await request.json())}

    @app.put("/api/programs/{program_id}")
    async def update_program(program_id: int, request: Request):
        if not store.get_program(program_id):
            raise HTTPException(404, "抽取程序不存在")
        _save_program(program_id, await request.json())
        return {"id": program_id}

    @app.post("/api/programs/{program_id}/copy")
    def copy_program(program_id: int):
        program = store.get_program(program_id)
        if not program:
            raise HTTPException(404, "抽取程序不存在")
        name = program["name"] + "副本"
        names = set(store.program_names())
        while name in names:
            name += "2"
        payload = {"name": name, "description": program["description"], "enabled": True, "tables": program["tables"]}
        for table in payload["tables"]:
            table["landing_exists"] = False
        return {"id": _save_program(None, payload)}

    @app.post("/api/programs/{program_id}/enabled")
    async def enable_program(program_id: int, request: Request):
        body = await request.json()
        if not store.get_program(program_id):
            raise HTTPException(404, "抽取程序不存在")
        store.set_program_enabled(program_id, bool(body.get("enabled")))
        return {"ok": True}

    @app.delete("/api/programs/{program_id}")
    def remove_program(program_id: int):
        try:
            store.delete_program(program_id)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        return {"ok": True}

    @app.post("/api/programs/{program_id}/run")
    async def run_program(program_id: int, request: Request):
        program = store.get_program(program_id)
        if not program:
            raise HTTPException(404, "抽取程序不存在")
        if not program["enabled"]:
            raise HTTPException(400, "抽取程序已停用")
        body = await request.json()
        biz_date = _biz_date(body.get("biz_date"))
        return {"id": engine.launch_program(program, biz_date)}

    @app.post("/api/pipelines")
    async def create_pipeline(request: Request):
        return {"id": _save_pipeline(None, await request.json(), True)}

    @app.put("/api/pipelines/{pipeline_id}")
    async def update_pipeline(pipeline_id: int, request: Request):
        current = store.get_pipeline(pipeline_id)
        if not current:
            raise HTTPException(404, "流水线不存在")
        body = await request.json()
        turning_on = not current["enabled"] and bool(body.get("enabled"))
        reset = _schedule_changed(current, body) or turning_on
        return {"id": _save_pipeline(pipeline_id, body, reset)}

    @app.post("/api/pipelines/{pipeline_id}/copy")
    def copy_pipeline(pipeline_id: int):
        pipeline = store.get_pipeline(pipeline_id)
        if not pipeline:
            raise HTTPException(404, "流水线不存在")
        name = pipeline["name"] + "副本"
        names = set(store.pipeline_names())
        while name in names:
            name += "2"
        body = {
            "name": name,
            "description": pipeline["description"],
            "enabled": False,
            "schedule_mode": pipeline["schedule_mode"],
            "schedule": pipeline["schedule"],
            "steps": pipeline["steps"],
        }
        return {"id": _save_pipeline(None, body, True)}

    @app.post("/api/pipelines/{pipeline_id}/enabled")
    async def enable_pipeline(pipeline_id: int, request: Request):
        body = await request.json()
        if not store.get_pipeline(pipeline_id):
            raise HTTPException(404, "流水线不存在")
        store.set_pipeline_enabled(pipeline_id, bool(body.get("enabled")))
        return {"ok": True}

    @app.delete("/api/pipelines/{pipeline_id}")
    def remove_pipeline(pipeline_id: int):
        store.delete_pipeline(pipeline_id)
        return {"ok": True}

    @app.post("/api/pipelines/{pipeline_id}/run")
    async def run_pipeline(pipeline_id: int, request: Request):
        pipeline = store.get_pipeline(pipeline_id)
        if not pipeline:
            raise HTTPException(404, "流水线不存在")
        body = await request.json()
        biz_date = _biz_date(body.get("biz_date"))
        return {"id": engine.launch_pipeline(pipeline, biz_date)}

    @app.get("/api/runs/{run_id}")
    def run_json(run_id: int):
        item = store.get_run(run_id)
        if not item:
            raise HTTPException(404, "运行记录不存在")
        return item

    @app.post("/api/runs/{run_id}/cancel")
    def cancel_run(run_id: int):
        store.request_cancel(run_id)
        return {"ok": True}

    @app.post("/api/runs/{run_id}/rerun")
    async def rerun(run_id: int, request: Request):
        run = store.get_run(run_id)
        if not run:
            raise HTTPException(404, "运行记录不存在")
        body = await request.json()
        biz_date = _biz_date(body.get("biz_date") or run["biz_date"])
        if run["source_type"] == "program":
            program = store.get_program(run["source_id"])
            if not program:
                raise HTTPException(404, "原抽取程序已删除，无法重新执行")
            if not program["enabled"]:
                raise HTTPException(400, "抽取程序已停用")
            return {"id": engine.launch_program(program, biz_date)}
        pipeline = store.get_pipeline(run["source_id"])
        if not pipeline:
            raise HTTPException(404, "原流水线已删除，无法重新执行")
        start = 1
        if body.get("mode") == "failed":
            failed = next((step for step in run["steps"] if step["status"] == "失败"), None)
            if not failed:
                raise HTTPException(400, "这次运行没有失败步骤")
            start = failed["seq"]
        return {"id": engine.launch_pipeline(pipeline, biz_date, parent_run_id=run_id, start_seq=start)}

    @app.put("/api/settings")
    async def save_settings(request: Request):
        body = await request.json()
        limits = {"table_timeout": (5, 240), "proc_timeout": (5, 480), "batch_size": (100, 5000), "grace_minutes": (0, 120)}
        values = {}
        for key, (low, high) in limits.items():
            try:
                value = int(body.get(key))
            except (TypeError, ValueError) as exc:
                raise HTTPException(400, f"{key} 需要填写整数") from exc
            if value < low or value > high:
                raise HTTPException(400, f"{key} 需要在 {low} 到 {high} 之间")
            values[key] = value
        store.save_settings(values)
        return store.settings()

    @app.exception_handler(CatalogError)
    async def catalog_error(_request, exc: CatalogError):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    def _need_oracle():
        if not store.oracle_usable():
            raise HTTPException(409, "Oracle 凭证已过期或尚未配置，请先更新凭证")

    def _password(kind):
        cfg = store.connection_secret(kind)
        return (cfg or {}).get("password")

    def _save_program(program_id, payload):
        try:
            data = normalize_program(payload, store.program_names(), _current_name(store.get_program(program_id)), store.count_programs())
        except CatalogError as exc:
            raise HTTPException(400, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return store.save_program(program_id, data)

    def _save_pipeline(pipeline_id, payload, reset_anchor):
        try:
            data = normalize_pipeline(payload, store.pipeline_names(), store.program_refs(), _current_name(store.get_pipeline(pipeline_id)), store.count_pipelines())
        except CatalogError as exc:
            raise HTTPException(400, str(exc)) from exc
        except (TypeError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from exc
        return store.save_pipeline(pipeline_id, data, reset_anchor)

    def _schedule_changed(current, body):
        return current["schedule_mode"] != body.get("schedule_mode") or current["schedule"] != (body.get("schedule") or {})

    return app


def _port(value):
    try:
        port = int(value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(400, "端口需要是 1 到 65535 的整数") from exc
    if not 1 <= port <= 65535:
        raise HTTPException(400, "端口需要是 1 到 65535 的整数")
    return port


def _biz_date(value):
    if not value:
        return default_biz_date().isoformat()
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError as exc:
        raise HTTPException(400, "业务日期格式不正确") from exc


def _current_name(item):
    return item["name"] if item else None


def default_data_dir() -> Path:
    return Path(os.environ.get("SJ_SYNC_HOME", PACKAGE_ROOT / "data"))


if os.environ.get("SJ_SYNC_EMBEDDED") != "1":
    app = create_app(default_data_dir(), start_scheduler="pytest" not in sys.modules)
