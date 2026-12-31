import pymysql

from sj_sync.identifiers import check_ident, quote_mysql
from sj_sync.typing_map import DDL_TYPE as _DDL_TYPE


class MySQLTarget:
    def __init__(self, cfg):
        self.cfg = cfg

    def connect(self, database=None, timeout=60):
        return pymysql.connect(
            host=self.cfg["host"],
            port=int(self.cfg["port"]),
            user=self.cfg["username"],
            password=self.cfg["password"],
            database=database or self.cfg.get("service_name") or None,
            charset="utf8mb4",
            connect_timeout=15,
            read_timeout=timeout,
            write_timeout=timeout,
            autocommit=False,
        )

    def test(self):
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT DATABASE()")
                current = cursor.fetchone()[0]
        return f"连接成功。当前库 {current or '未选择'}。"

    def databases(self):
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SHOW DATABASES")
                return [row[0] for row in cursor.fetchall() if row[0] not in {"information_schema", "mysql", "performance_schema", "sys"}]

    def procedures(self, database):
        check_ident(database, "库")
        sql = """
            SELECT routine_name FROM information_schema.routines
            WHERE routine_schema=%s AND routine_type='PROCEDURE' ORDER BY routine_name
        """
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql, (database,))
                return [row[0] for row in cursor.fetchall()]

    def column_names(self, database, table):
        columns = self.table_columns(database, table)
        if columns is None:
            return None
        return [item["name"] for item in columns]

    def table_columns(self, database, table):
        check_ident(database, "库")
        check_ident(table, "表")
        exists_sql = """
            SELECT 1 FROM information_schema.tables
            WHERE table_schema=%s AND table_name=%s LIMIT 1
        """
        sql = """
            SELECT column_name, column_type, data_type, is_nullable, column_key
            FROM information_schema.columns
            WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position
        """
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(exists_sql, (database, table))
                if not cursor.fetchone():
                    return None
                cursor.execute(sql, (database, table))
                return [{
                    "name": row[0],
                    "column_type": row[1],
                    "data_type": row[2],
                    "nullable": row[3] == "YES",
                    "column_key": row[4],
                } for row in cursor.fetchall()]

    def procedure_params(self, database, name):
        check_ident(database, "库")
        check_ident(name, "存储过程")
        sql = """
            SELECT parameter_name, data_type, parameter_mode, ordinal_position
            FROM information_schema.parameters
            WHERE specific_schema=%s AND specific_name=%s AND routine_type='PROCEDURE'
            ORDER BY ordinal_position
        """
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql, (database, name))
                rows = []
                for param_name, data_type, mode, position in cursor.fetchall():
                    if not position:
                        continue
                    rows.append({
                        "name": param_name or f"arg{position}",
                        "data_type": data_type,
                        "mode": mode or "IN",
                        "position": position,
                    })
                return rows

    def create_table(self, database, table, columns, primary_key):
        for name, mysql_type in columns:
            if not _DDL_TYPE.match(mysql_type or ""):
                raise RuntimeError(f"字段 {name} 的类型不能用于建表")
        body = [f"{quote_mysql(name)} {mysql_type} NULL" for name, mysql_type in columns]
        if primary_key:
            body.append("PRIMARY KEY (" + ", ".join(quote_mysql(name) for name in primary_key) + ")")
        sql = f"CREATE TABLE {quote_mysql(database, table)} ({', '.join(body)}) ENGINE=InnoDB"
        self._execute(database, sql)

    def require_key(self, database, table, primary_key):
        sql = """
            SELECT index_name, column_name, seq_in_index, non_unique
            FROM information_schema.statistics
            WHERE table_schema=%s AND table_name=%s
            ORDER BY index_name, seq_in_index
        """
        with self.connect(database) as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql, (database, table))
                groups = {}
                unique = {}
                for index_name, column_name, _seq, non_unique in cursor.fetchall():
                    groups.setdefault(index_name, []).append(column_name.lower())
                    unique[index_name] = non_unique == 0
        wanted = [name.lower() for name in primary_key]
        for index_name, columns in groups.items():
            if unique.get(index_name) and columns[:len(wanted)] == wanted:
                return
        raise RuntimeError("目标表缺少与主键一致的唯一索引，无法增量合并")

    def truncate(self, database, table):
        self._execute(database, f"TRUNCATE TABLE {quote_mysql(database, table)}")

    def insert(self, database, table, columns, rows):
        if not rows:
            return
        holders = ", ".join(["%s"] * len(columns))
        sql = f"INSERT INTO {quote_mysql(database, table)} ({', '.join(quote_mysql(name) for name in columns)}) VALUES ({holders})"
        values = [tuple(row.get(name) for name in columns) for row in rows]
        self._many(database, sql, values)

    def upsert(self, database, table, columns, primary_key, rows):
        if not rows:
            return
        updates = [name for name in columns if name not in primary_key]
        assignments = ", ".join(f"{quote_mysql(name)}=VALUES({quote_mysql(name)})" for name in updates) or f"{quote_mysql(columns[0])}={quote_mysql(columns[0])}"
        holders = ", ".join(["%s"] * len(columns))
        sql = (
            f"INSERT INTO {quote_mysql(database, table)} ({', '.join(quote_mysql(name) for name in columns)}) "
            f"VALUES ({holders}) ON DUPLICATE KEY UPDATE {assignments}"
        )
        values = [tuple(self._cell(row.get(name)) for name in columns) for row in rows]
        self._many(database, sql, values)

    def call_procedure(self, database, name, args, timeout):
        check_ident(database, "库")
        check_ident(name, "存储过程")
        if args:
            sql = f"CALL {quote_mysql(database, name)}({', '.join(['%s'] * len(args))})"
            params = tuple(args)
        else:
            sql = f"CALL {quote_mysql(database, name)}()"
            params = ()
        connection = self.connect(database, timeout=timeout)
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _execute(self, database, sql):
        connection = self.connect(database)
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _many(self, database, sql, values):
        connection = self.connect(database)
        try:
            with connection.cursor() as cursor:
                cursor.executemany(sql, values)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _cell(self, value):
        return value
