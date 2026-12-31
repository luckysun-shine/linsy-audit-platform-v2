import threading
from datetime import date, datetime, timedelta
from decimal import Decimal

from sj_sync.catalog import loads
from sj_sync.params import resolve_params
from sj_sync.security import public_error
from sj_sync.typing_map import clean_mysql_type, fit_mysql_types, map_oracle_type


class Cancelled(RuntimeError):
    pass


class Engine:
    def __init__(self, store, source_factory, target_factory):
        self.store = store
        self.source_factory = source_factory
        self.target_factory = target_factory
        self._lock = threading.Lock()

    def launch_program(self, program, biz_date, trigger="手动", start_thread=True):
        steps = [self._extract_step(program)]
        return self._launch("program", program["id"], program["name"], trigger, None, biz_date, steps, True, start_thread=start_thread)

    def launch_pipeline(self, pipeline, biz_date, trigger="手动", plan_time=None, parent_run_id=None, start_seq=1, start_thread=True):
        steps = []
        needs_oracle = False
        for step in pipeline["steps"]:
            if step["step_type"] == "extract":
                needs_oracle = True
                program = self.store.get_program(step["program_id"])
                name = program["name"] if program else "已删除的抽取程序"
                steps.append({"seq": step["seq"], "step_type": "extract", "name": name, "ref_id": step["program_id"], "status": "沿用上次成功" if step["seq"] < start_seq else "未执行"})
            else:
                steps.append({"seq": step["seq"], "step_type": "procedure", "name": step.get("display_name") or step["proc_name"], "ref_id": None, "status": "沿用上次成功" if step["seq"] < start_seq else "未执行"})
        if any(step["seq"] >= start_seq and step["step_type"] == "extract" for step in steps):
            needs_oracle = True
        else:
            needs_oracle = False
        return self._launch("pipeline", pipeline["id"], pipeline["name"], trigger, plan_time, biz_date, steps, needs_oracle, parent_run_id, start_seq, start_thread)

    def record_miss(self, pipeline, biz_date, plan_time):
        with self._lock:
            if plan_time in self.store.recorded_plans(pipeline["id"]):
                return None
            return self.store.create_run("pipeline", pipeline["id"], pipeline["name"], "定时", plan_time, biz_date, "未执行", "错过计划时间", [
                {"seq": 1, "step_type": "check", "name": "计划时间", "status": "未执行"}
            ])

    def _launch(self, source_type, source_id, name, trigger, plan_time, biz_date, steps, needs_oracle, parent_run_id=None, start_seq=1, start_thread=True):
        with self._lock:
            if needs_oracle and not self.store.oracle_usable():
                return self.store.create_run(source_type, source_id, name, trigger, plan_time, biz_date, "未执行", "Oracle 凭证已过期", [
                    {"seq": 1, "step_type": "check", "name": "凭证检查", "status": "未执行"}
                ])
            if self.store.has_active_run():
                return self.store.create_run(source_type, source_id, name, trigger, plan_time, biz_date, "跳过", "已有运行正在进行", [
                    {"seq": 1, "step_type": "check", "name": "并发检查", "status": "跳过"}
                ])
            run_id = self.store.create_run(source_type, source_id, name, trigger, plan_time, biz_date, "排队中", None, steps, parent_run_id)
        if start_thread:
            threading.Thread(target=self.execute, args=(run_id, start_seq), daemon=True).start()
        return run_id

    def execute(self, run_id, start_seq=1):
        run = self.store.get_run(run_id)
        if run["status"] != "排队中":
            return
        self.store.mark_run(run_id, "执行中", started=True)
        settings = self.store.settings()
        try:
            source = self.source_factory() if any(step["step_type"] == "extract" and step["seq"] >= start_seq for step in run["steps"]) else None
            target = self.target_factory()
            for step in run["steps"]:
                if step["status"] == "沿用上次成功":
                    continue
                if self.store.cancel_requested(run_id):
                    self._cancel_from(run_id, step["seq"])
                    return
                self.store.mark_step(run_id, step["seq"], "执行中", started=True)
                try:
                    detail = self._run_step(run, step, source, target, settings)
                except Cancelled:
                    self.store.mark_step(run_id, step["seq"], "已取消", error="使用人取消了运行")
                    self._cancel_from(run_id, step["seq"] + 1, finish=False)
                    self.store.mark_run(run_id, "已取消", "使用人取消了运行")
                    return
                except Exception as exc:
                    secrets = self._secrets()
                    message = public_error(exc, *secrets)
                    self.store.mark_step(run_id, step["seq"], "失败", error=message)
                    self._leave_rest(run_id, step["seq"])
                    self.store.mark_run(run_id, "失败", message)
                    return
                self.store.mark_step(run_id, step["seq"], "成功", detail=detail)
            self.store.mark_run(run_id, "成功")
        except Exception as exc:
            self.store.mark_run(run_id, "失败", public_error(exc, *self._secrets()))

    def _run_step(self, run, step, source, target, settings):
        if step["step_type"] == "extract":
            program = self.store.get_program(step["ref_id"])
            if not program or not program["enabled"]:
                raise RuntimeError("抽取程序已停用")
            return self._extract_program(run["id"], step["seq"], program, source, target, settings)
        pipeline = self.store.get_pipeline(run["source_id"])
        spec = next((item for item in (pipeline or {}).get("steps", []) if item["seq"] == step["seq"]), None)
        if not spec or spec["step_type"] != "procedure":
            raise RuntimeError("流水线步骤已被修改或删除")
        params = spec.get("params")
        if params is None:
            params = []
            if spec.get("param_mode") == "biz_date":
                params = [{"kind": "biz_date"}]
            elif spec.get("param_mode") == "const":
                params = [{"kind": "const", "value": spec.get("const_value")}]
        args = resolve_params(params, run["biz_date"])
        target.call_procedure(spec["proc_db"], spec["proc_name"], args or None, settings["proc_timeout"] * 60)
        return {"db": spec["proc_db"], "procedure": spec["proc_name"], "args": args or []}

    def _extract_program(self, run_id, seq, program, source, target, settings):
        tables = []
        for table in program["tables"]:
            self._raise_if_cancelled(run_id)
            source_label = table["source_table"] if table.get("source_kind") == "query" else f"{table['source_schema']}.{table['source_table']}"
            detail = {"source": source_label, "target": f"{table['target_db']}.{table['target_table']}", "mode": "增量" if table["mode"] == "incremental" else "全量", "status": "执行中", "read": 0, "written": 0}
            tables.append(detail)
            self.store.update_step_detail(run_id, seq, {"tables": tables})
            try:
                def report(read_now, written_now):
                    detail["read"] = read_now
                    detail["written"] = written_now
                    self.store.update_step_detail(run_id, seq, {"tables": tables})

                read_count, written, wm_from, wm_to = self._sync_table(run_id, program["id"], table, source, target, settings, report)
            except Cancelled:
                detail["status"] = "已取消"
                self.store.update_step_detail(run_id, seq, {"tables": tables})
                raise
            except Exception as exc:
                detail["status"] = "失败"
                self.store.update_step_detail(run_id, seq, {"tables": tables})
                raise RuntimeError(f"抽取 {table['source_table']} 失败。{exc}") from exc
            detail.update({"status": "成功", "read": read_count, "written": written, "watermark_from": wm_from, "watermark_to": wm_to})
            self.store.update_step_detail(run_id, seq, {"tables": tables})
        return {"tables": tables}

    def _sync_table(self, run_id, program_id, table, source, target, settings, report=None):
        selected = [column for column in table["columns"] if column.get("selected")]
        names = [column["name"] for column in selected]
        ddl = _ddl_columns(selected)
        existing = target.column_names(table["target_db"], table["target_table"])
        if existing is None:
            target.create_table(table["target_db"], table["target_table"], ddl, table["pk_columns"] if table["mode"] == "incremental" else [])
        else:
            have = {name.lower() for name in existing}
            missing = [name for name in names if name.lower() not in have]
            if missing:
                raise RuntimeError("目标表缺少列：" + "、".join(missing))
            if table["mode"] == "incremental":
                target.require_key(table["target_db"], table["target_table"], table["pk_columns"])
        deadline = datetime.now() + timedelta(minutes=settings["table_timeout"])
        watermark = self.store.watermark(program_id, table["source_schema"], table["source_table"]) if table["mode"] == "incremental" else None
        wm_column = table["watermark_column"]
        wm_meta = next((column for column in selected if column["name"] == wm_column), None)
        read_count = 0
        written = 0
        max_mark = None
        mark_type = None
        if table.get("source_kind") == "query":
            batches = iter(source.fetch_sql(
                table.get("source_sql") or "", selected,
                wm_column if watermark else None, watermark, wm_meta, settings["batch_size"],
            ))
        else:
            batches = iter(source.fetch(
                table["source_schema"], table["source_table"], names,
                wm_column if watermark else None, watermark, wm_meta, settings["batch_size"],
            ))
        try:
            # Read the first batch before clearing the target so a failed source keeps old data.
            first = next(batches, None)
            if table["mode"] == "full":
                target.truncate(table["target_db"], table["target_table"])
            batch = first
            while batch is not None:
                self._raise_if_cancelled(run_id)
                if datetime.now() > deadline:
                    raise RuntimeError("单表抽取超时")
                read_count += len(batch)
                if table["mode"] == "incremental":
                    for row in batch:
                        if row.get(wm_column) is None:
                            raise RuntimeError("存在水位为空的行")
                        if any(row.get(column) is None for column in table["pk_columns"]):
                            raise RuntimeError("主键为空的源行")
                        current, stored, mark_type = compare_mark(row.get(wm_column), wm_meta)
                        if max_mark is None or current > max_mark[0]:
                            max_mark = (current, stored, mark_type)
                    target.upsert(table["target_db"], table["target_table"], names, table["pk_columns"], batch)
                else:
                    target.insert(table["target_db"], table["target_table"], names, batch)
                written += len(batch)
                if report:
                    report(read_count, written)
                batch = next(batches, None)
        finally:
            close = getattr(batches, "close", None)
            if close:
                close()
        if table["mode"] == "incremental" and max_mark is not None:
            self.store.set_watermark(program_id, table["source_schema"], table["source_table"], max_mark[1], max_mark[2])
        previous = watermark[0] if watermark else None
        current_text = max_mark[1] if max_mark is not None else previous
        return read_count, written, previous, current_text

    def _raise_if_cancelled(self, run_id):
        if self.store.cancel_requested(run_id):
            raise Cancelled()

    def _leave_rest(self, run_id, seq):
        run = self.store.get_run(run_id)
        for step in run["steps"]:
            if step["seq"] > seq and step["status"] == "未执行":
                self.store.mark_step(run_id, step["seq"], "未执行")

    def _cancel_from(self, run_id, seq, finish=True):
        run = self.store.get_run(run_id)
        for step in run["steps"]:
            if step["seq"] >= seq and step["status"] in {"未执行", "执行中", "排队中"}:
                self.store.mark_step(run_id, step["seq"], "已取消", error="使用人取消了运行")
        if finish:
            self.store.mark_run(run_id, "已取消", "使用人取消了运行")

    def _extract_step(self, program):
        return {"seq": 1, "step_type": "extract", "name": program["name"], "ref_id": program["id"], "status": "未执行"}

    def _secrets(self):
        secrets = []
        for kind in ("oracle", "mysql"):
            item = self.store.connection_secret(kind)
            if item:
                secrets.append(item.get("password"))
        return secrets


def _ddl_columns(selected):
    names = []
    types = []
    for column in selected:
        chosen = clean_mysql_type(column.get("mysql_type"))
        if not chosen:
            chosen, _warning, _supported, _selected = map_oracle_type(
                column.get("oracle_type"), column.get("precision"), column.get("scale"), column.get("length")
            )
        if not chosen:
            raise RuntimeError(f"字段 {column.get('name')} 的类型不能用于建表")
        names.append(column["name"])
        types.append(chosen)
    return list(zip(names, fit_mysql_types(types)))


def compare_mark(value, column):
    oracle_type = ((column or {}).get("oracle_type") or "").upper()
    if "DATE" in oracle_type or "TIMESTAMP" in oracle_type:
        if isinstance(value, datetime):
            text = value.strftime("%Y-%m-%dT%H:%M:%S")
        elif isinstance(value, date):
            text = value.strftime("%Y-%m-%dT00:00:00")
        else:
            text = str(value)
        return text, text, "time"
    if isinstance(value, (int, float, Decimal)):
        number = Decimal(str(value))
        return number, format(number, "f"), "number"
    text = str(value)
    return text, text, "text"


def default_biz_date(today=None):
    return (today or date.today()) - timedelta(days=1)


def column_meta(raw):
    if isinstance(raw, str):
        return loads(raw, [])
    return raw
