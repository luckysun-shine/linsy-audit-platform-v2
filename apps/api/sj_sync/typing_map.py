import re


DDL_TYPE = re.compile(
    r"^(BIGINT|DOUBLE|TEXT|LONGTEXT|DATETIME|DATETIME\(6\)|VARCHAR\(\d{1,4}\)|VARBINARY\(\d{1,3}\)|DECIMAL\(\d{1,2},\d{1,2}\))$"
)
_VARCHAR = re.compile(r"^VARCHAR\((\d+)\)$")
_ROW_LIMIT = 65000


def clean_mysql_type(value):
    text = (value or "").strip().upper().replace(" ", "")
    if text and DDL_TYPE.match(text):
        return text
    return None


def column_row_bytes(mysql_type):
    if not mysql_type:
        return 20
    if mysql_type in {"TEXT", "LONGTEXT"}:
        return 20
    match = _VARCHAR.match(mysql_type)
    if match:
        width = int(match.group(1)) * 4
        return width + (2 if width > 255 else 1)
    if mysql_type.startswith("VARBINARY("):
        size = int(mysql_type[10:-1])
        return size + (2 if size > 255 else 1)
    if mysql_type.startswith("DECIMAL("):
        return 16
    if mysql_type == "BIGINT":
        return 8
    if mysql_type == "DOUBLE":
        return 8
    if mysql_type.startswith("DATETIME"):
        return 8
    return 20


def estimated_row_bytes(mysql_types):
    payload = sum(column_row_bytes(item) for item in mysql_types)
    null_bitmap = (len(mysql_types) + 7) // 8
    return payload + null_bitmap + 8


def fit_mysql_types(mysql_types):
    fitted = list(mysql_types)
    while estimated_row_bytes(fitted) > _ROW_LIMIT:
        widest = None
        for index, mysql_type in enumerate(fitted):
            if not mysql_type.startswith("VARCHAR("):
                continue
            width = column_row_bytes(mysql_type)
            if widest is None or width > widest[0]:
                widest = (width, index)
        if widest is None:
            break
        fitted[widest[1]] = "TEXT"
    return fitted


def map_oracle_type(data_type: str, precision=None, scale=None, length=None):
    """Return (mysql_type, warning, supported, selected_by_default)."""
    kind = (data_type or "").upper()
    precision = int(precision) if precision not in (None, "") else None
    scale = int(scale) if scale not in (None, "") else None
    length = int(length) if length not in (None, "") else None

    if kind == "NUMBER":
        # Unconstrained NUMBER can hold decimals; keep them instead of forcing BIGINT.
        if precision is None and scale is None:
            return "DECIMAL(38,10)", "未声明精度的 NUMBER 按 DECIMAL(38,10) 落地", True, True
        number_scale = scale or 0
        number_precision = precision or (18 if number_scale == 0 else 38)
        if number_scale > 0:
            used_precision = min(number_precision, 65)
            used_scale = min(number_scale, 30)
            used_precision = max(used_precision, used_scale)
            warning = None
            if number_precision > 65 or number_scale > 30:
                warning = "精度已截到 MySQL 允许的上限"
            return f"DECIMAL({used_precision},{used_scale})", warning, True, True
        if number_precision > 18:
            used_precision = min(number_precision, 65)
            return f"DECIMAL({used_precision},0)", "精度超过 18，改用 DECIMAL", True, True
        return "BIGINT", None, True, True
    if kind in {"FLOAT", "BINARY_FLOAT", "BINARY_DOUBLE"}:
        return "DOUBLE", None, True, True
    if kind in {"VARCHAR2", "NVARCHAR2", "CHAR", "NCHAR"}:
        size = length or 255
        if size > 800:
            return "TEXT", "长度超过 800，改为 TEXT", True, True
        return f"VARCHAR({size})", None, True, True
    if kind in {"CLOB", "NCLOB", "LONG"}:
        return "LONGTEXT", None, True, True
    if kind == "DATE":
        return "DATETIME", None, True, True
    if kind.startswith("TIMESTAMP"):
        warning = "时区信息不会保留" if "TIME ZONE" in kind else None
        return "DATETIME(6)", warning, True, True
    if kind == "RAW":
        size = min(length or 255, 255)
        return f"VARBINARY({size})", None, True, True
    if kind == "BLOB":
        return None, "需确认，默认不选", False, False
    return None, "需确认", False, False


def oracle_type_label(data_type: str, precision=None, scale=None, length=None) -> str:
    kind = (data_type or "").upper()
    if kind == "NUMBER" and precision not in (None, ""):
        if scale not in (None, "", 0):
            return f"NUMBER({precision},{scale})"
        return f"NUMBER({precision})"
    if kind in {"VARCHAR2", "NVARCHAR2", "CHAR", "NCHAR", "RAW"} and length not in (None, ""):
        return f"{kind}({length})"
    return kind or "未知"
