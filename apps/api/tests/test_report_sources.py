from app.services.report_sources.registry import get_report_source
from app.services.report_sources.service import build_where, normalize_month, query_report


def test_report_source_registry_covers_migrated_reports():
    for report_id in (
        "employee-attendance",
        "employee-outing",
        "vehicle-presence",
        "flexible-office",
        "employee-makeup-exception",
        "dealer-lead",
        "dealer-private-outlet",
        "product-margin",
        "purchase-bom-change",
        "dealer-aftersale-transfer",
    ):
        assert get_report_source(report_id) is not None


def test_build_where_supports_chinese_ui_labels_and_month():
    source = get_report_source("employee-attendance")
    assert source is not None
    where_sql, params = build_where(source, {"统计月份": "2026-07", "一级部门": "审计"})
    assert "`月份`" in where_sql and "`一级部门`" in where_sql
    assert normalize_month("2026-07") == "202607"
    assert "202607" in params
    assert "DATE_FORMAT" not in where_sql
    assert "2026-07-01" in params


def test_query_report_disabled_under_testing_flag():
    result = query_report("employee-attendance", {"month": "202607"}, testing=True)
    assert result["available"] is False
    assert result["reason"] == "disabled"
