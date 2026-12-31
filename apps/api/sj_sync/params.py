import re
from datetime import date, datetime, timedelta

MAX_PARAMS = 20
KINDS = {"none", "biz_date", "today", "yesterday", "const", "expr"}
_TOKEN = re.compile(
    r"\s*(?:(?P<name>[A-Za-z_][A-Za-z0-9_]*)|(?P<number>-?\d+(?:\.\d+)?)|(?P<string>'(?:''|[^'])*')|(?P<symbol>[(),]))"
)
_MYSQL_FORMAT = (
    ("%Y", "%Y"), ("%y", "%y"), ("%m", "%m"), ("%d", "%d"),
    ("%H", "%H"), ("%h", "%I"), ("%i", "%M"), ("%s", "%S"),
    ("%T", "%H:%M:%S"), ("%M", "%B"), ("%W", "%A"),
)


class ParamError(ValueError):
    pass


def normalize_params(step):
    raw = step.get("params")
    if raw is None:
        return _from_legacy(step)
    if not isinstance(raw, list):
        raise ParamError("存储过程参数格式不正确")
    if len(raw) > MAX_PARAMS:
        raise ParamError(f"存储过程最多 {MAX_PARAMS} 个参数")
    params = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise ParamError(f"第 {index} 个参数格式不正确")
        kind = (item.get("kind") or "").strip() or "const"
        if kind not in KINDS - {"none"}:
            raise ParamError(f"第 {index} 个参数的取值方式不正确")
        value = str(item.get("value") or "").strip()
        name = str(item.get("name") or "").strip()
        if kind == "const" and value == "":
            raise ParamError(f"请填写第 {index} 个参数的常量值")
        if kind == "expr":
            if not value:
                raise ParamError(f"请填写第 {index} 个参数的表达式")
            preview_expr(value)
        params.append({"name": name, "kind": kind, "value": value if kind in {"const", "expr"} else ""})
    return params


def resolve_params(params, biz_date, today=None):
    today = today or date.today()
    values = []
    for item in params or []:
        kind = item.get("kind")
        if kind == "biz_date":
            values.append(biz_date)
        elif kind == "today":
            values.append(today.isoformat())
        elif kind == "yesterday":
            values.append((today - timedelta(days=1)).isoformat())
        elif kind == "const":
            values.append(item.get("value") or "")
        elif kind == "expr":
            values.append(eval_expr(item.get("value") or "", biz_date, today))
        else:
            raise ParamError("存储过程参数的取值方式不正确")
    return values


def preview_expr(expr):
    eval_expr(expr, "2026-01-02", date(2026, 1, 3))


def eval_expr(expr, biz_date, today=None):
    today = today or date.today()
    parser = _Parser(expr, {
        "biz_date": biz_date,
        "today": today.isoformat(),
        "yesterday": (today - timedelta(days=1)).isoformat(),
    })
    value = parser.parse()
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S") if value.time() != datetime.min.time() else value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _from_legacy(step):
    mode = step.get("param_mode") or "none"
    if mode == "none":
        return []
    if mode == "biz_date":
        return [{"name": "", "kind": "biz_date", "value": ""}]
    if mode == "const":
        value = (step.get("const_value") or "").strip()
        if not value:
            raise ParamError("选择传入常量时需要填写常量值")
        return [{"name": "", "kind": "const", "value": value}]
    if mode == "params":
        raise ParamError("请填写存储过程参数")
    raise ParamError("存储过程参数只能是无参数、业务日期、常量或按参数列表传入")


class _Parser:
    def __init__(self, text, variables):
        self.text = text or ""
        self.variables = variables
        self.pos = 0
        self.tokens = self._tokenize()
        self.index = 0

    def _tokenize(self):
        tokens = []
        pos = 0
        while pos < len(self.text):
            match = _TOKEN.match(self.text, pos)
            if not match:
                raise ParamError("表达式里有不能识别的内容")
            pos = match.end()
            if match.group("name"):
                tokens.append(("name", match.group("name")))
            elif match.group("number"):
                tokens.append(("number", match.group("number")))
            elif match.group("string"):
                tokens.append(("string", match.group("string")[1:-1].replace("''", "'")))
            else:
                tokens.append(("symbol", match.group("symbol")))
        return tokens

    def parse(self):
        if not self.tokens:
            raise ParamError("请填写表达式")
        value = self._value()
        if self.index != len(self.tokens):
            raise ParamError("表达式没有写完或格式不正确")
        return value

    def _peek(self):
        return self.tokens[self.index] if self.index < len(self.tokens) else (None, None)

    def _take(self, kind=None, value=None):
        token = self._peek()
        if token[0] is None or (kind and token[0] != kind) or (value and token[1] != value):
            raise ParamError("表达式格式不正确")
        self.index += 1
        return token

    def _value(self):
        kind, value = self._peek()
        if kind == "number":
            self._take()
            return float(value) if "." in value else int(value)
        if kind == "string":
            self._take()
            return value
        if kind == "name":
            self._take()
            nxt = self._peek()
            if nxt == ("symbol", "("):
                return self._call(value)
            if value in self.variables:
                return self.variables[value]
            raise ParamError(f"表达式里不能使用 {value}")
        raise ParamError("表达式格式不正确")

    def _call(self, name):
        self._take("symbol", "(")
        args = []
        if self._peek() != ("symbol", ")"):
            args.append(self._value())
            while self._peek() == ("symbol", ","):
                self._take()
                args.append(self._value())
        self._take("symbol", ")")
        func = _FUNCS.get(name.upper())
        if not func:
            raise ParamError(f"不支持函数 {name}")
        try:
            return func(*args)
        except ParamError:
            raise
        except Exception as exc:
            raise ParamError(f"函数 {name} 的参数不正确") from exc


def _as_date(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = str(value or "").strip().replace("T", " ")
    for fmt, size in (("%Y-%m-%d %H:%M:%S", 19), ("%Y-%m-%d", 10), ("%Y%m%d", 8)):
        try:
            return datetime.strptime(text[:size], fmt)
        except ValueError:
            continue
    raise ParamError("日期格式不正确")


def _mysql_format(moment, pattern):
    text = str(pattern or "")
    for src, dest in _MYSQL_FORMAT:
        text = text.replace(src, dest)
    return moment.strftime(text)


def _date_format(value, pattern):
    return _mysql_format(_as_date(value), pattern)


def _date_add(value, amount, unit="DAY"):
    return _shift(value, amount, unit)


def _date_sub(value, amount, unit="DAY"):
    return _shift(value, -float(amount), unit)


def _shift(value, amount, unit):
    moment = _as_date(value)
    count = int(amount)
    key = str(unit or "DAY").upper()
    if key in {"DAY", "DAYS", "D"}:
        return moment + timedelta(days=count)
    if key in {"HOUR", "HOURS", "H"}:
        return moment + timedelta(hours=count)
    if key in {"MINUTE", "MINUTES"}:
        return moment + timedelta(minutes=count)
    raise ParamError("DATE_ADD / DATE_SUB 目前支持 DAY、HOUR、MINUTE")


def _concat(*parts):
    return "".join("" if item is None else str(item) for item in parts)


_FUNCS = {
    "DATE_FORMAT": _date_format,
    "DATE_ADD": _date_add,
    "DATE_SUB": _date_sub,
    "CONCAT": _concat,
    "UPPER": lambda value: str(value).upper(),
    "LOWER": lambda value: str(value).lower(),
    "TRIM": lambda value: str(value).strip(),
}
