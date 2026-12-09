"""Resolve the travel compliance MySQL database without hardcoding secrets."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse


def travel_db_config() -> dict[str, Any]:
    """Prefer TRAVEL_DATABASE_URI / TRAVEL_DB_*, then env/MySQL defaults, then old project config."""

    uri = (
        os.getenv("TRAVEL_DATABASE_URI", "").strip()
        or os.getenv("TRAVEL_DB_URI", "").strip()
    )
    if uri:
        return _from_uri(uri)

    host = os.getenv("TRAVEL_DB_HOST", "").strip()
    if host:
        return {
            "host": host,
            "port": int(os.getenv("TRAVEL_DB_PORT", os.getenv("MYSQL_PORT", "3306"))),
            "user": os.getenv("TRAVEL_DB_USER", os.getenv("MYSQL_USER", "root")),
            "password": os.getenv("TRAVEL_DB_PASSWORD", os.getenv("MYSQL_PASSWORD", "")),
            "database": os.getenv("TRAVEL_DB_NAME", "linsy_risk_travle_db"),
            "charset": "utf8mb4",
            "autocommit": True,
        }

    # Docker / Compose already provides MYSQL_* for the host MySQL instance.
    mysql_host = os.getenv("MYSQL_HOST", "").strip() or os.getenv("DB_HOST", "").strip()
    if mysql_host:
        return {
            "host": mysql_host,
            "port": int(os.getenv("MYSQL_PORT", os.getenv("DB_PORT", "3306"))),
            "user": os.getenv("MYSQL_USER", os.getenv("DB_USER", "root")),
            "password": os.getenv("MYSQL_PASSWORD", os.getenv("DB_PASSWORD", "")),
            "database": os.getenv("TRAVEL_DB_NAME", "linsy_risk_travle_db"),
            "charset": "utf8mb4",
            "autocommit": True,
        }

    derived = _from_main_database_url()
    if derived:
        return derived

    legacy = _legacy_travel_config()
    if legacy:
        return legacy

    return {
        "host": "127.0.0.1",
        "port": 3306,
        "user": "root",
        "password": "",
        "database": "linsy_risk_travle_db",
        "charset": "utf8mb4",
        "autocommit": True,
    }


def _from_uri(uri: str) -> dict[str, Any]:
    parsed = urlparse(uri)
    if parsed.scheme not in {"mysql", "mysql+pymysql", "pymysql"}:
        raise RuntimeError("TRAVEL_DATABASE_URI 仅支持 mysql / mysql+pymysql")
    database = (parsed.path or "").lstrip("/")
    if "?" in database:
        database = database.split("?", 1)[0]
    if not database:
        raise RuntimeError("TRAVEL_DATABASE_URI 缺少数据库名")
    return {
        "host": parsed.hostname or "127.0.0.1",
        "port": int(parsed.port or 3306),
        "user": unquote(parsed.username or "root"),
        "password": unquote(parsed.password or ""),
        "database": database,
        "charset": "utf8mb4",
        "autocommit": True,
    }


def _from_main_database_url() -> dict[str, Any] | None:
    """Reuse DATABASE_URL host/credentials, but switch schema to the travel DB."""

    uri = os.getenv("DATABASE_URL", "").strip()
    if not uri:
        return None
    try:
        cfg = _from_uri(uri)
    except RuntimeError:
        return None
    cfg["database"] = os.getenv("TRAVEL_DB_NAME", "linsy_risk_travle_db")
    return cfg


def _legacy_travel_config() -> dict[str, Any] | None:
    """Optional local-dev fallback to the sibling SJ_Linsy_Risk_System config."""

    candidates: list[Path] = []
    here = Path(__file__).resolve()
    # apps/api/app/services/travel_compliance/db.py -> repo root is parents[5]
    if len(here.parents) > 5:
        candidates.append(
            here.parents[5].parent
            / "SJ_Linsy_Risk_System"
            / "backend"
            / "config"
            / "database_config.py"
        )
        candidates.append(
            here.parents[5]
            / ".."
            / "SJ_Linsy_Risk_System"
            / "backend"
            / "config"
            / "database_config.py"
        )
    candidates.append(
        Path("/Users/sunshine/Documents/Cursor_develp/SJ_Linsy_Risk_System/backend/config/database_config.py")
    )

    for config_path in candidates:
        try:
            resolved = config_path.resolve()
        except OSError:
            continue
        if not resolved.exists():
            continue
        spec = importlib.util.spec_from_file_location("legacy_travel_database_config", resolved)
        if not spec or not spec.loader:
            continue
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except Exception:
            continue
        cfg = getattr(module, "TRAVEL_DB_CONFIG", None)
        if isinstance(cfg, dict):
            return {
                "host": cfg.get("host") or "127.0.0.1",
                "port": int(cfg.get("port") or 3306),
                "user": cfg.get("user") or "root",
                "password": cfg.get("password") or "",
                "database": cfg.get("database") or "linsy_risk_travle_db",
                "charset": cfg.get("charset") or "utf8mb4",
                "autocommit": True,
            }
    return None
