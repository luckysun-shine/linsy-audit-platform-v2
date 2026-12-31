import json
from datetime import datetime

from sj_sync.identifiers import check_ident
from sj_sync.params import ParamError, normalize_params
from sj_sync.query_sql import QueryError, check_select_sql
from sj_sync.typing_map import clean_mysql_type, fit_mysql_types, map_oracle_type, oracle_type_label

MAX_PROGRAMS = 100
MAX_TABLES = 50
MAX_PIPELINES = 50
MAX_STEPS = 30


class CatalogError(ValueError):
    pass


def _name(value, label):
    text = (value or "").strip()
    if not text:
        raise CatalogError(f"请填写{label}")
    if len(text) > 50:
        raise CatalogError(f"{label}不能超过 50 个字")
    return text


def _prepare_columns(raw, existing=False):
    prepared = []
    for item in raw or []:
        name = check_ident(item.get("name") or "", "字段")
        suggested, warning, supported, _default = map_oracle_type(
            item.get("oracle_type"), item.get("precision"), item.get("scale"), item.get("length")
        )
        raw_type = (item.get("mysql_type") or "").strip()
        chosen = clean_mysql_type(raw_type)
        if raw_type and not chosen and not existing:
            raise CatalogError(f"字段 {name} 的 MySQL 类型不能用于建表")
        mysql_type = chosen or suggested or raw_type or None
        if chosen and chosen != suggested:
            warning = None
        selected = bool(item.get("selected")) and supported
        if item.get("selected") and not supported:
            raise CatalogError(f"字段 {name} 需要确认类型，不能参与抽取")
        prepared.append({
            "name": name,
            "oracle_type": item.get("oracle_type") or "",
            "oracle_label": oracle_type_label(item.get("oracle_type"), item.get("precision"), item.get("scale"), item.get("length")),
            "precision": item.get("precision"),
            "scale": item.get("scale"),
            "length": item.get("length"),
            "mysql_type": mysql_type,
            "warning": warning,
            "supported": supported,
            "selected": selected,
            "pk": bool(item.get("pk")),
            "source_name": item.get("source_name") or name,
        })
    if not existing:
        _fit_selected(prepared)
    return prepared


def _fit_selected(columns):
    indexes = [index for index, column in enumerate(columns) if column["selected"] and column["mysql_type"]]
    fitted = fit_mysql_types([columns[index]["mysql_type"] for index in indexes])
    for index, mysql_type in zip(indexes, fitted):
        if mysql_type != columns[index]["mysql_type"]:
            columns[index]["mysql_type"] = mysql_type
            columns[index]["warning"] = "为避免单行超过 65535 字节，改为 TEXT"


def _columns(raw):
    chosen = []
    for item in raw or []:
        if not item.get("selected"):
            continue
        chosen.append(item["name"])
    if not chosen:
        raise CatalogError("每张表至少保留一个可抽取字段")
    return chosen


def normalize_program(payload, names, current=None, program_count=0):
    name = _name(payload.get("name"), "程序名称")
    if name in names and name != current:
        raise CatalogError("已有同名抽取程序，换一个名称再保存")
    if current is None and program_count >= MAX_PROGRAMS:
        raise CatalogError("抽取程序最多 100 个")
    tables = payload.get("tables") or []
    if not tables:
        raise CatalogError("至少选择一张表或一条查询")
    if len(tables) > MAX_TABLES:
        raise CatalogError("每个抽取程序最多 50 张表")
    seen_source = set()
    seen_target = set()
    normalized = []
    for index, table in enumerate(tables, start=1):
        kind = table.get("source_kind") or "table"
        if kind not in {"table", "query"}:
            raise CatalogError("抽取来源只能是表或查询")
        target_db = check_ident(table.get("target_db") or "", "目标库")
        target_table = check_ident(table.get("target_table") or "", "目标表")
        landing = (target_db, target_table)
        if landing in seen_target:
            raise CatalogError(f"目标表 {target_db}.{target_table} 在这个程序里重复了")
        seen_target.add(landing)
        source_sql = None
        if kind == "query":
            try:
                source_sql = check_select_sql(table.get("source_sql") or "")
            except QueryError as exc:
                raise CatalogError(str(exc)) from exc
            schema = "__query__"
            source = (table.get("source_table") or f"query_{index}").strip() or f"query_{index}"
            try:
                source = check_ident(source, "查询名称")
            except ValueError:
                source = f"query_{index}"
            pair = (schema, source)
        else:
            schema = check_ident(table.get("source_schema") or "", "Schema")
            source = check_ident(table.get("source_table") or "", "源表")
            pair = (schema, source)
        if pair in seen_source:
            raise CatalogError(f"{schema}.{source} 在这个程序里重复了")
        seen_source.add(pair)
        mode = table.get("mode") or "full"
        if mode in {"全量覆盖", "full"}:
            mode = "full"
        elif mode in {"增量合并", "incremental"}:
            mode = "incremental"
        else:
            raise CatalogError("装载方式只能是全量覆盖或增量合并")
        existing = bool(table.get("landing_exists"))
        columns = _prepare_columns(table.get("columns") or [], existing=existing)
        selected = _columns(columns)
        pk = [check_ident(item, "主键") for item in (table.get("pk_columns") or [])]
        watermark = (table.get("watermark_column") or "").strip()
        if mode == "incremental":
            if not pk:
                raise CatalogError(f"{source} 做增量合并时要指定主键")
            if not watermark:
                raise CatalogError(f"{source} 做增量合并时要指定水位列")
            check_ident(watermark, "水位列")
            missing = [item for item in pk + [watermark] if item not in selected]
            if missing:
                raise CatalogError(f"{source} 的主键和水位列必须参与抽取")
        normalized.append({
            "seq": index,
            "source_kind": kind,
            "source_schema": schema,
            "source_table": source,
            "source_sql": source_sql,
            "target_db": target_db,
            "target_table": target_table,
            "mode": mode,
            "pk_columns": pk,
            "watermark_column": watermark or None,
            "columns": columns,
        })
    return {
        "name": name,
        "description": (payload.get("description") or "").strip(),
        "enabled": 1 if payload.get("enabled", True) else 0,
        "tables": normalized,
    }


def normalize_pipeline(payload, names, programs, current=None, pipeline_count=0):
    name = _name(payload.get("name"), "流水线名称")
    if name in names and name != current:
        raise CatalogError("已有同名流水线，换一个名称再保存")
    if current is None and pipeline_count >= MAX_PIPELINES:
        raise CatalogError("流水线最多 50 条")
    steps = payload.get("steps") or []
    if not steps:
        raise CatalogError("至少保留一个步骤")
    if len(steps) > MAX_STEPS:
        raise CatalogError("一条流水线最多 30 步")
    used_programs = set()
    normalized = []
    enabled_ids = {item["id"] for item in programs if item["enabled"]}
    known_ids = {item["id"] for item in programs}
    for index, step in enumerate(steps, start=1):
        kind = step.get("step_type")
        if kind == "extract":
            try:
                program_id = int(step.get("program_id"))
            except (TypeError, ValueError) as exc:
                raise CatalogError("请选择抽取程序") from exc
            if program_id not in known_ids:
                raise CatalogError("引用的抽取程序不存在")
            if program_id not in enabled_ids:
                raise CatalogError("只能加入已启用的抽取程序")
            if program_id in used_programs:
                raise CatalogError("同一个抽取程序在一条流水线里只能出现一次")
            used_programs.add(program_id)
            normalized.append({
                "seq": index,
                "step_type": "extract",
                "program_id": program_id,
                "proc_db": None,
                "proc_name": None,
                "param_mode": None,
                "const_value": None,
                "params": [],
                "display_name": step.get("display_name") or "",
            })
            continue
        if kind != "procedure":
            raise CatalogError("步骤只能是抽取程序或存储过程")
        proc_db = check_ident(step.get("proc_db") or "", "过程所在库")
        proc_name = check_ident(step.get("proc_name") or "", "存储过程")
        try:
            params = normalize_params(step)
        except ParamError as exc:
            raise CatalogError(str(exc)) from exc
        param_mode = "params" if step.get("params") is not None else (step.get("param_mode") or "none")
        const_value = None
        if param_mode == "const":
            const_value = (step.get("const_value") or "").strip()
        elif len(params) == 1 and params[0]["kind"] == "const":
            const_value = params[0]["value"]
        normalized.append({
            "seq": index,
            "step_type": "procedure",
            "program_id": None,
            "proc_db": proc_db,
            "proc_name": proc_name,
            "param_mode": param_mode if param_mode in {"none", "biz_date", "const", "params"} else "params",
            "const_value": const_value,
            "params": params,
            "display_name": (step.get("display_name") or proc_name).strip(),
        })
    mode = payload.get("schedule_mode") or "off"
    cfg = payload.get("schedule") or {}
    if mode not in {"off", "daily", "weekly", "interval"}:
        raise CatalogError("调度方式不正确")
    if mode == "daily":
        schedule = {"hour": _clock(cfg, "hour"), "minute": _clock(cfg, "minute")}
    elif mode == "weekly":
        days = sorted({int(day) for day in cfg.get("weekdays") or []})
        if not days or any(day < 0 or day > 6 for day in days):
            raise CatalogError("每周调度至少选择一个星期")
        schedule = {"weekdays": days, "hour": _clock(cfg, "hour"), "minute": _clock(cfg, "minute")}
    elif mode == "interval":
        hours = int(cfg.get("hours") or 0)
        if hours < 1:
            raise CatalogError("间隔至少 1 小时")
        start = cfg.get("start") or ""
        end = cfg.get("end") or ""
        _hhmm(start)
        _hhmm(end)
        if start == end:
            raise CatalogError("允许开始和结束不能是同一时刻")
        schedule = {"hours": hours, "start": start, "end": end}
    else:
        schedule = {}
    return {
        "name": name,
        "description": (payload.get("description") or "").strip(),
        "enabled": 1 if payload.get("enabled", True) else 0,
        "schedule_mode": mode,
        "schedule": schedule,
        "steps": normalized,
    }


def _clock(cfg, key):
    try:
        value = int(cfg.get(key))
    except (TypeError, ValueError) as exc:
        raise CatalogError("时刻不正确") from exc
    limit = 23 if key == "hour" else 59
    if value < 0 or value > limit:
        raise CatalogError("时刻不正确")
    return value


def _hhmm(value):
    try:
        hour, minute = value.split(":")
        valid = 0 <= int(hour) <= 23 and 0 <= int(minute) <= 59
    except (AttributeError, ValueError):
        valid = False
    if not valid:
        raise CatalogError("时段不正确")


def dumps(value):
    return json.dumps(value, ensure_ascii=False)


def loads(value, fallback):
    if not value:
        return fallback
    return json.loads(value)


def now_text(moment=None):
    moment = moment or datetime.now()
    return moment.replace(microsecond=0).isoformat(timespec="seconds")
