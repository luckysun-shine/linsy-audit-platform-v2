import os
from datetime import datetime, timedelta

os.environ.setdefault("SJ_SYNC_EMBEDDED", "1")

from sj_sync import jdbc_runtime  # noqa: E402
from sj_sync.engine import Engine  # noqa: E402
from sj_sync.schedule import latest_due  # noqa: E402
from sj_sync.store import Store  # noqa: E402
from sj_sync.catalog import normalize_pipeline, normalize_program  # noqa: E402
from sj_sync.identifiers import check_ident  # noqa: E402
from sj_sync.params import eval_expr, resolve_params  # noqa: E402
from sj_sync.query_sql import check_select_sql  # noqa: E402
from sj_sync.typing_map import map_oracle_type  # noqa: E402


def _drivers(tmp_path, monkeypatch, *names):
    root = tmp_path / "drivers" / "maven" / "com.oracle.database.jdbc"
    root.mkdir(parents=True)
    for name in names:
        (root / name).write_bytes(b"jar")
    monkeypatch.delenv("ORACLE_JDBC_JAR", raising=False)
    monkeypatch.setattr(jdbc_runtime, "driver_search_dirs", lambda: [(tmp_path / "drivers", "宿主机 DBeaver")])
    return root


def test_driver_discovery_prefers_newest_ojdbc(tmp_path, monkeypatch):
    root = _drivers(tmp_path, monkeypatch, "ojdbc8-19.8.0.0.jar", "ojdbc11-23.5.0.24.07.jar", "ojdbc11-23.5.0.24.07-sources.jar")
    assert jdbc_runtime.locate_jdbc_jar() == str(root / "ojdbc11-23.5.0.24.07.jar")


def test_host_driver_path_falls_back_inside_container(tmp_path, monkeypatch):
    root = _drivers(tmp_path, monkeypatch, "ojdbc8-19.8.0.0.jar", "ojdbc11-23.5.0.24.07.jar")
    found = jdbc_runtime.resolve_jdbc_jar(r"C:\Users\me\AppData\Roaming\DBeaverData\drivers\ojdbc8-19.8.0.0.jar")
    assert found["path"] == str(root / "ojdbc8-19.8.0.0.jar")
    assert found["fallback"] is True


def test_jdbc_timezone_defaults_to_shanghai(monkeypatch):
    monkeypatch.delenv("ORACLE_JDBC_TIMEZONE", raising=False)
    monkeypatch.delenv("ORACLE_JDBC_TIMEZONE_AS_REGION", raising=False)
    assert jdbc_runtime.jdbc_timezone() == "Asia/Shanghai"
    assert jdbc_runtime.timezone_as_region() == "false"


def test_long_running_schedule_keeps_firing():
    now = datetime(2026, 12, 28, 10, 0, 30)
    anchor = now - timedelta(days=60)
    due = latest_due(now, "interval", {"hours": 1, "start": "00:00", "end": "23:59"}, anchor)
    assert due == datetime(2026, 12, 28, 10, 0)


def test_decimal_scale_never_exceeds_precision():
    assert map_oracle_type("NUMBER", 2, 4)[0] == "DECIMAL(4,4)"


def test_unconstrained_number_keeps_decimals():
    mysql_type, warning, supported, selected = map_oracle_type("NUMBER")
    assert mysql_type == "DECIMAL(38,10)"
    assert supported and selected
    assert "DECIMAL" in (warning or "")


def test_chinese_identifiers_are_accepted():
    assert check_ident("审计库", "库") == "审计库"
    assert check_ident("生成日报", "存储过程") == "生成日报"


def test_procedure_expression_formats_biz_date():
    assert eval_expr("DATE_FORMAT(biz_date, '%Y%m%d')", "2026-12-30") == "20261230"
    assert resolve_params([
        {"kind": "expr", "value": "DATE_FORMAT(biz_date, '%Y-%m-%d')"},
        {"kind": "const", "value": "SHOP"},
    ], "2026-12-30") == ["2026-12-30", "SHOP"]


def test_query_sql_only_allows_select():
    assert check_select_sql("SELECT id FROM t") == "SELECT id FROM t"
    try:
        check_select_sql("DELETE FROM t")
        raise AssertionError("should reject write sql")
    except ValueError:
        pass


def test_pipeline_accepts_chinese_procedure_and_params():
    data = normalize_pipeline({
        "name": "日报",
        "enabled": True,
        "schedule_mode": "off",
        "steps": [{
            "step_type": "procedure",
            "proc_db": "审计库",
            "proc_name": "生成日报",
            "params": [
                {"kind": "expr", "value": "DATE_FORMAT(biz_date, '%Y%m%d')"},
                {"kind": "const", "value": "1"},
            ],
        }],
    }, set(), [])
    assert data["steps"][0]["proc_db"] == "审计库"
    assert data["steps"][0]["params"][1]["value"] == "1"


def test_program_accepts_query_source():
    data = normalize_program({
        "name": "查询落地",
        "enabled": True,
        "tables": [{
            "source_kind": "query",
            "source_table": "query_1",
            "source_sql": "SELECT id, amt FROM sales",
            "target_db": "sj_stg",
            "target_table": "stg_sales",
            "mode": "full",
            "columns": [{"name": "id", "oracle_type": "NUMBER", "precision": 10, "scale": 0, "mysql_type": "BIGINT", "selected": True}],
        }],
    }, set())
    assert data["tables"][0]["source_kind"] == "query"
    assert data["tables"][0]["source_schema"] == "__query__"


def _engine(tmp_path, fetch):
    store = Store(tmp_path / "s.db", tmp_path / "k")
    store.save_connection("oracle", {"host": "h", "port": 1, "username": "u", "expire_at": "2999-01-01T00:00"}, "p")
    program_id = store.save_program(None, {
        "name": "p", "description": "", "enabled": 1,
        "tables": [{
            "seq": 1, "source_schema": "S", "source_table": "T", "target_db": "d", "target_table": "t",
            "mode": "full", "pk_columns": [], "watermark_column": None,
            "columns": [{"name": "ID", "oracle_type": "NUMBER", "mysql_type": "BIGINT", "selected": True}],
        }],
    })

    class Source:
        def fetch(self, *_args):
            return fetch()

    class Target:
        truncated = 0

        def column_names(self, *_args):
            return ["ID"]

        def truncate(self, *_args):
            self.truncated += 1

        def insert(self, *_args):
            store.request_cancel(1)

    target = Target()
    engine = Engine(store, Source, lambda: target)
    run_id = engine.launch_program(store.get_program(program_id), "2026-12-27", start_thread=False)
    return store, engine, target, run_id


def test_failed_source_keeps_target_rows(tmp_path):
    def fetch():
        raise RuntimeError("boom")
        yield []

    store, engine, target, run_id = _engine(tmp_path, fetch)
    engine.execute(run_id)
    assert store.get_run(run_id)["status"] == "失败"
    assert target.truncated == 0


def test_cancel_during_extract_is_recorded_as_cancelled(tmp_path):
    def fetch():
        yield [{"ID": 1}]
        yield [{"ID": 2}]

    store, engine, _target, run_id = _engine(tmp_path, fetch)
    engine.execute(run_id)
    assert store.get_run(run_id)["status"] == "已取消"


def test_sync_api_serves_requests(tmp_path):
    import json
    import socket
    import threading
    import time
    import urllib.request as http_client

    import uvicorn

    from sj_sync.app import create_app

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(tmp_path, start_scheduler=False), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 10
        while not server.started and time.time() < deadline:
            time.sleep(0.05)
        base = f"http://127.0.0.1:{port}"
        with http_client.urlopen(f"{base}/api/overview", timeout=5) as response:
            assert json.load(response)["program_count"] == 0
        with http_client.urlopen(f"{base}/api/settings", timeout=5) as response:
            settings = json.load(response)
        settings["batch_size"] = 500
        update = http_client.Request(f"{base}/api/settings", data=json.dumps(settings).encode(), method="PUT",
                                     headers={"Content-Type": "application/json"})
        with http_client.urlopen(update, timeout=5) as response:
            assert response.status == 200
        with http_client.urlopen(f"{base}/api/settings", timeout=5) as response:
            assert int(json.load(response)["batch_size"]) == 500
        with http_client.urlopen(f"{base}/", timeout=5) as response:
            assert response.status == 200
    finally:
        server.should_exit = True
        thread.join(timeout=5)
