"""审监工具使用的旧业务库连接。账号只从环境变量读取，不写进源码。"""
import os


def _mysql(prefix: str) -> dict:
    return {
        "host": os.environ.get(f"{prefix}_HOST", ""),
        "user": os.environ.get(f"{prefix}_USER", ""),
        "password": os.environ.get(f"{prefix}_PASSWORD", ""),
        "database": os.environ.get(f"{prefix}_NAME", ""),
        "charset": "utf8mb4",
        "autocommit": True,
    }


MAIN_DB_CONFIG = _mysql("LEGACY_MAIN_DB")
ODS_DB_CONFIG = _mysql("LEGACY_ODS_DB")
ASSET_PLATFORM_DB_CONFIG = _mysql("LEGACY_ASSET_DB")
