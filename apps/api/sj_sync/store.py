import sqlite3
import threading
from datetime import datetime, timedelta

from sj_sync.catalog import dumps, loads, now_text
from sj_sync.security import load_cipher

DEFAULT_SETTINGS = {
    "table_timeout": "60",
    "proc_timeout": "120",
    "batch_size": "1000",
    "grace_minutes": "30",
}


class Store:
    def __init__(self, db_path, key_path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.cipher = load_cipher(key_path)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._init()

    def _init(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS connection (
              kind TEXT PRIMARY KEY, name TEXT, host TEXT, port INTEGER, ident_type TEXT,
              service_name TEXT, username TEXT, password_enc TEXT, expire_at TEXT,
              jumpserver_url TEXT, note TEXT, client_lib TEXT, last_test_at TEXT, last_test_ok INTEGER,
              last_test_message TEXT
            );
            CREATE TABLE IF NOT EXISTS program (
              id INTEGER PRIMARY KEY, name TEXT UNIQUE, description TEXT, enabled INTEGER,
              created_at TEXT, updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS program_table (
              id INTEGER PRIMARY KEY, program_id INTEGER, seq INTEGER, source_schema TEXT,
              source_table TEXT, target_db TEXT, target_table TEXT, mode TEXT,
              pk_columns TEXT, watermark_column TEXT, columns_json TEXT,
              source_kind TEXT, source_sql TEXT
            );
            CREATE TABLE IF NOT EXISTS watermark (
              program_id INTEGER, source_schema TEXT, source_table TEXT, value TEXT,
              value_type TEXT, updated_at TEXT,
              PRIMARY KEY (program_id, source_schema, source_table)
            );
            CREATE TABLE IF NOT EXISTS pipeline (
              id INTEGER PRIMARY KEY, name TEXT UNIQUE, description TEXT, enabled INTEGER,
              schedule_mode TEXT, schedule_json TEXT, schedule_anchor TEXT,
              created_at TEXT, updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS pipeline_step (
              id INTEGER PRIMARY KEY, pipeline_id INTEGER, seq INTEGER, step_type TEXT,
              program_id INTEGER, proc_db TEXT, proc_name TEXT, param_mode TEXT,
              const_value TEXT, display_name TEXT, params_json TEXT
            );
            CREATE TABLE IF NOT EXISTS run (
              id INTEGER PRIMARY KEY, source_type TEXT, source_id INTEGER, name_snapshot TEXT,
              trigger_mode TEXT, plan_time TEXT, biz_date TEXT, status TEXT, started_at TEXT,
              ended_at TEXT, error TEXT, parent_run_id INTEGER, cancel_requested INTEGER DEFAULT 0,
              created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS run_step (
              id INTEGER PRIMARY KEY, run_id INTEGER, seq INTEGER, step_type TEXT,
              name_snapshot TEXT, ref_id INTEGER, status TEXT, started_at TEXT, ended_at TEXT,
              error TEXT, detail_json TEXT
            );
            CREATE TABLE IF NOT EXISTS setting (key TEXT PRIMARY KEY, value TEXT);
            """
        )
        columns = {row[1] for row in self.conn.execute("PRAGMA table_info(connection)")}
        if "client_lib" not in columns:
            self.conn.execute("ALTER TABLE connection ADD COLUMN client_lib TEXT")
        table_columns = {row[1] for row in self.conn.execute("PRAGMA table_info(program_table)")}
        if "source_kind" not in table_columns:
            self.conn.execute("ALTER TABLE program_table ADD COLUMN source_kind TEXT")
        if "source_sql" not in table_columns:
            self.conn.execute("ALTER TABLE program_table ADD COLUMN source_sql TEXT")
        step_columns = {row[1] for row in self.conn.execute("PRAGMA table_info(pipeline_step)")}
        if "params_json" not in step_columns:
            self.conn.execute("ALTER TABLE pipeline_step ADD COLUMN params_json TEXT")
        self.conn.commit()

    def _write(self, fn):
        with self._lock:
            try:
                result = fn()
                self.conn.commit()
                return result
            except Exception:
                self.conn.rollback()
                raise

    def _read(self, fn):
        with self._lock:
            return fn()

    def save_connection(self, kind, fields, password):
        def run():
            current = self.conn.execute("SELECT password_enc FROM connection WHERE kind=?", (kind,)).fetchone()
            if password:
                stored = self.cipher.encrypt(password.encode()).decode()
            elif current:
                stored = current["password_enc"]
            else:
                raise ValueError("请填写密码")
            self.conn.execute(
                """
                INSERT INTO connection
                  (kind, name, host, port, ident_type, service_name, username, password_enc,
                   expire_at, jumpserver_url, note, client_lib, last_test_at, last_test_ok, last_test_message)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(kind) DO UPDATE SET
                  name=excluded.name, host=excluded.host, port=excluded.port,
                  ident_type=excluded.ident_type, service_name=excluded.service_name,
                  username=excluded.username, password_enc=excluded.password_enc,
                  expire_at=excluded.expire_at, jumpserver_url=excluded.jumpserver_url,
                  note=excluded.note, client_lib=excluded.client_lib
                """,
                (
                    kind, fields.get("name"), fields.get("host"), int(fields.get("port")),
                    fields.get("ident_type"), fields.get("service_name"), fields.get("username"), stored,
                    fields.get("expire_at"), fields.get("jumpserver_url"), fields.get("note"),
                    (fields.get("client_lib") or "").strip() or None, None, None, None,
                ),
            )
        self._write(run)

    def connection_secret(self, kind):
        def run():
            row = self.conn.execute("SELECT * FROM connection WHERE kind=?", (kind,)).fetchone()
            if not row or not row["password_enc"]:
                return None
            data = dict(row)
            data["password"] = self.cipher.decrypt(row["password_enc"].encode()).decode()
            data.pop("password_enc", None)
            return data
        return self._read(run)

    def connection_public(self, kind):
        def run():
            row = self.conn.execute("SELECT * FROM connection WHERE kind=?", (kind,)).fetchone()
            if not row:
                return None
            data = dict(row)
            data["password_set"] = bool(data.pop("password_enc", None))
            data["status"] = self._oracle_status(data) if kind == "oracle" else self._mysql_status(data)
            return data
        return self._read(run)

    def mark_test(self, kind, ok, message):
        self._write(lambda: self.conn.execute(
            "UPDATE connection SET last_test_at=?, last_test_ok=?, last_test_message=? WHERE kind=?",
            (now_text(), 1 if ok else 0, (message or "")[:500], kind),
        ))

    def _oracle_status(self, row):
        expire = row.get("expire_at")
        try:
            expires = datetime.fromisoformat(expire) if expire else None
        except ValueError:
            expires = None
        if expires is None or expires <= datetime.now():
            return "已过期"
        if row.get("last_test_ok") == 0:
            return "未通过测试"
        if expires - datetime.now() < timedelta(hours=8):
            return "即将过期"
        return "有效"

    def _mysql_status(self, row):
        if row.get("last_test_ok") == 1:
            return "连通"
        if row.get("last_test_ok") == 0:
            return "失败"
        return "未测试"

    def oracle_usable(self):
        row = self.connection_public("oracle")
        return bool(row and row["status"] in {"有效", "即将过期", "未通过测试"})

    def program_names(self):
        return self._read(lambda: [row["name"] for row in self.conn.execute("SELECT name FROM program")])

    def count_programs(self):
        return self._read(lambda: self.conn.execute("SELECT COUNT(*) c FROM program").fetchone()["c"])

    def save_program(self, program_id, data):
        def run():
            moment = now_text()
            if program_id:
                self.conn.execute(
                    "UPDATE program SET name=?, description=?, enabled=?, updated_at=? WHERE id=?",
                    (data["name"], data["description"], data["enabled"], moment, program_id),
                )
                self.conn.execute("DELETE FROM program_table WHERE program_id=?", (program_id,))
                target = program_id
            else:
                cur = self.conn.execute(
                    "INSERT INTO program (name, description, enabled, created_at, updated_at) VALUES (?,?,?,?,?)",
                    (data["name"], data["description"], data["enabled"], moment, moment),
                )
                target = cur.lastrowid
            for table in data["tables"]:
                self.conn.execute(
                    """
                    INSERT INTO program_table
                      (program_id, seq, source_schema, source_table, target_db, target_table,
                       mode, pk_columns, watermark_column, columns_json, source_kind, source_sql)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        target, table["seq"], table["source_schema"], table["source_table"],
                        table["target_db"], table["target_table"], table["mode"],
                        dumps(table["pk_columns"]), table["watermark_column"], dumps(table["columns"]),
                        table.get("source_kind") or "table", table.get("source_sql"),
                    ),
                )
            return target
        return self._write(run)

    def list_programs(self):
        def run():
            rows = []
            for program in self.conn.execute("SELECT * FROM program ORDER BY updated_at DESC"):
                item = dict(program)
                tables = self.conn.execute("SELECT mode FROM program_table WHERE program_id=?", (program["id"],)).fetchall()
                modes = {row["mode"] for row in tables}
                item["table_count"] = len(tables)
                item["mode_label"] = "混合" if len(modes) > 1 else ("增量" if "incremental" in modes else "全量" if modes else "—")
                item["used_by"] = [row["name"] for row in self.conn.execute(
                    "SELECT DISTINCT p.name FROM pipeline_step s JOIN pipeline p ON p.id=s.pipeline_id WHERE s.program_id=?",
                    (program["id"],),
                )]
                last = self.conn.execute(
                    "SELECT status, COALESCE(started_at, created_at) started_at FROM run WHERE source_type='program' AND source_id=? ORDER BY id DESC LIMIT 1",
                    (program["id"],),
                ).fetchone()
                item["last_run"] = f"{last['started_at'][5:16].replace('T', ' ')} {last['status']}" if last else "从未运行"
                item["last_status"] = last["status"] if last else "从未运行"
                rows.append(item)
            return rows
        return self._read(run)

    def get_program(self, program_id):
        def run():
            program = self.conn.execute("SELECT * FROM program WHERE id=?", (program_id,)).fetchone()
            if not program:
                return None
            item = dict(program)
            item["tables"] = []
            for table in self.conn.execute("SELECT * FROM program_table WHERE program_id=? ORDER BY seq", (program_id,)):
                row = dict(table)
                row["pk_columns"] = loads(row.pop("pk_columns"), [])
                row["columns"] = loads(row.pop("columns_json"), [])
                row["source_kind"] = row.get("source_kind") or "table"
                item["tables"].append(row)
            return item
        return self._read(run)

    def set_program_enabled(self, program_id, enabled):
        self._write(lambda: self.conn.execute(
            "UPDATE program SET enabled=?, updated_at=? WHERE id=?",
            (1 if enabled else 0, now_text(), program_id),
        ))

    def delete_program(self, program_id):
        def run():
            used = [row["name"] for row in self.conn.execute(
                "SELECT DISTINCT p.name FROM pipeline_step s JOIN pipeline p ON p.id=s.pipeline_id WHERE s.program_id=?",
                (program_id,),
            )]
            if used:
                raise ValueError("仍被流水线「" + "、".join(used) + "」引用，不能删除")
            self.conn.execute("DELETE FROM program_table WHERE program_id=?", (program_id,))
            self.conn.execute("DELETE FROM watermark WHERE program_id=?", (program_id,))
            self.conn.execute("DELETE FROM program WHERE id=?", (program_id,))
        self._write(run)

    def pipeline_names(self):
        return self._read(lambda: [row["name"] for row in self.conn.execute("SELECT name FROM pipeline")])

    def count_pipelines(self):
        return self._read(lambda: self.conn.execute("SELECT COUNT(*) c FROM pipeline").fetchone()["c"])

    def program_refs(self):
        return self._read(lambda: [dict(row) for row in self.conn.execute("SELECT id, name, enabled FROM program")])

    def save_pipeline(self, pipeline_id, data, reset_anchor):
        def run():
            moment = now_text()
            if pipeline_id:
                current = self.conn.execute("SELECT schedule_anchor FROM pipeline WHERE id=?", (pipeline_id,)).fetchone()
                anchor = moment if reset_anchor else (current["schedule_anchor"] if current else moment)
                self.conn.execute(
                    """
                    UPDATE pipeline SET name=?, description=?, enabled=?, schedule_mode=?, schedule_json=?,
                      schedule_anchor=?, updated_at=? WHERE id=?
                    """,
                    (data["name"], data["description"], data["enabled"], data["schedule_mode"], dumps(data["schedule"]), anchor, moment, pipeline_id),
                )
                self.conn.execute("DELETE FROM pipeline_step WHERE pipeline_id=?", (pipeline_id,))
                target = pipeline_id
            else:
                cur = self.conn.execute(
                    """
                    INSERT INTO pipeline
                      (name, description, enabled, schedule_mode, schedule_json, schedule_anchor, created_at, updated_at)
                    VALUES (?,?,?,?,?,?,?,?)
                    """,
                    (data["name"], data["description"], data["enabled"], data["schedule_mode"], dumps(data["schedule"]), moment, moment, moment),
                )
                target = cur.lastrowid
            for step in data["steps"]:
                self.conn.execute(
                    """
                    INSERT INTO pipeline_step
                      (pipeline_id, seq, step_type, program_id, proc_db, proc_name, param_mode, const_value, display_name, params_json)
                    VALUES (?,?,?,?,?,?,?,?,?,?)
                    """,
                    (target, step["seq"], step["step_type"], step["program_id"], step["proc_db"], step["proc_name"], step["param_mode"], step["const_value"], step["display_name"], dumps(step.get("params") or [])),
                )
            return target
        return self._write(run)

    def list_pipelines(self):
        return self._read(lambda: [self._pipeline_row(row) for row in self.conn.execute("SELECT * FROM pipeline ORDER BY updated_at DESC")])

    def get_pipeline(self, pipeline_id):
        def run():
            pipeline = self.conn.execute("SELECT * FROM pipeline WHERE id=?", (pipeline_id,)).fetchone()
            if not pipeline:
                return None
            item = self._pipeline_row(pipeline)
            item["steps"] = []
            for step in self.conn.execute("SELECT * FROM pipeline_step WHERE pipeline_id=? ORDER BY seq", (pipeline_id,)):
                row = dict(step)
                row["params"] = loads(row.pop("params_json", None), None)
                if row["params"] is None:
                    row["params"] = _legacy_params(row)
                if row["program_id"]:
                    program = self.conn.execute("SELECT name FROM program WHERE id=?", (row["program_id"],)).fetchone()
                    row["program_name"] = program["name"] if program else "已删除的抽取程序"
                    row["table_count"] = self.conn.execute(
                        "SELECT COUNT(*) c FROM program_table WHERE program_id=?", (row["program_id"],)
                    ).fetchone()["c"]
                item["steps"].append(row)
            return item
        return self._read(run)

    def _pipeline_row(self, pipeline):
        item = dict(pipeline)
        item["schedule"] = loads(item.pop("schedule_json"), {})
        item["step_count"] = self.conn.execute("SELECT COUNT(*) c FROM pipeline_step WHERE pipeline_id=?", (pipeline["id"],)).fetchone()["c"]
        last = self.conn.execute(
            "SELECT status FROM run WHERE source_type='pipeline' AND source_id=? ORDER BY id DESC LIMIT 1",
            (pipeline["id"],),
        ).fetchone()
        item["last_status"] = last["status"] if last else "从未运行"
        return item

    def scheduled_pipelines(self):
        def run():
            rows = []
            for pipeline in self.conn.execute("SELECT * FROM pipeline WHERE enabled=1 AND schedule_mode!='off'"):
                item = dict(pipeline)
                item["schedule"] = loads(item.pop("schedule_json"), {})
                rows.append(item)
            return rows
        return self._read(run)

    def set_pipeline_enabled(self, pipeline_id, enabled):
        def run():
            if enabled:
                self.conn.execute(
                    "UPDATE pipeline SET enabled=1, schedule_anchor=?, updated_at=? WHERE id=?",
                    (now_text(), now_text(), pipeline_id),
                )
            else:
                self.conn.execute("UPDATE pipeline SET enabled=0, updated_at=? WHERE id=?", (now_text(), pipeline_id))
        self._write(run)

    def delete_pipeline(self, pipeline_id):
        def run():
            self.conn.execute("DELETE FROM pipeline_step WHERE pipeline_id=?", (pipeline_id,))
            self.conn.execute("DELETE FROM pipeline WHERE id=?", (pipeline_id,))
        self._write(run)

    def recorded_plans(self, pipeline_id):
        def run():
            return {
                row["plan_time"]
                for row in self.conn.execute(
                    "SELECT plan_time FROM run WHERE source_type='pipeline' AND source_id=? AND plan_time IS NOT NULL",
                    (pipeline_id,),
                )
            }
        return self._read(run)

    def has_active_run(self):
        return self._read(lambda: self.conn.execute(
            "SELECT 1 FROM run WHERE status IN ('排队中','执行中') LIMIT 1"
        ).fetchone() is not None)

    def create_run(self, source_type, source_id, name, trigger, plan_time, biz_date, status, error, steps, parent_run_id=None):
        def run():
            moment = now_text()
            finished = status not in {"排队中", "执行中"}
            cur = self.conn.execute(
                """
                INSERT INTO run
                  (source_type, source_id, name_snapshot, trigger_mode, plan_time, biz_date, status,
                   started_at, ended_at, error, parent_run_id, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (source_type, source_id, name, trigger, plan_time, biz_date, status, moment if finished else None, moment if finished else None, error, parent_run_id, moment),
            )
            run_id = cur.lastrowid
            for step in steps:
                self.conn.execute(
                    "INSERT INTO run_step (run_id, seq, step_type, name_snapshot, ref_id, status, detail_json) VALUES (?,?,?,?,?,?,?)",
                    (run_id, step["seq"], step["step_type"], step["name"], step.get("ref_id"), step.get("status") or "未执行", step.get("detail")),
                )
            return run_id
        return self._write(run)

    def list_runs(self, status=None, trigger=None, query=None):
        def run():
            sql = "SELECT * FROM run WHERE 1=1"
            args = []
            if status and status != "all":
                sql += " AND status=?"
                args.append(status)
            if trigger and trigger != "all":
                sql += " AND trigger_mode=?"
                args.append(trigger)
            if query:
                sql += " AND name_snapshot LIKE ?"
                args.append(f"%{query}%")
            sql += " ORDER BY id DESC LIMIT 200"
            rows = []
            for item in self.conn.execute(sql, args):
                row = dict(item)
                failed = self.conn.execute(
                    "SELECT name_snapshot FROM run_step WHERE run_id=? AND status='失败' ORDER BY seq LIMIT 1",
                    (item["id"],),
                ).fetchone()
                if failed:
                    row["failed_step"] = failed["name_snapshot"]
                elif row["error"] in {"Oracle 凭证已过期", "错过计划时间", "已有运行正在进行"}:
                    row["failed_step"] = row["error"]
                else:
                    row["failed_step"] = "—"
                row["duration"] = _duration(row["started_at"], row["ended_at"])
                rows.append(row)
            return rows
        return self._read(run)

    def get_run(self, run_id):
        def run():
            item = self.conn.execute("SELECT * FROM run WHERE id=?", (run_id,)).fetchone()
            if not item:
                return None
            data = dict(item)
            data["duration"] = _duration(data["started_at"], data["ended_at"])
            data["steps"] = []
            for step in self.conn.execute("SELECT * FROM run_step WHERE run_id=? ORDER BY seq", (run_id,)):
                row = dict(step)
                row["detail"] = loads(row.pop("detail_json"), None)
                data["steps"].append(row)
            data["progress"] = _progress(data)
            return data
        return self._read(run)

    def mark_run(self, run_id, status, error=None, started=False):
        def run():
            if started:
                self.conn.execute(
                    "UPDATE run SET status=?, started_at=COALESCE(started_at, ?) WHERE id=?",
                    (status, now_text(), run_id),
                )
            else:
                self.conn.execute(
                    "UPDATE run SET status=?, error=?, ended_at=? WHERE id=?",
                    (status, error, now_text(), run_id),
                )
        self._write(run)

    def mark_step(self, run_id, seq, status, error=None, detail=None, started=False):
        def run():
            if started:
                self.conn.execute(
                    "UPDATE run_step SET status=?, started_at=COALESCE(started_at, ?) WHERE run_id=? AND seq=?",
                    (status, now_text(), run_id, seq),
                )
            elif detail is not None:
                self.conn.execute(
                    "UPDATE run_step SET status=?, error=?, detail_json=?, ended_at=? WHERE run_id=? AND seq=?",
                    (status, error, dumps(detail), now_text(), run_id, seq),
                )
            else:
                self.conn.execute(
                    "UPDATE run_step SET status=?, error=?, ended_at=? WHERE run_id=? AND seq=?",
                    (status, error, now_text(), run_id, seq),
                )
        self._write(run)

    def update_step_detail(self, run_id, seq, detail):
        self._write(lambda: self.conn.execute(
            "UPDATE run_step SET detail_json=? WHERE run_id=? AND seq=?",
            (dumps(detail), run_id, seq),
        ))

    def request_cancel(self, run_id):
        self._write(lambda: self.conn.execute(
            "UPDATE run SET cancel_requested=1 WHERE id=? AND status IN ('排队中','执行中')",
            (run_id,),
        ))

    def cancel_requested(self, run_id):
        return self._read(lambda: bool(self.conn.execute("SELECT cancel_requested FROM run WHERE id=?", (run_id,)).fetchone()["cancel_requested"]))

    def mark_interrupted(self):
        def run():
            rows = self.conn.execute("SELECT id FROM run WHERE status IN ('排队中','执行中')").fetchall()
            for row in rows:
                self.conn.execute("UPDATE run SET status='失败', error='平台中断', ended_at=? WHERE id=?", (now_text(), row["id"]))
                self.conn.execute(
                    "UPDATE run_step SET status='失败', error='平台中断', ended_at=? WHERE run_id=? AND status IN ('未执行','执行中','排队中')",
                    (now_text(), row["id"]),
                )
        self._write(run)

    def watermark(self, program_id, schema, table):
        def run():
            row = self.conn.execute(
                "SELECT value, value_type FROM watermark WHERE program_id=? AND source_schema=? AND source_table=?",
                (program_id, schema, table),
            ).fetchone()
            return (row["value"], row["value_type"]) if row else None
        return self._read(run)

    def set_watermark(self, program_id, schema, table, value, value_type):
        self._write(lambda: self.conn.execute(
            """
            INSERT INTO watermark (program_id, source_schema, source_table, value, value_type, updated_at)
            VALUES (?,?,?,?,?,?)
            ON CONFLICT(program_id, source_schema, source_table)
            DO UPDATE SET value=excluded.value, value_type=excluded.value_type, updated_at=excluded.updated_at
            """,
            (program_id, schema, table, value, value_type, now_text()),
        ))

    def dashboard(self):
        today = datetime.now().strftime("%Y-%m-%d")
        failed_today = self._read(lambda: self.conn.execute(
            "SELECT COUNT(*) c FROM run WHERE status='失败' AND substr(COALESCE(started_at, created_at), 1, 10)=?",
            (today,),
        ).fetchone()["c"])
        return {
            "pipelines": self.list_pipelines(),
            "recent_runs": self.list_runs()[:8],
            "failed_today": failed_today,
            "mysql": self.connection_public("mysql"),
        }

    def settings(self):
        def run():
            found = {row["key"]: row["value"] for row in self.conn.execute("SELECT key, value FROM setting")}
            merged = dict(DEFAULT_SETTINGS)
            merged.update(found)
            return {key: int(value) for key, value in merged.items()}
        return self._read(run)

    def save_settings(self, values):
        def run():
            for key, value in values.items():
                self.conn.execute(
                    "INSERT INTO setting (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, str(int(value))),
                )
        self._write(run)


def _legacy_params(step):
    mode = step.get("param_mode") or "none"
    if mode == "biz_date":
        return [{"name": "", "kind": "biz_date", "value": ""}]
    if mode == "const":
        return [{"name": "", "kind": "const", "value": step.get("const_value") or ""}]
    return []


def _progress(run):
    steps = run.get("steps") or []
    total = len(steps) or 1
    done_status = {"成功", "失败", "已取消", "沿用上次成功", "跳过"}
    finished = 0
    current = None
    message = ""
    for step in steps:
        status = step.get("status")
        if status in done_status:
            finished += 1
            continue
        if status == "执行中":
            current = step
            tables = (step.get("detail") or {}).get("tables") or []
            if tables:
                done_tables = sum(1 for item in tables if item.get("status") in {"成功", "失败", "已取消"})
                active = next((item for item in tables if item.get("status") == "执行中"), None)
                finished += done_tables / max(len(tables), 1)
                if active:
                    message = f"正在处理 {active.get('source') or step.get('name_snapshot')}，已读取 {active.get('read') or 0} 行，写入 {active.get('written') or 0} 行"
                else:
                    message = f"正在执行 {step.get('name_snapshot')}"
            elif step.get("step_type") == "procedure":
                message = f"正在调用存储过程 {step.get('name_snapshot')}"
            else:
                message = f"正在执行 {step.get('name_snapshot')}"
            break
        if status in {"排队中", "未执行"} and run.get("status") in {"排队中", "执行中"}:
            message = "排队等待执行" if run.get("status") == "排队中" else f"等待执行 {step.get('name_snapshot')}"
            break
    percent = 100 if run.get("status") in {"成功", "失败", "已取消", "未执行", "跳过"} and run.get("status") != "排队中" else int(min(99 if run.get("status") in {"排队中", "执行中"} else 100, round(finished / total * 100)))
    if run.get("status") == "成功":
        percent = 100
        message = message or "全部步骤已完成"
    elif run.get("status") == "失败":
        message = run.get("error") or message or "执行失败"
    elif run.get("status") == "已取消":
        message = "使用人取消了运行"
    elif run.get("status") == "排队中":
        percent = 0
        message = "排队等待执行"
    return {"percent": percent, "finished_steps": sum(1 for step in steps if step.get("status") in done_status), "total_steps": len(steps), "message": message, "current_step": (current or {}).get("name_snapshot")}


def _duration(started, ended):
    if not started or not ended:
        return "—"
    seconds = int((datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds())
    if seconds < 60:
        return f"{seconds} 秒"
    return f"{seconds // 60} 分"
