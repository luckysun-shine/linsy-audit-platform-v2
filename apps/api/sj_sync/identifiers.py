import re

# Letters (including Chinese), digits, underscore, $ and #. Quoted later so names stay safe.
IDENT = re.compile(r"^[^\W\d][\w$#]{0,127}$", re.UNICODE)


def check_ident(name: str, label: str = "名称") -> str:
    if not isinstance(name, str) or not IDENT.match(name):
        raise ValueError(f"{label}只能包含中文、字母、数字和下划线")
    return name


def safe_ident(name: str, fallback: str = "col") -> str:
    text = (name or "").strip() or fallback
    if IDENT.match(text):
        return text
    cleaned = []
    for index, char in enumerate(text):
        if char.isalnum() or char in "_$#" or ("\u4e00" <= char <= "\u9fff"):
            cleaned.append(char)
        else:
            cleaned.append("_")
    result = "".join(cleaned).strip("_") or fallback
    if result[0].isdigit():
        result = f"c_{result}"
    if not IDENT.match(result):
        result = fallback
    return result[:128]


def quote_oracle(*parts: str) -> str:
    quoted = []
    for part in parts:
        check_ident(part)
        quoted.append('"' + part.replace('"', '""') + '"')
    return ".".join(quoted)


def quote_oracle_label(name: str) -> str:
    text = str(name or "")
    if not text or "\x00" in text:
        raise ValueError("字段只能包含中文、字母、数字和下划线")
    return '"' + text.replace('"', '""') + '"'


def quote_mysql(*parts: str) -> str:
    quoted = []
    for part in parts:
        check_ident(part)
        quoted.append("`" + part.replace("`", "``") + "`")
    return ".".join(quoted)
