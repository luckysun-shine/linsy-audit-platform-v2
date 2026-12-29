import re
from datetime import date, datetime
from decimal import Decimal

import pymysql
import pytest

from app.api.v2 import travel_compliance as travel_api
from app.services.travel_compliance import TravelComplianceAnalysisService, TravelComplianceReport
from app.services.travel_compliance import db as travel_db
from app.services.travel_compliance.store import TravelComplianceStore, emp_key


class FakeDb:
    def __init__(self, tables):
        self.tables = tables
        self.rows = []
        self.description = []
        self.fail = False

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def close(self):
        pass

    def execute(self, sql, params=()):
        if self.fail:
            raise RuntimeError("query failed")
        if "CONCAT(COUNT(*)" in sql:
            self.rows = [("1|", "1|", "1|")]
            return
        if "UNION ALL" in sql or "ORDER BY etl_time DESC" in sql:
            self.rows = [("B1", datetime(2026, 1, 20, 8))] if self.tables else []
            return
        select, table = re.search(r"SELECT\s+(.*?)\s+FROM\s+(\w+)", sql, re.S).groups()
        records = self.tables.get(table, [])
        if select.strip() == "*":
            columns = list(records[0]) if records else []
        else:
            columns = [part.split()[-1].split(".")[-1] for part in select.split(",")]
        self.description = [(column,) for column in columns]
        self.rows = [tuple(record.get(column) for column in columns) for record in records]

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


def tables():
    return {
        "dws_trip_member": [{"emp_k": "1", "emp_no": "001", "emp_name": "张三", "dept_name": "销售部", "onename": "销售部"}],
        "dws_trip_wide": [
            {"trip_id": "T1", "apply_no": "A1", "applicant_name": "张三", "start_time": datetime(2026, 1, 5),
             "flag_has_travel_report": 1, "dept_name": "销售部"},
            {"trip_id": "T2", "apply_no": "A2"},
        ],
        "ads_share_member": [{"finding_id": "S1", "emp_k": "1"}, {"finding_id": "S1", "emp_k": "2"}],
        "ads_share_finding": [{"finding_id": "S1", "rule_code": "A", "risk_level": "高", "city": "上海",
                               "episode_start": date(2026, 1, 5), "amount_alloc": Decimal("300"), "apply_no": "A1"}],
        "ads_share_night": [{"finding_id": "S1", "stay_night": date(2026, 1, 5)}],
        "ads_other_finding": [
            {"finding_id": "O1", "rule_code": "D1", "risk_level": "中", "emp_no": "001", "order_no": "H1",
             "check_in": date(2026, 1, 6), "amount": Decimal("500"), "apply_no": "A1", "hotel_name": "酒店"},
            {"finding_id": "O2", "rule_code": "ZZ", "emp_no": "X9"},
        ],
        "ads_duty_finding": [{"finding_id": "D1", "rule_code": "F1", "risk_level": "高", "emp_k": "2",
                              "event_time": datetime(2026, 1, 7, 9), "apply_no": "A1,A3", "from_place": "机场",
                              "to_place": "酒店", "freq_30d": 3, "transport_mode": "打车", "link_strength": "申请单"}],
        "ads_duty_evidence": [{"finding_id": "D1", "evidence_seq": 1, "evidence_txt": "证据"}],
        "ads_apply_sync": [{"apply_no": "A1", "risk_summary": "回写"}],
    }


@pytest.fixture()
def fake_db(monkeypatch):
    db = FakeDb(tables())
    monkeypatch.setenv("TRAVEL_DATABASE_URI", "mysql://u:p@db/travel")
    monkeypatch.setattr(pymysql, "connect", lambda **_: db)
    monkeypatch.setattr(TravelComplianceStore, "_cache", None)
    monkeypatch.setattr(TravelComplianceStore, "_signature", None)
    monkeypatch.setattr(TravelComplianceStore, "_signature_checked_at", 0.0)
    return db


def test_travel_db_config(monkeypatch):
    for key in ("TRAVEL_DATABASE_URI", "TRAVEL_DB_URI", "TRAVEL_DB_HOST", "MYSQL_HOST", "DB_HOST", "DATABASE_URL", "TRAVEL_DB_NAME"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(travel_db, "_legacy_travel_config", lambda: None)
    assert travel_db.travel_db_config()["host"] == "127.0.0.1"
    monkeypatch.setenv("DATABASE_URL", "sqlite:///x")
    assert travel_db._from_main_database_url() is None
    monkeypatch.setenv("DATABASE_URL", "mysql://u:p@main/app")
    assert travel_db.travel_db_config()["database"] == "linsy_risk_travle_db"
    monkeypatch.setenv("MYSQL_HOST", "compose")
    assert travel_db.travel_db_config()["host"] == "compose"
    monkeypatch.setenv("TRAVEL_DB_HOST", "travel")
    assert travel_db.travel_db_config()["host"] == "travel"
    monkeypatch.setenv("TRAVEL_DATABASE_URI", "mysql://u:p@uri/t")
    assert travel_db.travel_db_config()["database"] == "t"
    with pytest.raises(RuntimeError):
        travel_db._from_uri("mysql://u:p@uri")


def test_legacy_travel_config(monkeypatch, tmp_path):
    config = tmp_path / "database_config.py"
    monkeypatch.setattr(travel_db.Path, "resolve", lambda self: config)
    assert travel_db._legacy_travel_config() is None
    config.write_text("raise RuntimeError('x')")
    assert travel_db._legacy_travel_config() is None
    config.write_text("TRAVEL_DB_CONFIG = {'host': 'legacy'}")
    assert travel_db._legacy_travel_config()["host"] == "legacy"


def test_travel_store(fake_db):
    assert emp_key("") == "" and emp_key("001,002") == "1" and emp_key("X9") == "X9"
    store = TravelComplianceStore()
    cache = store.get()
    assert store.get() is cache
    TravelComplianceStore._signature_checked_at = 0
    assert store.get() is cache
    assert cache["byId"]["S1"]["deptName"] == "销售部"
    assert cache["byId"]["O2"]["deptName"] == "未知部门"
    assert cache["byId"]["D1"]["eventDate"] == "2026-01-07"
    assert cache["batchMeta"]["batchId"] == "B1"

    share = store.finding_detail("S1")
    assert len(share["members"]) == 2 and share["trips"][0]["trip_id"] == "T1"
    assert {item["findingId"] for item in share["related"]} == {"O1", "D1"}
    assert "orders" in store.finding_detail("O1")
    assert store.finding_detail("O2")["orders"] == []
    assert store.finding_detail("D1")["evidence"][0]["evidence_txt"] == "证据"
    assert store.finding_detail("missing") is None
    assert store.employee_profile("001")["total"] == 2
    assert store.employee_profile("404") is None


def test_travel_analysis(fake_db):
    service = TravelComplianceAnalysisService()
    assert service._default_range(["", ""]) == ("", "")
    board = service.get_board()
    assert board["meta"]["appliedRange"] == ["2025-11-01", "2026-01-07"]
    assert board["summary"]["total"] == 3 and board["summary"]["high"] == 2
    assert board["trend"]["months"] == ["2026-01"]
    assert board["employees"][0]["empK"] == "2"
    assert service.get_board({"range": "all"})["summary"]["total"] == 4
    for category in ("share", "other", "duty"):
        assert service.get_board({"category": category})["insight"]["category"] == category
    scoped = service.get_board({"dateStart": "2026-01-06", "dateEnd": "2026-01-06", "deptName": "销售", "riskLevel": "中"})
    assert scoped["summary"]["total"] == 1 and scoped["summary"]["prevRange"] == ["2026-01-05", "2026-01-05"]
    assert service.get_board({"dateStart": "2026-01-06", "dateEnd": "2026-01-06"})["summary"]["prevHigh"] == 1
    assert service.get_board({"deptName": "无"})["summary"]["total"] == 0
    assert service.get_board({"riskLevel": "低"})["summary"]["total"] == 0

    drill = {"ruleCode": "a", "month": "2026-01", "drillDept": "销售部", "empK": "1", "keyword": "上海"}
    assert service.list_findings(drill)["total"] == 1
    for key in ("month", "drillDept", "empK", "keyword"):
        assert service.list_findings({**drill, key: "nope"})["total"] == 0
    assert service.list_findings({"sort": "date"})["list"][0]["findingId"] == "D1"
    assert service.list_findings({"sort": "amount"})["list"][0]["findingId"] == "O1"
    assert service.list_findings({"page": "x"})["page"] == 1
    assert service.finding_detail("S1") and service.employee_profile("1")


def test_travel_report(fake_db):
    report = TravelComplianceReport()
    assert report._normalize_filters({"dateStart": "2026-01-01"})["dateRange"] == ["2026-01-01", None]
    assert report._normalize_filters({"applyNo": "A1"})["dateRange"] == []
    assert report._build_where({}) == ("", [])
    for rule, kind in (("a", "share"), ("d1", "other"), ("f1", "duty"), ("x", "any"), ("", "none")):
        where, params = report._build_where({
            "dateRange": ["2026-01-01", "2026-01-31"], "applyNo": "A", "applicant": "张", "empNo": "1",
            "deptName": "销售", "applyStatus": "通过", "riskLevel": "高", "ruleCode": rule, "complianceType": kind,
        })
        assert where.count("%s") == len(params)

    result = report.query({}, limit=1)
    row = result["list"][0]
    assert result["hasMore"] and row["findingCount"] == 3 and row["maxRisk"] == "高"
    assert row["riskSummary"] == "回写" and row["hasTravelReport"] == "是"
    assert report.query({})["list"][1]["complianceSummary"] == "无异常"
    assert report._max_risk("", "低", "中") == "中"

    detail = report.get_trip_detail("T1")
    assert detail["dutyFindings"][0]["evidence"][0]["text"] == "证据"
    assert detail["shareFindings"][0]["nights"]
    assert report.get_trip_detail("") == {}
    assert report.export_file({}, "csv")[1].endswith(".csv")
    assert report.export_file({})[1].endswith(".xlsx")

    fake_db.tables = {}
    assert report.query({})["tip"]
    assert report.get_trip_detail("T1") == {}
    fake_db.fail = True
    assert report.get_batch_meta()["batchId"] == ""
    with pytest.raises(RuntimeError):
        report.query({})
    with pytest.raises(RuntimeError):
        report.get_trip_detail("T1")


def test_travel_report_offline(fake_db, monkeypatch):
    def down(**_):
        raise OSError("down")

    monkeypatch.setattr(pymysql, "connect", down)
    report = TravelComplianceReport()
    assert report.get_batch_meta()["batchId"] == ""
    assert report.query({})["list"] == []
    assert report.get_trip_detail("T1") == {}


def test_travel_api(client, auth_headers, fake_db, monkeypatch):
    base = "/api/v2/reports/travel-compliance"

    def get(path, **params):
        return client.get(f"{base}/{path}", query_string=params, headers=auth_headers)

    assert get("ledger", dateRange='["2026-01-01","2026-01-31"]').status_code == 200
    assert get("ledger", dateRange="bad", dateStart="2026-01-01").status_code == 200
    assert get("trip/T1").status_code == 200
    assert get("export", format="xlsx").status_code == 200
    assert get("export", format="pdf").status_code == 422
    assert get("analysis", force="1").status_code == 200
    assert get("findings").status_code == 200
    assert get("finding/S1").status_code == 200
    assert get("finding/none").status_code == 404
    assert get("employee/1").status_code == 200
    assert get("employee/404").status_code == 404

    fake_db.tables = {}
    assert get("trip/T1").status_code == 404
    fake_db.fail = True
    TravelComplianceStore._cache = None
    for path in ("export", "analysis", "findings"):
        assert get(path).status_code == 500
    assert travel_api._parse_ledger_filters({})["dateRange"] is None
