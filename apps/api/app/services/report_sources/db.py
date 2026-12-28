"""Resolve MySQL connections for report source databases (attendance / dealer / ls / ods)."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import unquote, urlparse

import pymysql
from pymysql.connections import Connection

SCHEMA_ENV = {
    "考勤分析": "ATTENDANCE_ANALYSIS_DATABASE_URI",
    "linsy_risk_dealer": "DEALER_RISK_DATABASE_URI",
    "ls": "LS_DATABASE_URI",
    "ods_bi": "ODS_BI_DATABASE_URI",
    "linsy_risk_travle_db": "TRAVEL_DATABASE_URI",
}


def sources_enabled() -> bool:
    flag = os.environ.get("REPORT_SOURCES_ENABLED", "true").lower()
    return flag not in {"0", "false", "no"}


def connect_schema(schema: str) -> Connection:
    return pymysql.connect(**schema_config(schema))


def schema_config(schema: str) -> dict[str, Any]:
    uri_key = SCHEMA_ENV.get(schema, "")
    uri = os.getenv(uri_key, "").strip() if uri_key else ""
    if uri:
        cfg = _from_uri(uri)
        cfg["database"] = schema
        return cfg

    derived = _from_main_database_url()
    if derived:
        derived["database"] = schema
        return derived

    host = (
        os.getenv("REPORT_SOURCE_HOST", "").strip()
        or os.getenv("MYSQL_HOST", "").strip()
        or os.getenv("DB_HOST", "").strip()
        or "127.0.0.1"
    )
    return {
        "host": host,
        "port": int(os.getenv("MYSQL_PORT", os.getenv("DB_PORT", "3306"))),
        "user": os.getenv("MYSQL_USER", os.getenv("DB_USER", "root")),
        "password": os.getenv("MYSQL_PASSWORD", os.getenv("DB_PASSWORD", "")),
        "database": schema,
        "charset": "utf8mb4",
        "autocommit": True,
        "connect_timeout": 10,
        "read_timeout": 120,
        "write_timeout": 120,
    }


def _from_uri(uri: str) -> dict[str, Any]:
    parsed = urlparse(uri)
    if parsed.scheme not in {"mysql", "mysql+pymysql", "pymysql"}:
        raise RuntimeError(f"不支持的数据库 URI: {uri}")
    database = (parsed.path or "").lstrip("/")
    if "?" in database:
        database = database.split("?", 1)[0]
    return {
        "host": parsed.hostname or "127.0.0.1",
        "port": int(parsed.port or 3306),
        "user": unquote(parsed.username or "root"),
        "password": unquote(parsed.password or ""),
        "database": database,
        "charset": "utf8mb4",
        "autocommit": True,
        "connect_timeout": 10,
        "read_timeout": 120,
        "write_timeout": 120,
    }


def _from_main_database_url() -> dict[str, Any] | None:
    uri = os.getenv("DATABASE_URL", "").strip()
    if not uri:
        return None
    try:
        return _from_uri(uri)
    except RuntimeError:
        return None
