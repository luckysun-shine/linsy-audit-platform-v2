import os
import threading
from datetime import datetime
from decimal import Decimal

from sj_sync.identifiers import check_ident, quote_oracle, quote_oracle_label, safe_ident
from sj_sync.query_sql import check_select_sql
from sj_sync.typing_map import map_oracle_type, oracle_type_label

from sj_sync.jdbc_runtime import jdbc_timezone, locate_jdbc_jar, locate_jre, timezone_as_region

_jvm_lock = threading.Lock()


def ensure_jvm(jar):
    import jpype

    jre = locate_jre()
    with _jvm_lock:
        os.environ["JAVA_HOME"] = jre
        if not jpype.isJVMStarted():
            jpype.startJVM(
                jpype.getDefaultJVMPath(),
                "--enable-native-access=ALL-UNNAMED",
                f"-Duser.timezone={jdbc_timezone()}",
                f"-Doracle.jdbc.timezoneAsRegion={timezone_as_region()}",
                "-Djava.awt.headless=true",
                classpath=[jar],
            )
    if not jpype.isThreadAttachedToJVM():
        jpype.attachThreadToJVM()


class JdbcConnection:
    def __init__(self, raw):
        self.raw = raw

    def cursor(self):
        return self.raw.cursor()

    def close(self):
        self.raw.close()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


class OracleSource:
    def __init__(self, cfg):
        self.cfg = cfg

    def connect(self):
        jar = locate_jdbc_jar((self.cfg.get("client_lib") or "").strip() or None)
        ensure_jvm(jar)
        url = _jdbc_url(self.cfg)
        try:
            raw = _jdbc_connection(url, self.cfg["username"], self.cfg["password"])
        except Exception as exc:
            detail = _java_detail(exc)
            raise RuntimeError(f"Oracle JDBC 连接失败。这条连接按 DBeaver 的方式发起。{detail}") from exc
        return JdbcConnection(raw)

    def test(self):
        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute("SELECT USER FROM dual")
            row = cursor.fetchone()
        return f"连接成功。当前用户 {_plain(row[0])}，平台只执行查询。"

    def schemas(self):
        sql = """
            SELECT DISTINCT owner FROM all_tables
            WHERE owner NOT IN ('SYS','SYSTEM','XDB','CTXSYS','MDSYS','OLAPSYS','ORDSYS','OUTLN','WMSYS')
            ORDER BY owner
        """
        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute(sql)
            return [_plain(row[0]) for row in cursor.fetchall()]

    def tables(self, schema):
        check_ident(schema, "Schema")
        sql = "SELECT table_name FROM all_tables WHERE owner = ? ORDER BY table_name"
        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute(sql, [schema])
            return [{"name": _plain(row[0])} for row in cursor.fetchall()]

    def columns(self, schema, table):
        check_ident(schema, "Schema")
        check_ident(table, "表")
        sql = """
            SELECT column_name, data_type, data_precision, data_scale, data_length, char_length
            FROM all_tab_columns
            WHERE owner = ? AND table_name = ?
            ORDER BY column_id
        """
        pk_sql = """
            SELECT cols.column_name
            FROM all_constraints cons
            JOIN all_cons_columns cols
              ON cons.owner = cols.owner AND cons.constraint_name = cols.constraint_name
            WHERE cons.constraint_type = 'P' AND cons.owner = ? AND cons.table_name = ?
            ORDER BY cols.position
        """
        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute(pk_sql, [schema, table])
            keys = [_plain(row[0]) for row in cursor.fetchall()]
            cursor.execute(sql, [schema, table])
            rows = []
            for name, data_type, precision, scale, length, char_length in cursor.fetchall():
                name = _plain(name)
                data_type = _plain(data_type)
                precision, scale, length = _num(precision), _num(scale), _num(length)
                char_length = _num(char_length)
                mapped_length = char_length if (data_type or "").upper() in {"VARCHAR2", "NVARCHAR2", "CHAR", "NCHAR"} and char_length else length
                mysql_type, warning, supported, selected = map_oracle_type(data_type, precision, scale, mapped_length)
                length = mapped_length
                rows.append({
                    "name": name,
                    "oracle_type": data_type,
                    "oracle_label": oracle_type_label(data_type, precision, scale, length),
                    "precision": precision,
                    "scale": scale,
                    "length": length,
                    "mysql_type": mysql_type,
                    "warning": warning,
                    "supported": supported,
                    "selected": selected,
                    "pk": name in keys,
                })
        return {"primary_key": keys, "columns": rows}

    def fetch(self, schema, table, columns, watermark_column, watermark, watermark_meta, batch_size=1000):
        select_list = ", ".join(quote_oracle(name) for name in columns)
        sql = f"SELECT {select_list} FROM {quote_oracle(schema, table)}"
        params = []
        if watermark and watermark_column:
            value, value_type = watermark
            quoted = quote_oracle(watermark_column)
            if value_type == "number":
                sql += f" WHERE {quoted} IS NULL OR {quoted} > ?"
                params.append(Decimal(value))
            elif value_type == "time":
                sql += f" WHERE {quoted} IS NULL OR {quoted} > TO_TIMESTAMP(?, 'YYYY-MM-DD\"T\"HH24:MI:SS')"
                params.append(value)
            else:
                sql += f" WHERE {quoted} IS NULL OR {quoted} > ?"
                params.append(value)
        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute(sql, params)
            names = [_plain(item[0]) for item in cursor.description]
            while True:
                chunk = cursor.fetchmany(int(batch_size))
                if not chunk:
                    break
                yield [{names[index]: _plain(row[index]) for index in range(len(names))} for row in chunk]

    def query_columns(self, sql):
        inner = check_select_sql(sql)
        wrapped = f"SELECT * FROM ({inner}) sync_query WHERE ROWNUM <= 1"
        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute(wrapped)
            sample = cursor.fetchone()
            rows = []
            used = set()
            for item in _query_meta(cursor):
                source_name = item["name"]
                base = safe_ident(source_name, f"col_{item['index'] + 1}")
                name = base
                suffix = 2
                while name.lower() in used:
                    name = f"{base}_{suffix}"
                    suffix += 1
                used.add(name.lower())
                item["source_name"] = source_name
                item["name"] = name
                mysql_type, warning, supported, selected = map_oracle_type(
                    item["oracle_type"], item["precision"], item["scale"], item["length"]
                )
                if sample is not None and not item["oracle_type"]:
                    mysql_type, warning, supported, selected = _guess_from_value(sample[item["index"]])
                rows.append({
                    "name": item["name"],
                    "source_name": item.get("source_name") or item["name"],
                    "oracle_type": item["oracle_type"],
                    "oracle_label": oracle_type_label(item["oracle_type"], item["precision"], item["scale"], item["length"]),
                    "precision": item["precision"],
                    "scale": item["scale"],
                    "length": item["length"],
                    "mysql_type": mysql_type,
                    "warning": warning,
                    "supported": supported,
                    "selected": selected,
                    "pk": False,
                })
        return {"primary_key": [], "columns": rows}

    def fetch_sql(self, sql, columns, watermark_column, watermark, watermark_meta, batch_size=1000):
        inner = check_select_sql(sql)
        selected = []
        for item in columns:
            if isinstance(item, dict):
                selected.append(item)
            else:
                selected.append({"name": item, "source_name": item})
        select_list = ", ".join(
            f"{quote_oracle_label(item.get('source_name') or item['name'])} AS {quote_oracle(item['name'])}"
            for item in selected
        )
        query = f"SELECT {select_list} FROM ({inner}) sync_query"
        params = []
        if watermark and watermark_column:
            value, value_type = watermark
            source_wm = next((item.get("source_name") or item["name"] for item in selected if item["name"] == watermark_column), watermark_column)
            quoted = quote_oracle_label(source_wm)
            if value_type == "number":
                query += f" WHERE {quoted} IS NULL OR {quoted} > ?"
                params.append(Decimal(value))
            elif value_type == "time":
                query += f" WHERE {quoted} IS NULL OR {quoted} > TO_TIMESTAMP(?, 'YYYY-MM-DD\"T\"HH24:MI:SS')"
                params.append(value)
            else:
                query += f" WHERE {quoted} IS NULL OR {quoted} > ?"
                params.append(value)
        with self.connect() as connection:
            cursor = connection.cursor()
            cursor.execute(query, params)
            names = [_plain(item[0]) for item in cursor.description]
            while True:
                chunk = cursor.fetchmany(int(batch_size))
                if not chunk:
                    break
                yield [{names[index]: _plain(row[index]) for index in range(len(names))} for row in chunk]


def _query_meta(cursor):
    raw = getattr(cursor, "_rs", None) or getattr(cursor, "rs", None)
    meta = raw.getMetaData() if raw is not None and hasattr(raw, "getMetaData") else None
    items = []
    if meta is not None:
        for index in range(1, int(meta.getColumnCount()) + 1):
            items.append({
                "index": index - 1,
                "name": _plain(meta.getColumnLabel(index) or meta.getColumnName(index)),
                "oracle_type": str(meta.getColumnTypeName(index) or ""),
                "precision": _num(meta.getPrecision(index)),
                "scale": _num(meta.getScale(index)),
                "length": _num(meta.getColumnDisplaySize(index)),
            })
        return items
    for index, item in enumerate(cursor.description or []):
        data_type = item[1] if len(item) > 1 else ""
        items.append({
            "index": index,
            "name": _plain(item[0]),
            "oracle_type": data_type if isinstance(data_type, str) else "",
            "precision": _num(item[4]) if len(item) > 4 else None,
            "scale": _num(item[5]) if len(item) > 5 else None,
            "length": _num(item[3]) if len(item) > 3 else None,
        })
    return items


def _guess_from_value(value):
    value = _plain(value)
    if isinstance(value, datetime):
        return "DATETIME", None, True, True
    if isinstance(value, Decimal):
        return "DECIMAL(38,10)", None, True, True
    if isinstance(value, (int, float)):
        return "BIGINT" if isinstance(value, int) else "DOUBLE", None, True, True
    if isinstance(value, bytes):
        return None, "需确认，默认不选", False, False
    return "TEXT", None, True, True


def _jdbc_connection(url, username, password):
    import jaydebeapi
    import jpype

    _prime_jdbc_types(jpype, jaydebeapi)
    props = jpype.JClass("java.util.Properties")()
    props.setProperty("user", username)
    props.setProperty("password", password)
    connection = jpype.JClass("oracle.jdbc.OracleDriver")().connect(url, props)
    if connection is None:
        raise RuntimeError("Oracle 驱动没有接受这个连接地址")
    return jaydebeapi.Connection(connection, jaydebeapi._converters)


def _prime_jdbc_types(jpype, jaydebeapi):
    if jaydebeapi._jdbc_name_to_const is not None:
        return
    types = jpype.JClass("java.sql.Types")
    modifier = jpype.JClass("java.lang.reflect.Modifier")
    mapped = {}
    for field in types.class_.getFields():
        if modifier.isStatic(field.getModifiers()):
            mapped[str(field.getName())] = field.get(None)
    jaydebeapi._init_types(mapped)


def _java_detail(exc):
    parts = []
    seen = set()
    current = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        text = str(current).strip()
        lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("https://")]
        if lines:
            line = next((item for item in lines if "ORA-" in item), lines[-1])
            if line not in parts:
                parts.append(line)
        current = getattr(current, "__cause__", None)
    return " ".join(parts) or exc.__class__.__name__


def _jdbc_url(cfg):
    host = cfg["host"]
    port = int(cfg["port"])
    name = cfg["service_name"]
    if (cfg.get("ident_type") or "service") == "sid":
        base = f"jdbc:oracle:thin:@{host}:{port}:{name}"
    else:
        base = f"jdbc:oracle:thin:@//{host}:{port}/{name}"
    return base + "?oracle.net.CONNECT_TIMEOUT=15000&oracle.jdbc.ReadTimeout=3600000"


def _num(value):
    value = _plain(value)
    if isinstance(value, Decimal):
        return int(value)
    return value


def _plain(value):
    if value is None or isinstance(value, (str, int, float, Decimal, datetime, bytes)):
        if isinstance(value, datetime):
            return value.replace(microsecond=0)
        return value
    if hasattr(value, "getSubString") and hasattr(value, "length"):
        size = int(value.length())
        return str(value.getSubString(1, size)) if size else ""
    if hasattr(value, "intValue") and not hasattr(value, "scale"):
        return int(value)
    kind = type(value).__name__
    if kind == "BigDecimal":
        return Decimal(str(value))
    if kind in {"String", "Character"} or kind.endswith("String"):
        return str(value)
    if "Timestamp" in type(value).__name__ or type(value).__name__ in {"Date", "Time"}:
        text = str(value).replace(" ", "T").split(".")[0]
        return datetime.fromisoformat(text[:19])
    return value
