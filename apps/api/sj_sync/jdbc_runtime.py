"""Locate the Java runtime and Oracle JDBC driver on Windows, macOS, Linux and Docker."""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

DEFAULT_TIMEZONE = "Asia/Shanghai"
CONTAINER_DBEAVER_DIR = Path("/opt/dbeaver-drivers")
CONTAINER_LOCAL_DIR = Path("/opt/jdbc")
CONTAINER_FALLBACK_DIR = Path("/opt/jdbc-fallback")
_OJDBC = re.compile(r"^ojdbc(\d+)?(?:[-_]?([\d.]+))?\.jar$", re.IGNORECASE)


def in_container() -> bool:
    return Path("/.dockerenv").exists() or os.environ.get("SJ_SYNC_CONTAINER") == "1"


def jdbc_timezone() -> str:
    return (os.environ.get("ORACLE_JDBC_TIMEZONE") or DEFAULT_TIMEZONE).strip()


def timezone_as_region() -> str:
    value = (os.environ.get("ORACLE_JDBC_TIMEZONE_AS_REGION") or "false").strip().lower()
    return "true" if value in {"1", "true", "yes", "on"} else "false"


def _java_binary(home: Path) -> Path:
    return home / "bin" / ("java.exe" if os.name == "nt" else "java")


def _is_java_home(home: Path) -> bool:
    return _java_binary(home).is_file()


def _children(root: Path):
    try:
        return sorted(root.iterdir())
    except OSError:
        return []


def locate_jre() -> str:
    home = (os.environ.get("JAVA_HOME") or "").strip()
    if home and _is_java_home(Path(home)):
        return home

    if os.name == "nt":
        roots = [Path(r"C:\Program Files"), Path(r"D:\软件安装"), Path(r"C:\软件安装")]
        local = os.environ.get("LOCALAPPDATA")
        if local:
            roots.append(Path(local))
        for root in roots:
            for child in _children(root):
                jre = child / "jre"
                if _is_java_home(jre):
                    return str(jre)
    elif sys.platform == "darwin":
        for app in (Path("/Applications/DBeaver.app"), Path.home() / "Applications" / "DBeaver.app"):
            for jre in (app / "Contents" / "Eclipse" / "jre" / "Contents" / "Home", app / "Contents" / "Eclipse" / "jre"):
                if _is_java_home(jre):
                    return str(jre)
    else:
        for jre in (Path("/usr/share/dbeaver/jre"), Path("/usr/share/dbeaver-ce/jre"), Path("/opt/dbeaver/jre")):
            if _is_java_home(jre):
                return str(jre)

    found = shutil.which("java")
    if found:
        candidate = Path(found).resolve().parent.parent
        if _is_java_home(candidate):
            return str(candidate)

    for root in (Path("/usr/lib/jvm"), Path("/Library/Java/JavaVirtualMachines")):
        for child in _children(root):
            for jre in (child, child / "Contents" / "Home"):
                if _is_java_home(jre):
                    return str(jre)

    raise RuntimeError("没有找到 Java 运行环境。请安装 DBeaver 或 JRE，也可以设置 JAVA_HOME。")


def _dbeaver_dirs() -> list[Path]:
    home = Path.home()
    dirs: list[Path] = []
    custom = (os.environ.get("DBEAVER_DRIVERS_DIR") or "").strip()
    if custom:
        dirs.append(Path(custom))
    appdata = os.environ.get("APPDATA")
    if appdata:
        dirs.append(Path(appdata) / "DBeaverData" / "drivers")
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        dirs.append(Path(xdg) / "DBeaverData" / "drivers")
    dirs.extend([
        home / "AppData" / "Roaming" / "DBeaverData" / "drivers",
        home / "Library" / "DBeaverData" / "drivers",
        home / ".local" / "share" / "DBeaverData" / "drivers",
        home / "snap" / "dbeaver-ce" / "current" / ".local" / "share" / "DBeaverData" / "drivers",
        home / ".var" / "app" / "io.dbeaver.DBeaverCommunity" / "data" / "DBeaverData" / "drivers",
        home / ".dbeaver-drivers",
        home / ".dbeaver4" / ".metadata" / "drivers",
    ])
    return dirs


def driver_search_dirs() -> list[tuple[Path, str]]:
    ordered: list[tuple[Path, str]] = []
    extra = (os.environ.get("ORACLE_JDBC_DIR") or "").strip()
    if extra:
        ordered.extend((Path(item), "指定目录") for item in extra.split(os.pathsep) if item)
    ordered.append((CONTAINER_DBEAVER_DIR, "宿主机 DBeaver"))
    ordered.append((CONTAINER_LOCAL_DIR, "项目驱动目录"))
    ordered.extend((item, "本机 DBeaver") for item in _dbeaver_dirs())
    ordered.append((Path(__file__).resolve().parent.parent / "drivers", "项目驱动目录"))
    ordered.append((CONTAINER_FALLBACK_DIR, "镜像内置"))
    seen: set[str] = set()
    result = []
    for path, label in ordered:
        key = str(path)
        if key not in seen:
            seen.add(key)
            result.append((path, label))
    return result


def _version_key(path: Path):
    match = _OJDBC.match(path.name)
    family = int(match.group(1) or 0) if match else 0
    version = tuple(int(part) for part in (match.group(2) or "").split(".") if part) if match else ()
    return version, family, path.name


def _jars_in(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    jars = []
    try:
        for path in root.rglob("*.jar"):
            if _OJDBC.match(path.name) and path.is_file():
                jars.append(path)
    except OSError:
        return jars
    return sorted(jars, key=_version_key, reverse=True)


def _basename(value: str) -> str:
    return re.split(r"[\\/]", value.strip())[-1]


def resolve_jdbc_jar(explicit: str | None = None) -> dict:
    explicit = (explicit or "").strip()
    if explicit:
        path = Path(explicit)
        if path.is_file() and path.suffix.lower() == ".jar":
            return {"path": str(path), "source": "手动指定", "fallback": False}
        if path.is_dir():
            jars = _jars_in(path)
            if jars:
                return {"path": str(jars[0]), "source": "手动指定", "fallback": False}

    env = (os.environ.get("ORACLE_JDBC_JAR") or "").strip()
    if env and Path(env).is_file():
        return {"path": env, "source": "环境变量", "fallback": bool(explicit)}

    candidates = [(root, label, _jars_in(root)) for root, label in driver_search_dirs()]
    wanted = _basename(explicit).lower() if explicit else ""
    if wanted:
        for _root, label, jars in candidates:
            for jar in jars:
                if jar.name.lower() == wanted:
                    return {"path": str(jar), "source": label, "fallback": True}
    for _root, label, jars in candidates:
        if jars:
            return {"path": str(jars[0]), "source": label, "fallback": bool(explicit)}

    if in_container():
        raise RuntimeError(
            "容器里没有找到 Oracle JDBC 驱动。请确认宿主机 DBeaver 已下载 ojdbc 驱动，"
            "或把 ojdbc*.jar 放到项目的 docker/jdbc 目录后重启容器。"
        )
    raise RuntimeError("没有找到 DBeaver 的 ojdbc 驱动。请先在 DBeaver 中下载 Oracle 驱动，或在连接页填写 ojdbc.jar 的完整路径。")


def locate_jdbc_jar(explicit: str | None = None) -> str:
    return resolve_jdbc_jar(explicit)["path"]


def runtime_status(explicit: str | None = None) -> dict:
    status = {
        "container": in_container(),
        "timezone": jdbc_timezone(),
        "driver": None,
        "driver_path": None,
        "driver_source": None,
        "driver_fallback": False,
        "java_home": None,
        "error": None,
    }
    try:
        found = resolve_jdbc_jar(explicit)
        status.update({
            "driver": Path(found["path"]).name,
            "driver_path": found["path"],
            "driver_source": found["source"],
            "driver_fallback": found["fallback"],
        })
    except RuntimeError as exc:
        status["error"] = str(exc)
    try:
        status["java_home"] = locate_jre()
    except RuntimeError as exc:
        status["error"] = status["error"] or str(exc)
    return status
