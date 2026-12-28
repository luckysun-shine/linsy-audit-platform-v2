"""Query / export report rows from local (or configured) source databases."""

from __future__ import annotations

import csv
import logging
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from openpyxl import Workbook

from app.services.report_sources.db import connect_schema, sources_enabled
from app.services.report_sources.registry import ReportSource, get_report_source

logger = logging.getLogger(__name__)


def normalize_month(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip().replace("-", "").replace("/", "")
    if len(text) >= 6 and text[:6].isdigit():
        # product_margin_agg uses YYYY-MM
        return text[:6]
    return text


def normalize_month_dashed(value: Any) -> str:
    compact = normalize_month(value)
    if len(compact) == 6 and compact.isdigit():
        return f"{compact[:4]}-{compact[4:6]}"
    return str(value or "").strip()


def _serialize(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Decimal):
        return float(value)
    if value is None:
        return None
    return value


def _filter_value(filters: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        if key in filters and filters[key] not in (None, ""):
            return filters[key]
    # Chinese UI often nests under the display label already present as key
    return None


def build_where(source: ReportSource, filters: dict[str, Any]) -> tuple[str, list[Any]]:
    conditions: list[str] = []
    params: list[Any] = []
    for spec in source.filters:
        raw = _filter_value(filters, spec.keys)
        if raw in (None, ""):
            continue
        column = f"`{spec.column}`"
        if spec.mode == "eq":
            conditions.append(f"{column} = %s")
            params.append(raw)
        elif spec.mode == "like":
            conditions.append(f"{column} LIKE %s")
            params.append(f"%{raw}%")
        elif spec.mode == "month":
            # Support both YYYYMM and YYYY-MM storage styles.
            compact = normalize_month(raw)
            dashed = normalize_month_dashed(raw)
            conditions.append(f"({column} = %s OR {column} = %s OR DATE_FORMAT({column}, '%%Y%%m') = %s OR DATE_FORMAT({column}, '%%Y-%%m') = %s)")
            params.extend([compact, dashed, compact, dashed])
        elif spec.mode == "date_from":
            conditions.append(f"{column} >= %s")
            params.append(raw)
        elif spec.mode == "date_to":
            conditions.append(f"{column} <= %s")
            params.append(raw)
        elif spec.mode == "gte":
            conditions.append(f"{column} >= %s")
            params.append(raw)
        elif spec.mode == "lte":
            conditions.append(f"{column} <= %s")
            params.append(raw)
    where_sql = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    return where_sql, params


def query_report(
    report_id: str,
    filters: dict[str, Any] | None = None,
    *,
    limit: int | None = 100,
    testing: bool = False,
) -> dict[str, Any]:
    """Return {available, source, total, rows, columns} or unavailable payload."""

    filters = filters or {}
    source = get_report_source(report_id)
    if not source:
        return {"available": False, "reason": "unsupported", "reportId": report_id, "total": 0, "rows": []}
    if testing or not sources_enabled():
        return {"available": False, "reason": "disabled", "reportId": report_id, "total": 0, "rows": []}

    try:
        conn = connect_schema(source.schema)
    except Exception as exc:  # noqa: BLE001
        logger.warning("报表数据源连接失败 %s: %s", report_id, exc)
        return {"available": False, "reason": "connect_failed", "error": str(exc), "reportId": report_id, "total": 0, "rows": []}

    where_sql, params = build_where(source, filters)
    select_sql = (
        ", ".join(f"`{col}`" for col in source.columns)
        if source.columns
        else "*"
    )
    order_sql = f" ORDER BY {source.order_by}" if source.order_by else ""
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) FROM `{source.table}`{where_sql}", params)
            total = int(cursor.fetchone()[0])
            data_sql = f"SELECT {select_sql} FROM `{source.table}`{where_sql}{order_sql}"
            query_params = list(params)
            if limit is not None:
                data_sql += " LIMIT %s"
                query_params.append(int(limit))
            cursor.execute(data_sql, query_params)
            columns = [desc[0] for desc in cursor.description]
            rows = [
                {columns[idx]: _serialize(value) for idx, value in enumerate(row)}
                for row in cursor.fetchall()
            ]
        return {
            "available": True,
            "reportId": report_id,
            "source": f"{source.schema}.{source.table}",
            "total": total,
            "columns": columns,
            "rows": rows,
            "previewLimit": limit,
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("报表查询失败 %s", report_id)
        return {
            "available": False,
            "reason": "query_failed",
            "error": str(exc),
            "reportId": report_id,
            "total": 0,
            "rows": [],
        }
    finally:
        conn.close()


def export_report_file(
    report_id: str,
    filters: dict[str, Any] | None,
    format_name: str,
    target_path: Path,
    *,
    testing: bool = False,
) -> dict[str, Any]:
    """Write csv/xlsx (pdf→txt summary) from source rows. Raises on hard failure after connect."""

    source = get_report_source(report_id)
    if not source:
        raise RuntimeError(f"不支持的报表取数: {report_id}")

    result = query_report(
        report_id,
        filters or {},
        limit=source.export_limit,
        testing=testing,
    )
    if not result.get("available"):
        raise RuntimeError(result.get("error") or result.get("reason") or "数据源不可用")

    columns = result["columns"]
    rows = result["rows"]
    fmt = (format_name or "xlsx").lower()
    target_path.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "csv":
        with target_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(columns)
            for row in rows:
                writer.writerow([row.get(col, "") for col in columns])
        mime = "text/csv"
    elif fmt == "pdf":
        # 占位：当前无 PDF 引擎，输出可检索文本摘要
        lines = [
            f"报表导出 {report_id}",
            f"数据源 {result['source']}",
            f"总行数 {result['total']}（本次写出 {len(rows)}）",
            "",
            "\t".join(columns),
        ]
        for row in rows[:500]:
            lines.append("\t".join(str(row.get(col, "")) for col in columns))
        target_path.write_text("\n".join(lines), encoding="utf-8")
        mime = "text/plain"
    else:
        book = Workbook()
        sheet = book.active
        sheet.title = "导出结果"
        sheet.append(list(columns))
        for row in rows:
            sheet.append([row.get(col, "") for col in columns])
        book.save(target_path)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    return {
        "rowCount": result["total"],
        "exportedRows": len(rows),
        "source": result["source"],
        "mime": mime,
        "truncated": result["total"] > len(rows),
    }
