from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def legacy_risk_database_uri() -> str:
    """Resolve the old risk-asset database without copying its secret into V2 source."""

    configured = os.getenv("LEGACY_RISK_DATABASE_URI", "").strip()
    if configured:
        return configured
    config_path = Path(__file__).resolve().parents[5] / "backend" / "config" / "database_config.py"
    if not config_path.exists():
        raise RuntimeError("未配置 LEGACY_RISK_DATABASE_URI，且找不到旧库配置")
    spec = importlib.util.spec_from_file_location("legacy_database_config", config_path)
    if not spec or not spec.loader:
        raise RuntimeError("旧库配置无法加载")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cfg = getattr(module, "ASSET_PLATFORM_DB_CONFIG", None)
    if not isinstance(cfg, dict):
        raise RuntimeError("旧库配置缺少 ASSET_PLATFORM_DB_CONFIG")
    user = quote_plus(str(cfg.get("user") or ""))
    password = quote_plus(str(cfg.get("password") or ""))
    host = str(cfg.get("host") or "127.0.0.1")
    port = int(cfg.get("port") or 3306)
    database = quote_plus(str(cfg.get("database") or ""))
    charset = str(cfg.get("charset") or "utf8mb4")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset={charset}"


def read_legacy_risk_types(uri: str) -> tuple[list[dict], list[dict]]:
    engine = create_engine(uri, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            types = [dict(row) for row in connection.execute(text(
                "SELECT id, level1_risk, level2_risk, level3_risk, remark, example, "
                "modify_description, adjuster, version, is_active, created_at, updated_at FROM risk_types"
            )).mappings()]
            histories = [dict(row) for row in connection.execute(text(
                "SELECT id, risk_type_id, level1_risk, level2_risk, level3_risk, remark, example, "
                "modify_description, adjuster, version, change_type, created_at FROM risk_types_history"
            )).mappings()]
    except Exception as error:
        raise RuntimeError(f"无法读取旧风险类型库：{_redact(str(error), uri)}") from error
    finally:
        engine.dispose()
    return types, histories


def _redact(message: str, uri: str) -> str:
    try:
        password = make_url(uri).password
    except Exception:
        password = None
    if password:
        message = message.replace(password, "***")
    return message
