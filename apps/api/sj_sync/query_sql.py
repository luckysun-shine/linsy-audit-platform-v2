import re

_COMMENT = re.compile(r"/\*.*?\*/|--[^\n]*", re.S)
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|CALL|EXECUTE|EXEC|BEGIN|DECLARE|COMMIT|ROLLBACK)\b",
    re.I,
)


class QueryError(ValueError):
    pass


def check_select_sql(sql: str) -> str:
    text = (sql or "").strip()
    if not text:
        raise QueryError("请填写查询语句")
    if len(text) > 20000:
        raise QueryError("查询语句不能超过 20000 个字符")
    body = _COMMENT.sub(" ", text).strip().rstrip(";").strip()
    if not body:
        raise QueryError("请填写查询语句")
    if ";" in body:
        raise QueryError("一次只能执行一条查询")
    head = body.lstrip("(").lstrip().split(None, 1)[0].upper()
    if head not in {"SELECT", "WITH"}:
        raise QueryError("查询只能使用 SELECT 或 WITH 开头的语句")
    if _FORBIDDEN.search(body):
        raise QueryError("查询里不能包含写入或结构变更语句")
    return text.rstrip().rstrip(";").strip()
