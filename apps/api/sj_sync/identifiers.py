import re

IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_$#]{0,127}$")


def check_ident(name: str, label: str = "名称") -> str:
    if not isinstance(name, str) or not IDENT.match(name):
        raise ValueError(f"{label}只能包含字母、数字和下划线")
    return name


def quote_oracle(*parts: str) -> str:
    quoted = []
    for part in parts:
        check_ident(part)
        quoted.append('"' + part + '"')
    return ".".join(quoted)


def quote_mysql(*parts: str) -> str:
    quoted = []
    for part in parts:
        check_ident(part)
        quoted.append("`" + part + "`")
    return ".".join(quoted)
