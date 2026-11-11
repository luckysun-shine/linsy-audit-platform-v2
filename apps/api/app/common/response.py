from __future__ import annotations

from typing import Any

from flask import g, jsonify


def success(data: Any = None, message: str = "success", status: int = 200):
    return (
        jsonify(
            {
                "code": "OK",
                "message": message,
                "data": data,
                "traceId": getattr(g, "trace_id", None),
            }
        ),
        status,
    )


def paginated(items: list[Any], page: int, page_size: int, total: int):
    return success(
        {
            "items": items,
            "page": page,
            "pageSize": page_size,
            "total": total,
        }
    )


def failure(code: str, message: str, status: int, details: Any = None):
    return (
        jsonify(
            {
                "code": code,
                "message": message,
                "details": details,
                "traceId": getattr(g, "trace_id", None),
            }
        ),
        status,
    )

